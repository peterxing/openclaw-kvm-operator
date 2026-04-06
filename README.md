# OpenClaw KVM Operator

A **PiKVM-backed MCP server + CLI** for letting **OpenClaw on a third-party laptop** operate a computer that **cannot install software**.

The target machine runs nothing. PiKVM handles screen capture plus USB keyboard/mouse emulation. OpenClaw reads the captured screen, decides what to do, and acts through MCP tools instead of shelling out through `exec` for every step.

## What this gives you

- **No software on the target computer**
- **Proper MCP tool surface** for OpenClaw
- **CLI still works** for manual debugging
- **Workspace-safe snapshots** so OpenClaw can read the captured screen from disk
- A sane observe -> decide -> act loop for remote hands automation

## Architecture

```text
OpenClaw
  -> MCP tool call: pikvm_snapshot / pikvm_click_norm / pikvm_type / ...
  -> local MCP server on the operator laptop
  -> PiKVM HTTP API
  -> HDMI capture + USB HID emulation
  -> target computer
```

## Recommended hardware

Use **PiKVM**.

Why:
- documented API
- snapshot endpoint
- keyboard/mouse HID endpoints
- less stupid than trying to reverse-engineer a closed box

## Project layout

- `openclaw_kvm_operator/client.py` — PiKVM client + shared helpers
- `openclaw_kvm_operator/cli.py` — CLI wrapper
- `openclaw_kvm_operator/mcp_server.py` — stdio MCP server for OpenClaw
- `pikvm_control.py` — backward-compatible CLI shim
- `mcp_server.py` — repo-root MCP entrypoint shim
- `register-openclaw-mcp.ps1` — register the server with OpenClaw
- `openclaw-mcp-config-example.json5` — config snippet
- `OPENCLAW_OPERATOR_LOOP.md` — how the agent should actually behave

## Setup

### 1) Hardware

Connect the target machine to PiKVM:
- target video out -> PiKVM video in
- PiKVM USB HID -> target USB port
- put PiKVM on the network

### 2) Configure

```powershell
cd <PATH-TO-REPO>
copy .env.example .env
```

Fill in:
- `PIKVM_BASE_URL`
- `PIKVM_USERNAME`
- `PIKVM_PASSWORD`

Set `PIKVM_WORKSPACE_ROOT` to the OpenClaw workspace root on that laptop. If the repo itself lives inside the workspace, using `.` is fine.

### 3) Install dependencies

```powershell
python -m pip install -r requirements.txt
```

Or install as a package:

```powershell
python -m pip install -e .
```

## CLI usage

The old CLI flow still works:

```powershell
python pikvm_control.py status
python pikvm_control.py snapshot --out tmp\kvm-latest.jpg
python pikvm_control.py click-norm --x 0.78 --y 0.52
python pikvm_control.py type --text "Peter"
```

## MCP usage

Run the server over stdio:

```powershell
python -m openclaw_kvm_operator.mcp_server
```

Or, if installed editable:

```powershell
openclaw-kvm-mcp
```

### Exposed tools

- `pikvm_status`
- `pikvm_snapshot`
- `pikvm_ocr`
- `pikvm_type`
- `pikvm_shortcut`
- `pikvm_key`
- `pikvm_move_norm`
- `pikvm_click_norm`
- `pikvm_click`
- `pikvm_move_relative`
- `pikvm_scroll`
- `pikvm_set_connected`
- `pikvm_reset_hid`
- `pikvm_resolve_workspace_path`
- `pikvm_operator_loop`
- `pikvm_openclaw_config_summary`

### Exposed resources

- `pikvm://operator-loop`
- `pikvm://readme`

## Register with OpenClaw

### Fast path

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\register-openclaw-mcp.ps1
```

That writes a saved MCP server definition like this:

```json5
{
  mcp: {
    servers: {
      "openclaw-kvm-operator": {
        command: "python",
        args: ["-m", "openclaw_kvm_operator.mcp_server"],
        cwd: "C:\\path\\to\\openclaw-kvm-operator",
        env: {
          PIKVM_WORKSPACE_ROOT: "C:\\path\\to\\openclaw\\workspace"
        }
      }
    }
  }
}
```

Or manually:

```powershell
openclaw mcp set openclaw-kvm-operator '{"command":"python","args":["-m","openclaw_kvm_operator.mcp_server"],"cwd":"C:\\path\\to\\openclaw-kvm-operator","env":{"PIKVM_WORKSPACE_ROOT":"C:\\path\\to\\openclaw\\workspace"}}'
```

## Example OpenClaw loop

1. Call `pikvm_snapshot(out_path="tmp/kvm-latest.jpg")`
2. Read `tmp/kvm-latest.jpg`
3. Decide the next safe action
4. Call `pikvm_click_norm(...)` or `pikvm_type(...)`
5. Re-capture and verify

That is the whole game.

## Safety notes

- This is effectively remote keyboard/mouse control.
- Treat PiKVM credentials as sensitive.
- Prefer LAN, Tailscale, or another private path — not raw public exposure.
- Keep destructive actions behind human approval.
- Prefer keyboard navigation before mouse pixel hunting.

## Caveats

- Some login screens and odd HID stacks can still be annoying.
- Laptop targets need usable external video output.
- OCR is helpful, but screenshots are the source of truth.

## Bottom line

This is the clean version of the earlier bridge:

**OpenClaw -> MCP server -> PiKVM API -> emulated keyboard/mouse -> target machine**
