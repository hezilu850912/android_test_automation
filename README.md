# Phoneflow

Phoneflow turns Android phone actions into simple editable JSON workflows.

It is a tiny, zero-dependency Python runner built on top of `adb`. Instead of
asking users to write raw ADB commands or Python scripts, Phoneflow lets them
compose repeatable Android workflows as JSON steps.

## Example

```json
{
  "name": "settings-about-phone",
  "steps": [
    { "type": "press", "key": "HOME" },
    { "type": "wait", "ms": 800 },
    { "type": "tap_text", "text": "Settings" },
    { "type": "wait_until_text", "text": "Connections", "timeout_ms": 6000 },
    { "type": "swipe", "from": [540, 1850], "to": [540, 450], "duration": 600 },
    { "type": "tap_text", "text": "About phone", "clickable_only": false },
    { "type": "screenshot", "save_as": "artifacts/settings-about-phone.png" }
  ]
}
```

This can be useful for factory workflows, device checks, QA steps, app setup,
screenshots, and other repeatable Android phone operations.

## Requirements

- Python 3.9+
- Android Platform Tools
- An Android phone with USB debugging enabled

## Quick Start

Clone or download this project, connect an Android phone, then run:

```bash
python phoneflow.py devices
python phoneflow.py run examples/settings-about-phone.json
```

Inspect the current phone screen:

```bash
python phoneflow.py dump-ui
```

`dump-ui` prints visible text, content descriptions, clickability, and bounds.
Use it when a workflow cannot find a button or label.

## Windows

If `adb.exe` is not in PATH, pass the full path:

```powershell
python phoneflow.py --adb "C:\platform-tools\adb.exe" devices
python phoneflow.py --adb "C:\platform-tools\adb.exe" run examples\settings-about-phone.json
```

If the device shows as `unauthorized`, unlock the phone and accept the USB
debugging prompt.

## Workflow Steps

| Step | Purpose | Example |
|---|---|---|
| `tap` | Tap fixed screen coordinates | `{ "type": "tap", "x": 415, "y": 670 }` |
| `tap_text` | Tap a UI node by visible text | `{ "type": "tap_text", "text": "Settings" }` |
| `tap_desc` | Tap a UI node by content description | `{ "type": "tap_desc", "content_desc": "Tab, Devices" }` |
| `input_text` | Type text | `{ "type": "input_text", "text": "hello world" }` |
| `press` | Press an Android key | `{ "type": "press", "key": "HOME" }` |
| `wait` | Wait a fixed number of milliseconds | `{ "type": "wait", "ms": 1000 }` |
| `swipe` | Swipe from one point to another | `{ "type": "swipe", "from": [540, 1850], "to": [540, 450], "duration": 600 }` |
| `open_app` | Open an app by package name | `{ "type": "open_app", "package": "com.amazon.dee.app" }` |
| `screenshot` | Save a phone screenshot | `{ "type": "screenshot", "save_as": "artifacts/result.png" }` |
| `wait_until_text` | Wait until text appears | `{ "type": "wait_until_text", "text": "Continue", "timeout_ms": 10000 }` |
| `assert_text` | Fail if text is not present | `{ "type": "assert_text", "text": "Success" }` |

Common `press` keys:

```json
{ "type": "press", "key": "HOME" }
{ "type": "press", "key": "BACK" }
{ "type": "press", "key": "ENTER" }
{ "type": "press", "key": "POWER" }
{ "type": "press", "key": "APP_SWITCH" }
```

## Text vs Content Description

Some UI labels are visible but not directly clickable. In that case, inspect the
screen:

```bash
python phoneflow.py dump-ui
```

If a clickable parent node has a `content_desc`, use `tap_desc` instead of
`tap_text`.

## Repository Layout

```text
phoneflow.py                         Core runner and Python API
examples/open-alexa.json             Example workflow for Alexa
examples/settings-about-phone.json   Example workflow for Android Settings
README.md                            Project documentation
```

## Privacy Notes

Before publishing or sharing workflows, make sure they do not contain private
device data, account information, customer names, internal factory processes, or
screenshots with sensitive content.

## License

MIT
