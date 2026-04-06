from __future__ import annotations

import time
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP

from .client import (
    capture_snapshot,
    get_workspace_root,
    make_client,
    norm_to_center_coords,
    resolve_workspace_path,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
BUTTONS = ("left", "middle", "right", "up", "down")
KEY_STATES = ("press", "down", "up")

mcp = FastMCP(
    name="openclaw-kvm-operator",
    instructions=(
        "Operate a no-install target computer through PiKVM. Prefer keyboard navigation first, "
        "re-capture the screen after each important action, and keep destructive actions behind human approval."
    ),
)

def _read_repo_file(name: str) -> str:
    return (REPO_ROOT / name).read_text(encoding="utf-8")


@mcp.resource("pikvm://operator-loop", mime_type="text/markdown", name="PiKVM Operator Loop")
def operator_loop_resource() -> str:
    return _read_repo_file("OPENCLAW_OPERATOR_LOOP.md")


@mcp.resource("pikvm://readme", mime_type="text/markdown", name="OpenClaw KVM Operator README")
def readme_resource() -> str:
    return _read_repo_file("README.md")


@mcp.tool(description="Show PiKVM auth, HID, streamer, and resolution status.")
def pikvm_status() -> dict:
    client = make_client()
    return client.status()


@mcp.tool(description="Capture a screenshot from PiKVM to a workspace path OpenClaw can read.")
def pikvm_snapshot(
    out_path: str = "tmp/kvm-latest.jpg",
    full: bool = False,
    max_width: int | None = None,
    max_height: int | None = None,
    quality: int | None = None,
    save: bool = False,
    load: bool = False,
) -> dict:
    client = make_client()
    return capture_snapshot(
        client,
        out_path=out_path,
        full=full,
        max_width=max_width,
        max_height=max_height,
        quality=quality,
        save=save,
        load=load,
    )


@mcp.tool(description="OCR the current PiKVM screen or a rectangular region.")
def pikvm_ocr(
    langs: str = "eng",
    left: int | None = None,
    top: int | None = None,
    right: int | None = None,
    bottom: int | None = None,
) -> dict:
    client = make_client()
    text = client.ocr(langs=langs, left=left, top=top, right=right, bottom=bottom)
    return {
        "ok": True,
        "langs": langs,
        "region": {"left": left, "top": top, "right": right, "bottom": bottom},
        "text": text,
    }


@mcp.tool(description="Type text on the target machine through PiKVM HID.")
def pikvm_type(text: str, slow: bool = False, delay: float = 0.02) -> dict:
    client = make_client()
    return client.type_text(text, slow=slow, delay=delay)


@mcp.tool(description="Send a keyboard shortcut like 'ControlLeft,KeyL' through PiKVM HID.")
def pikvm_shortcut(keys: str) -> dict:
    client = make_client()
    return client.shortcut(keys)


@mcp.tool(description="Send a single key event. state=press is the normal keypress; down/up are for manual key state control.")
def pikvm_key(key: str, state: Literal["press", "down", "up"] = "press", finish: bool = True) -> dict:
    if state not in KEY_STATES:
        raise ValueError(f"state must be one of: {', '.join(KEY_STATES)}")
    pressed_state = None if state == "press" else state == "down"
    client = make_client()
    return client.key(key, state=pressed_state, finish=finish)


@mcp.tool(description="Move the mouse to a normalized screen position where x/y are 0.0 to 1.0.")
def pikvm_move_norm(x: float, y: float) -> dict:
    client = make_client()
    width, height = client.get_resolution()
    to_x, to_y = norm_to_center_coords(x, y, width, height)
    result = client.mouse_move(to_x, to_y)
    return {
        "ok": True,
        "sourceResolution": {"width": width, "height": height},
        "normalized": {"x": x, "y": y},
        "pikvm": {"to_x": to_x, "to_y": to_y},
        "result": result,
    }


@mcp.tool(description="Move the mouse to a normalized screen position and click there.")
def pikvm_click_norm(
    x: float,
    y: float,
    button: Literal["left", "middle", "right", "up", "down"] = "left",
    count: int = 1,
    pause_ms: int = 80,
) -> dict:
    if button not in BUTTONS:
        raise ValueError(f"button must be one of: {', '.join(BUTTONS)}")
    client = make_client()
    width, height = client.get_resolution()
    to_x, to_y = norm_to_center_coords(x, y, width, height)
    client.mouse_move(to_x, to_y)
    time.sleep(pause_ms / 1000.0)
    for _ in range(count):
        client.mouse_button(button, state=True)
        time.sleep(pause_ms / 1000.0)
        client.mouse_button(button, state=False)
        time.sleep(pause_ms / 1000.0)
    return {
        "ok": True,
        "sourceResolution": {"width": width, "height": height},
        "normalized": {"x": x, "y": y},
        "pikvm": {"to_x": to_x, "to_y": to_y},
        "button": button,
        "count": count,
    }


@mcp.tool(description="Click the current mouse position.")
def pikvm_click(
    button: Literal["left", "middle", "right", "up", "down"] = "left",
    count: int = 1,
    pause_ms: int = 80,
) -> dict:
    if button not in BUTTONS:
        raise ValueError(f"button must be one of: {', '.join(BUTTONS)}")
    client = make_client()
    for _ in range(count):
        client.mouse_button(button, state=True)
        time.sleep(pause_ms / 1000.0)
        client.mouse_button(button, state=False)
        time.sleep(pause_ms / 1000.0)
    return {"ok": True, "button": button, "count": count}


@mcp.tool(description="Move the mouse by a relative offset.")
def pikvm_move_relative(dx: int, dy: int) -> dict:
    client = make_client()
    return client.mouse_relative(dx, dy)


@mcp.tool(description="Scroll the mouse wheel by relative deltas.")
def pikvm_scroll(dx: int = 0, dy: int = 0) -> dict:
    client = make_client()
    return client.mouse_wheel(dx, dy)


@mcp.tool(description="Set whether PiKVM HID is logically connected to the target machine.")
def pikvm_set_connected(connected: bool) -> dict:
    client = make_client()
    return client.set_connected(connected)


@mcp.tool(description="Reset PiKVM HID state if the keyboard or mouse gets wedged.")
def pikvm_reset_hid() -> dict:
    client = make_client()
    return client.reset_hid()


@mcp.tool(description="Resolve a workspace-relative path the same way the snapshot tool does. Useful for debugging path issues.")
def pikvm_resolve_workspace_path(path: str = "tmp/kvm-latest.jpg") -> dict:
    resolved = resolve_workspace_path(path)
    return {
        "ok": True,
        "workspaceRoot": str(get_workspace_root()),
        "input": path,
        "resolved": str(resolved),
    }


@mcp.tool(description="Return the operator-loop instructions as text so OpenClaw can remind itself how to drive the target safely.")
def pikvm_operator_loop() -> dict:
    return {
        "ok": True,
        "workspaceRoot": str(get_workspace_root()),
        "instructions": _read_repo_file("OPENCLAW_OPERATOR_LOOP.md"),
    }


@mcp.tool(description="Return a compact summary of the MCP server configuration expected by OpenClaw.")
def pikvm_openclaw_config_summary() -> dict:
    return {
        "ok": True,
        "repoRoot": str(REPO_ROOT),
        "currentWorkspaceRoot": str(get_workspace_root()),
        "recommendedCommand": "python",
        "recommendedArgs": ["-m", "openclaw_kvm_operator.mcp_server"],
        "recommendedCwd": str(REPO_ROOT),
        "recommendedEnvKeys": ["PIKVM_WORKSPACE_ROOT"],
        "note": "Set PIKVM_WORKSPACE_ROOT to the OpenClaw workspace root on the operator laptop so snapshot files land where OpenClaw can read them.",
    }


def main() -> int:
    mcp.run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
