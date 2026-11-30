import asyncio
import os
from dataclasses import dataclass

from dotenv import load_dotenv
import time
import aiohttp
from gehomesdk import (
    EVENT_APPLIANCE_INITIAL_UPDATE,
    ErdApplianceType,
    GeAppliance,
    GeSmartHqLogin,
    GeWebsocketClient,
    ErdCode,
    ErdOnOff
)

load_dotenv()

@dataclass 
class AcStatus:
    power: bool
    mode: str
    fan_speed: str
    target_temp: int
    room_temp: int


class AcController:
    def __init__(self):

        self.email = os.environ["SMARTHQ_EMAIL"]
        self.password = os.environ["SMARTHQ_PASS"]
        self.region = os.environ["SMARTHQ_REGION"]

        self.client: GeWebsocketClient | None = None
        self.appliance: GeAppliance | None  = None
        self.session: aiohttp.ClientSession | None = None
        self.task: asyncio.Task[None] | None = None

    @property
    def is_connected(self) -> bool:
        return self.appliance is not None

    async def _login(self) -> dict:
        assert self.session is not None
        smarthq = GeSmartHqLogin(self.session)
        result = await smarthq.async_login(self.email, self.password, self.region)

        # If GE need Authincation code
        if result.mfa_required:
            await smarthq.async_send_code(result.mfa_methods[0])
            code = input("Enter the verification code you received: ").strip()
            return await smarthq.async_submit_code(code)

        return result.token

    async def connect(self, timeout: float = 20) -> None:
        # Check if there is already a connection
        if self.appliance is not None:
            return 

        self.session = aiohttp.ClientSession()
        token = await self._login()

        ready = asyncio.Event()
        async def on_ready(appliance: GeAppliance) -> None:
            if appliance.appliance_type == ErdApplianceType.PORTABLE_AIR_CONDITIONER:
                self.appliance = appliance
                ready.set()

        self.client = GeWebsocketClient(
            self.email,
            self.password,
            self.region,
            refresh_token=token['refresh_token']
        )

        self.client.add_event_handler(EVENT_APPLIANCE_INITIAL_UPDATE, on_ready)
        self.task = asyncio.create_task(
            self.client.async_get_credentials_and_run(self.session)
        )

        try:
            await asyncio.wait_for(ready.wait(), timeout)
        except TimeoutError:
            raise ConnectionError(
                f"AC didn't report in within {timeout}s (is it online?)"
            )

    async def disconnect(self) -> None:
        if self.client is not None:
            await self.client.disconnect()

        if self.task is not None:
            try:
                await asyncio.wait_for(self.task, 5)
            except TimeoutError:
                pass

        if self.session is not None:
            await self.session.close()
        
        self.session = None
        self.client = None
        self.task = None
        self.appliance = None

    async def get_status(self) -> AcStatus:
        if not self.is_connected:
            raise RuntimeError("Not connected")

        assert self.appliance is not None

        power = self.appliance.get_erd_value(ErdCode.AC_POWER_STATUS)
        mode = self.appliance.get_erd_value(ErdCode.AC_OPERATION_MODE)
        fan = self.appliance.get_erd_value(ErdCode.AC_FAN_SETTING)
        target = self.appliance.get_erd_value(ErdCode.AC_TARGET_TEMPERATURE)
        room = self.appliance.get_erd_value(ErdCode.AC_AMBIENT_TEMPERATURE)

        return AcStatus(
            power=power == ErdOnOff.ON,
            mode=mode.name,
            fan_speed=fan.name,
            target_temp=int(target),
            room_temp=int(room)
        )
        

async def main() -> None:
    ac = AcController()
    start = time.perf_counter()
    try: 
        await ac.connect()
        print(f"Connected in {time.perf_counter() - start:.1f}s")
        status = await ac.get_status()
        print(status)
    finally: 
        await ac.disconnect()
        print("Disconnected")

if __name__ == "__main__":
    asyncio.run(main())