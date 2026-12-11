import argparse
import asyncio
import json
import sys
from dataclasses import asdict

from ge_ac.controller import AcController, MODES, FAN_SPEEDS

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ac", description="Control GE Air Conditioner")
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Show the AC's current status")
    p_status.add_argument("--json", action="store_true", help="Print status as JSON")

    p_power = sub.add_parser("power", help="Turn the AC on or off")
    p_power.add_argument("state", choices=["on", "off"])

    p_set = sub.add_parser("set", help="Set target Temperature")
    p_set.add_argument("temp", type=int)

    p_mode = sub.add_parser("mode", help="Change AC Mode")
    p_mode.add_argument("mode", choices=list(MODES))

    p_fan = sub.add_parser("fan", help="Change AC fan speed")
    p_fan.add_argument("speed", choices=list(FAN_SPEEDS))

    return parser

async def run(args: argparse.Namespace) -> None:
    ac = AcController()
    try:
        await ac.connect()

        if args.command == "status":
            status = await ac.get_status()
            if args.json:
                print(json.dumps(asdict(status)))
            else:
                power = "On" if status.power else "Off"
                print(
                    f"power: {power} · mode: {status.mode} · fan speed: {status.fan_speed} · "
                    f"target {status.target_temp}°F · room {status.room_temp}°F"
                )

        elif args.command == "power":
            t = await ac.set_power(args.state == "on")
            print(f"Power {args.state} (confirmed in {t:.1f}s)")

        elif args.command == "set":
            t = await ac.set_temp(args.temp)
            print(f"Target set to {args.temp}°F (confirmed in {t:.1f}s)")

        elif args.command == "mode":
            t = await ac.set_mode(args.mode)
            print(f"Mode set to {args.mode} (confirmed in {t:.1f}s)")

        elif args.command == "fan":
            t = await ac.set_fan_speed(args.speed)
            print(f"Fan set to {args.speed} (confirmed in {t:.1f}s)")

    finally:
        await ac.disconnect()

def main() -> None:
    args = build_parser().parse_args()
    try:
        asyncio.run(run(args))
    except (ValueError, TimeoutError, ConnectionError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()