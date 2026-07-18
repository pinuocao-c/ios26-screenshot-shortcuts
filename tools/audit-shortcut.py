"""Fail-fast structural audit for the distributable iOS Shortcut.

The unsigned plist is inspected before signing because Apple's signed AEA
container is intentionally opaque.  A signed candidate can also be supplied
to verify its container header and non-zero payload.
"""

from __future__ import annotations

import argparse
import collections
import plistlib
from pathlib import Path
from typing import Any


CONTROL_IDS = {
    "is.workflow.actions.conditional",
    "is.workflow.actions.repeat.count",
    "is.workflow.actions.repeat.each",
}


def walk(value: Any):
    yield value
    if isinstance(value, dict):
        for key, item in value.items():
            yield from walk(key)
            yield from walk(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from walk(item)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def audit_unsigned(path: Path) -> dict[str, Any]:
    require(path.is_file(), f"unsigned shortcut is missing: {path}")
    require(path.stat().st_size > 0, f"unsigned shortcut is empty: {path}")
    with path.open("rb") as stream:
        workflow = plistlib.load(stream)

    actions = workflow.get("WFWorkflowActions")
    require(isinstance(actions, list) and actions, "WFWorkflowActions is empty")
    require(workflow.get("WFWorkflowImportQuestions") == [], "import questions exist")
    require(
        workflow.get("WFWorkflowMinimumClientVersion") == 900,
        "unexpected minimum client version",
    )

    identifiers = [action.get("WFWorkflowActionIdentifier") for action in actions]
    require(all(isinstance(item, str) and item for item in identifiers), "blank action id")
    require(
        not any("unknown" in item.lower() for item in identifiers),
        "unknown action identifier exists",
    )
    flattened_strings = [item for item in walk(workflow) if isinstance(item, str)]
    require(
        not any("ask each time" in item.lower() for item in flattened_strings),
        "Ask Each Time placeholder exists",
    )

    stack: list[str] = []
    else_seen: set[str] = set()
    control_group_count = 0
    for index, action in enumerate(actions):
        identifier = action["WFWorkflowActionIdentifier"]
        if identifier not in CONTROL_IDS:
            continue
        parameters = action.get("WFWorkflowActionParameters", {})
        group = parameters.get("GroupingIdentifier")
        mode = parameters.get("WFControlFlowMode")
        require(isinstance(group, str) and group, f"control {index} has no group")
        require(mode in (0, 1, 2), f"control {index} has invalid mode {mode!r}")
        if mode == 0:
            stack.append(group)
            control_group_count += 1
        elif mode == 1:
            require(stack and stack[-1] == group, f"misnested else at action {index}")
            require(identifier == "is.workflow.actions.conditional", "else on repeat")
            require(group not in else_seen, f"duplicate else for group {group}")
            else_seen.add(group)
        else:
            require(stack and stack[-1] == group, f"misnested end at action {index}")
            stack.pop()
    require(not stack, f"unclosed control groups: {stack}")

    output_uuids = {
        parameters["UUID"]
        for action in actions
        if isinstance((parameters := action.get("WFWorkflowActionParameters")), dict)
        and isinstance(parameters.get("UUID"), str)
    }
    output_references = {
        item["OutputUUID"]
        for item in walk(actions)
        if isinstance(item, dict)
        and item.get("Type") == "ActionOutput"
        and isinstance(item.get("OutputUUID"), str)
    }
    dangling = sorted(output_references - output_uuids)
    require(not dangling, f"dangling action-output UUIDs: {dangling[:5]}")

    counts = collections.Counter(identifiers)
    expected_counts = {
        "com.apple.ShortcutsActions.ShowControlCenterAction": 1,
        "is.workflow.actions.takescreenshot": 2,
        "is.workflow.actions.overlayimageonimage": 2,
        "is.workflow.actions.image.combine": 1,
        "is.workflow.actions.savetocameraroll": 2,
    }
    for identifier, expected in expected_counts.items():
        require(
            counts[identifier] == expected,
            f"{identifier}: expected {expected}, got {counts[identifier]}",
        )

    hide = next(
        action
        for action in actions
        if action["WFWorkflowActionIdentifier"]
        == "com.apple.ShortcutsActions.ShowControlCenterAction"
    )
    require(
        hide.get("WFWorkflowActionParameters", {}).get("operation") == "hide",
        "Control Center action is not configured to hide",
    )
    for action in actions:
        if action["WFWorkflowActionIdentifier"] == "is.workflow.actions.overlayimageonimage":
            parameters = action.get("WFWorkflowActionParameters", {})
            require(parameters.get("WFShouldShowImageEditor") is False, "overlay editor enabled")
            require(parameters.get("WFOverlayImageOpacity") == "50", "overlay opacity changed")
    combine = next(
        action
        for action in actions
        if action["WFWorkflowActionIdentifier"] == "is.workflow.actions.image.combine"
    )
    combine_parameters = combine.get("WFWorkflowActionParameters", {})
    require(combine_parameters.get("WFImageCombineMode") == "Vertically", "wrong combine mode")
    require(combine_parameters.get("WFImageCombineSpacing") == 0, "non-zero image spacing")

    return {
        "file": str(path.resolve()),
        "size": path.stat().st_size,
        "actions": len(actions),
        "control_groups": control_group_count,
        "action_output_references": len(output_references),
    }


def audit_signed(path: Path) -> dict[str, Any]:
    require(path.is_file(), f"signed shortcut is missing: {path}")
    size = path.stat().st_size
    require(size > 16, f"signed shortcut is too small: {size}")
    with path.open("rb") as stream:
        header = stream.read(4)
    require(header == b"AEA1", f"unexpected signed header: {header!r}")
    return {"file": str(path.resolve()), "size": size, "header": "AEA1"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("unsigned", type=Path)
    parser.add_argument("--signed", type=Path)
    args = parser.parse_args()

    unsigned = audit_unsigned(args.unsigned)
    print(
        "PASS unsigned: "
        f"{unsigned['actions']} actions, {unsigned['control_groups']} control groups, "
        f"{unsigned['action_output_references']} output references, {unsigned['size']} bytes"
    )
    if args.signed:
        signed = audit_signed(args.signed)
        print(f"PASS signed: {signed['header']} container, {signed['size']} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
