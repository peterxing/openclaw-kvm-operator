# OpenClaw Operator Loop for PiKVM

Use this when OpenClaw is acting on a no-install target machine through the MCP server.

## Preferred loop

1. Call `pikvm_snapshot` to capture the current screen to a workspace path.
2. Read that image from disk.
3. Decide the next safe action.
4. Act with one of:
   - `pikvm_click_norm`
   - `pikvm_move_norm`
   - `pikvm_type`
   - `pikvm_key`
   - `pikvm_shortcut`
   - `pikvm_scroll`
5. Re-capture and verify the state changed as expected.
6. Repeat.

## Preferred action order

When possible:
1. keyboard navigation first
2. text typing second
3. mouse only when necessary

Why: it is less brittle than pixel hunting.

## Suggested tool calls

### Capture
- `pikvm_snapshot(out_path="tmp/kvm-latest.jpg")`

### OCR current screen
- `pikvm_ocr(langs="eng")`

### Click top-right-ish
- `pikvm_click_norm(x=0.92, y=0.08)`

### Type text slowly for fragile fields
- `pikvm_type(text="peter@example.com", slow=true, delay=0.03)`

### Press Enter
- `pikvm_key(key="Enter")`

### Send Ctrl+Alt+Delete equivalent sequence if needed
- `pikvm_shortcut(keys="ControlLeft,AltLeft,Delete")`

## Rules

- Re-check the screen after every important action.
- Do not spam clicks.
- Keep destructive actions behind human approval.
- If the cursor seems misaligned, re-capture and use smaller mouse movements or keyboard navigation.

## When to stop and ask a human

- destructive prompts
- password reset / account recovery / MFA enrollment
- legal or financial approvals
- anything that looks ambiguous or irreversible
