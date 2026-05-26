#!/usr/bin/env python3

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from xml.etree import ElementTree


DEFAULT_ADB = os.environ.get("PHONEFLOW_ADB", "adb")

KEYCODES = {
    "BACK": "KEYCODE_BACK",
    "HOME": "KEYCODE_HOME",
    "ENTER": "KEYCODE_ENTER",
    "POWER": "KEYCODE_POWER",
    "TAB": "KEYCODE_TAB",
    "ESCAPE": "KEYCODE_ESCAPE",
    "DEL": "KEYCODE_DEL",
    "SPACE": "KEYCODE_SPACE",
    "APP_SWITCH": "KEYCODE_APP_SWITCH",
}


@dataclass
class UiNode:
    text: str
    content_desc: str
    clickable: bool
    bounds: str
    x: int
    y: int


class Phone:
    def __init__(self, adb: str = DEFAULT_ADB, serial: Optional[str] = None):
        self.adb = adb
        self.serial = serial or os.environ.get("PHONEFLOW_SERIAL")

    def adb_args(self, args: Iterable[str]) -> List[str]:
        command = [self.adb]
        if self.serial:
            command.extend(["-s", self.serial])
        command.extend(str(arg) for arg in args)
        return command

    def run(self, *args: str, text: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(
            self.adb_args(args),
            check=True,
            capture_output=True,
            text=text,
        )

    def devices(self) -> str:
        return self.run("devices", "-l").stdout

    def tap(self, x: int, y: int) -> None:
        self.run("shell", "input", "tap", str(x), str(y))

    def swipe(self, start_x: int, start_y: int, end_x: int, end_y: int, duration: int = 300) -> None:
        self.run(
            "shell",
            "input",
            "swipe",
            str(start_x),
            str(start_y),
            str(end_x),
            str(end_y),
            str(duration),
        )

    def press(self, key: str) -> None:
        keycode = KEYCODES.get(key.upper(), key)
        self.run("shell", "input", "keyevent", keycode)

    def home(self) -> None:
        self.press("HOME")

    def back(self) -> None:
        self.press("BACK")

    def type_text(self, value: str) -> None:
        self.run("shell", "input", "text", escape_adb_text(value))

    def wait(self, seconds: float) -> None:
        time.sleep(seconds)

    def open_app(self, package: str) -> None:
        self.run("shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1")

    def screenshot(self, save_as: str) -> Path:
        output = Path(save_as)
        output.parent.mkdir(parents=True, exist_ok=True)
        image = self.run("exec-out", "screencap", "-p", text=False).stdout
        output.write_bytes(image)
        return output

    def ui_nodes(self) -> List[UiNode]:
        self.run("shell", "uiautomator", "dump", "/sdcard/window.xml")
        xml = self.run("exec-out", "cat", "/sdcard/window.xml").stdout
        root = ElementTree.fromstring(xml)
        nodes = []

        for element in root.iter("node"):
            bounds = element.attrib.get("bounds", "")
            center = center_from_bounds(bounds)
            if not center:
                continue
            nodes.append(
                UiNode(
                    text=element.attrib.get("text", ""),
                    content_desc=element.attrib.get("content-desc", ""),
                    clickable=element.attrib.get("clickable") == "true",
                    bounds=bounds,
                    x=center[0],
                    y=center[1],
                )
            )
        return nodes

    def find_text(self, text: str, contains: bool = False, clickable_only: bool = True) -> Optional[UiNode]:
        return self.find_node("text", text, contains=contains, clickable_only=clickable_only)

    def find_desc(self, content_desc: str, contains: bool = False, clickable_only: bool = True) -> Optional[UiNode]:
        return self.find_node("content_desc", content_desc, contains=contains, clickable_only=clickable_only)

    def find_node(self, field: str, value: str, contains: bool = False, clickable_only: bool = True) -> Optional[UiNode]:
        needle = value.lower()
        for node in self.ui_nodes():
            if clickable_only and not node.clickable:
                continue
            actual = getattr(node, field).lower()
            matched = needle in actual if contains else actual == needle
            if matched:
                return node
        return None

    def tap_text(self, text: str, contains: bool = False, clickable_only: bool = True) -> UiNode:
        node = self.find_text(text, contains=contains, clickable_only=clickable_only)
        if not node:
            raise RuntimeError(f"Could not find text: {text}")
        self.tap(node.x, node.y)
        return node

    def tap_desc(self, content_desc: str, contains: bool = False, clickable_only: bool = True) -> UiNode:
        node = self.find_desc(content_desc, contains=contains, clickable_only=clickable_only)
        if not node:
            raise RuntimeError(f"Could not find content description: {content_desc}")
        self.tap(node.x, node.y)
        return node

    def wait_until_text(self, text: str, timeout: float = 10, contains: bool = False) -> UiNode:
        deadline = time.time() + timeout
        while time.time() < deadline:
            node = self.find_text(text, contains=contains, clickable_only=False)
            if node:
                return node
            time.sleep(0.5)
        raise RuntimeError(f"Timed out waiting for text: {text}")


def escape_adb_text(value: str) -> str:
    replacements = {
        " ": "%s",
        "\\": "\\\\",
        "&": "\\&",
        "<": "\\<",
        ">": "\\>",
        "(": "\\(",
        ")": "\\)",
        ";": "\\;",
        "|": "\\|",
    }
    return "".join(replacements.get(char, char) for char in str(value))


def center_from_bounds(bounds: str) -> Optional[tuple]:
    match = re.match(r"^\[(\d+),(\d+)\]\[(\d+),(\d+)\]$", bounds)
    if not match:
        return None
    left, top, right, bottom = [int(item) for item in match.groups()]
    return round((left + right) / 2), round((top + bottom) / 2)


def run_workflow(phone: Phone, workflow_path: Path) -> None:
    workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
    steps = workflow.get("steps", [])
    print(f"Running {workflow.get('name', workflow_path.name)} ({len(steps)} steps)")

    for index, step in enumerate(steps, start=1):
        step_type = step["type"]
        print(f"[{index}] {step_type}")
        run_step(phone, step, workflow_path.parent)

    print("Done")


def run_step(phone: Phone, step: Dict[str, Any], base_dir: Path) -> None:
    step_type = step["type"]

    if step_type == "tap":
        phone.tap(step["x"], step["y"])
    elif step_type == "tap_text":
        phone.tap_text(step["text"], contains=step.get("match") == "contains", clickable_only=step.get("clickable_only", True))
    elif step_type == "tap_desc":
        phone.tap_desc(
            step.get("content_desc") or step.get("text"),
            contains=step.get("match") == "contains",
            clickable_only=step.get("clickable_only", True),
        )
    elif step_type == "input_text":
        phone.type_text(step["text"])
    elif step_type == "press":
        phone.press(step["key"])
    elif step_type == "wait":
        phone.wait(step.get("ms", 1000) / 1000)
    elif step_type == "swipe":
        phone.swipe(step["from"][0], step["from"][1], step["to"][0], step["to"][1], step.get("duration", 300))
    elif step_type == "open_app":
        phone.open_app(step["package"])
    elif step_type == "screenshot":
        output = base_dir / step.get("save_as", f"screenshot-{int(time.time())}.png")
        saved = phone.screenshot(str(output))
        print(f"    saved {saved}")
    elif step_type == "wait_until_text":
        phone.wait_until_text(step["text"], timeout=step.get("timeout_ms", 10000) / 1000, contains=step.get("match") == "contains")
    elif step_type == "assert_text":
        if not phone.find_text(step["text"], contains=step.get("match") == "contains", clickable_only=False):
            raise RuntimeError(f"Assertion failed. Text not found: {step['text']}")
    else:
        raise RuntimeError(f"Unknown step type: {step_type}")


def dump_ui(phone: Phone) -> None:
    for node in phone.ui_nodes():
        if node.text or node.content_desc:
            print(
                json.dumps(
                    {
                        "text": node.text,
                        "content_desc": node.content_desc,
                        "clickable": node.clickable,
                        "bounds": node.bounds,
                    },
                    ensure_ascii=False,
                )
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Small adb workflow runner for Android automation.")
    parser.add_argument("--adb", default=DEFAULT_ADB, help="Path to adb. Defaults to PHONEFLOW_ADB or adb in PATH.")
    parser.add_argument("--serial", default=os.environ.get("PHONEFLOW_SERIAL"), help="Optional adb device serial.")

    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("devices")
    subparsers.add_parser("dump-ui")
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("workflow")

    args = parser.parse_args()
    phone = Phone(adb=args.adb, serial=args.serial)

    if args.command == "devices":
        print(phone.devices(), end="")
    elif args.command == "dump-ui":
        dump_ui(phone)
    elif args.command == "run":
        run_workflow(phone, Path(args.workflow))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as error:
        print(error.stderr or error.stdout or str(error), file=sys.stderr)
        raise SystemExit(error.returncode)
    except Exception as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
