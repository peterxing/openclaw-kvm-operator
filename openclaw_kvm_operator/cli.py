from __future__ import annotations

import argparse
import json
import sys
import time

from .client import (
    capture_snapshot,
    get_default_snapshot_path,
    get_preview_max_height,
    get_preview_max_width,
    get_preview_quality,
    make_client,
    norm_to_center_coords,
)


def dump_json(payload):
    print(json.dumps(payload, indent=2))


def cmd_status(args: argparse.Namespace) -> None:
    client = make_client()
    dump_json(client.status())


def cmd_snapshot(args: argparse.Namespace) -> None:
    client = make_client()
    dump_json(
        capture_snapshot(
            client,
            out_path=args.out,
            full=args.full,
            max_width=args.max_width,
            max_height=args.max_height,
            quality=args.quality,
            save=args.save,
            load=args.load,
        )
    )


def cmd_ocr(args: argparse.Namespace) -> None:
    client = make_client()
    text = client.ocr(
        langs=args.langs,
        left=args.left,
        top=args.top,
        right=args.right,
        bottom=args.bottom,
    )
    sys.stdout.write(text)


def cmd_type(args: argparse.Namespace) -> None:
    client = make_client()
    dump_json(client.type_text(args.text, slow=args.slow, delay=args.delay))


def cmd_shortcut(args: argparse.Namespace) -> None:
    client = make_client()
    dump_json(client.shortcut(args.keys))


def cmd_key(args: argparse.Namespace) -> None:
    client = make_client()
    state = None
    if args.down:
        state = True
    elif args.up:
        state = False
    dump_json(client.key(args.key, state=state, finish=not args.no_finish))


def cmd_move_norm(args: argparse.Namespace) -> None:
    client = make_client()
    width, height = client.get_resolution()
    to_x, to_y = norm_to_center_coords(args.x, args.y, width, height)
    result = client.mouse_move(to_x, to_y)
    dump_json(
        {
            "ok": True,
            "sourceResolution": {"width": width, "height": height},
            "normalized": {"x": args.x, "y": args.y},
            "pikvm": {"to_x": to_x, "to_y": to_y},
            "result": result,
        }
    )


def cmd_click_norm(args: argparse.Namespace) -> None:
    client = make_client()
    width, height = client.get_resolution()
    to_x, to_y = norm_to_center_coords(args.x, args.y, width, height)
    client.mouse_move(to_x, to_y)
    time.sleep(args.pause_ms / 1000.0)
    for _ in range(args.count):
        client.mouse_button(args.button, state=True)
        time.sleep(args.pause_ms / 1000.0)
        client.mouse_button(args.button, state=False)
        time.sleep(args.pause_ms / 1000.0)
    dump_json(
        {
            "ok": True,
            "sourceResolution": {"width": width, "height": height},
            "normalized": {"x": args.x, "y": args.y},
            "pikvm": {"to_x": to_x, "to_y": to_y},
            "button": args.button,
            "count": args.count,
        }
    )


def cmd_click(args: argparse.Namespace) -> None:
    client = make_client()
    for _ in range(args.count):
        client.mouse_button(args.button, state=True)
        time.sleep(args.pause_ms / 1000.0)
        client.mouse_button(args.button, state=False)
        time.sleep(args.pause_ms / 1000.0)
    dump_json({"ok": True, "button": args.button, "count": args.count})


def cmd_move_relative(args: argparse.Namespace) -> None:
    client = make_client()
    dump_json(client.mouse_relative(args.dx, args.dy))


def cmd_scroll(args: argparse.Namespace) -> None:
    client = make_client()
    dump_json(client.mouse_wheel(args.dx, args.dy))


def cmd_set_connected(args: argparse.Namespace) -> None:
    client = make_client()
    dump_json(client.set_connected(args.connected))


def cmd_reset_hid(args: argparse.Namespace) -> None:
    client = make_client()
    dump_json(client.reset_hid())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OpenClaw PiKVM operator bridge")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("status", help="Show PiKVM status")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("snapshot", help="Capture a screenshot from PiKVM")
    p.add_argument(
        "--out",
        required=False,
        default=get_default_snapshot_path(),
        help="Workspace-relative or absolute path to write the JPEG snapshot",
    )
    p.add_argument("--full", action="store_true", help="Request full snapshot instead of preview")
    p.add_argument("--max-width", type=int, default=get_preview_max_width())
    p.add_argument("--max-height", type=int, default=get_preview_max_height())
    p.add_argument("--quality", type=int, default=get_preview_quality())
    p.add_argument("--save", action="store_true", help="Ask PiKVM to save the snapshot")
    p.add_argument("--load", action="store_true", help="Ask PiKVM to load an existing saved snapshot")
    p.set_defaults(func=cmd_snapshot)

    p = sub.add_parser("ocr", help="OCR the current screen or region")
    p.add_argument("--langs", default="eng")
    p.add_argument("--left", type=int)
    p.add_argument("--top", type=int)
    p.add_argument("--right", type=int)
    p.add_argument("--bottom", type=int)
    p.set_defaults(func=cmd_ocr)

    p = sub.add_parser("type", help="Type text on the target machine")
    p.add_argument("--text", required=True)
    p.add_argument("--slow", action="store_true")
    p.add_argument("--delay", type=float, default=0.02)
    p.set_defaults(func=cmd_type)

    p = sub.add_parser("shortcut", help="Send a keyboard shortcut")
    p.add_argument("--keys", required=True, help="Comma-separated PiKVM key names")
    p.set_defaults(func=cmd_shortcut)

    p = sub.add_parser("key", help="Send a single key event")
    p.add_argument("--key", required=True)
    state = p.add_mutually_exclusive_group()
    state.add_argument("--down", action="store_true")
    state.add_argument("--up", action="store_true")
    p.add_argument("--no-finish", action="store_true")
    p.set_defaults(func=cmd_key)

    p = sub.add_parser("move-norm", help="Move mouse to normalized screen position")
    p.add_argument("--x", type=float, required=True)
    p.add_argument("--y", type=float, required=True)
    p.set_defaults(func=cmd_move_norm)

    p = sub.add_parser("click-norm", help="Move mouse to normalized screen position and click")
    p.add_argument("--x", type=float, required=True)
    p.add_argument("--y", type=float, required=True)
    p.add_argument("--button", default="left", choices=["left", "middle", "right", "up", "down"])
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--pause-ms", type=int, default=80)
    p.set_defaults(func=cmd_click_norm)

    p = sub.add_parser("click", help="Click current mouse position")
    p.add_argument("--button", default="left", choices=["left", "middle", "right", "up", "down"])
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--pause-ms", type=int, default=80)
    p.set_defaults(func=cmd_click)

    p = sub.add_parser("move-relative", help="Move mouse by a relative offset")
    p.add_argument("--dx", type=int, required=True)
    p.add_argument("--dy", type=int, required=True)
    p.set_defaults(func=cmd_move_relative)

    p = sub.add_parser("scroll", help="Scroll mouse wheel")
    p.add_argument("--dx", type=int, default=0)
    p.add_argument("--dy", type=int, required=True)
    p.set_defaults(func=cmd_scroll)

    p = sub.add_parser("set-connected", help="Set HID connected state")
    connected = p.add_mutually_exclusive_group(required=True)
    connected.add_argument("--on", dest="connected", action="store_true")
    connected.add_argument("--off", dest="connected", action="store_false")
    p.set_defaults(func=cmd_set_connected)

    p = sub.add_parser("reset-hid", help="Reset HID state")
    p.set_defaults(func=cmd_reset_hid)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
