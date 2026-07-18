"""Synthetic regression suite for the action-native coarse matcher.

Long images are converted into pairs of viewport screenshots at several scroll
distances. Fixed top and bottom controls are copied back onto the second frame,
which models common chat, Settings, and feed interfaces.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

from PIL import Image


def load_analyzer():
    path = Path(__file__).with_name("analyze-stitch-samples.py")
    spec = importlib.util.spec_from_file_location("stitch_analyzer", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_pair(source: Image.Image, shift_percent: float) -> tuple[Image.Image, Image.Image, int]:
    viewport_height = int(source.height / 1.75)
    viewport_height = max(400, min(viewport_height, source.height - 1))
    shift = round(viewport_height * shift_percent)
    if shift + viewport_height > source.height:
        raise ValueError("source is not tall enough for requested shift")

    first = source.crop((0, 0, source.width, viewport_height)).convert("RGB")
    second = source.crop(
        (0, shift, source.width, shift + viewport_height)
    ).convert("RGB")
    fixed_top = round(viewport_height * 0.08)
    fixed_bottom = round(viewport_height * 0.12)
    second.paste(first.crop((0, 0, source.width, fixed_top)), (0, 0))
    second.paste(
        first.crop(
            (
                0,
                viewport_height - fixed_bottom,
                source.width,
                viewport_height,
            )
        ),
        (0, viewport_height - fixed_bottom),
    )
    return first, second, shift


def first_full_overlap_match(
    previous: Image.Image,
    current: Image.Image,
    result: dict[str, object],
    radius: int = 32,
) -> int | None:
    """Model the shortcut's fast exact-anchor and full-overlap gate."""

    width, height = previous.size
    inner_width = round(width * 0.88)
    left = (width - inner_width) // 2
    previous = previous.crop((left, 0, left + inner_width, height))
    current = current.crop((left, 0, left + inner_width, height))
    anchor_y = round(height * 0.14)
    anchor_height = round(height * 0.02)
    current_anchor = current.crop(
        (0, anchor_y, inner_width, anchor_y + anchor_height)
    ).tobytes()
    validation_start = anchor_y
    validation_bottom = round(height * 0.92)

    zone_order = {
        3: 0,
        4: 1,
        2: 2,
        1: 3,
        5: 4,
        6: 5,
        7: 6,
        8: 7,
        9: 8,
        10: 9,
        11: 10,
        12: 11,
    }
    candidates = sorted(
        result["refined_candidates"],
        key=lambda item: (zone_order[int(item["zone"])], int(item["rank"])),
    )
    for item in candidates:
        center = int(item["estimated_shift"])
        for shift in range(center - radius, center + radius + 1):
            if shift < 0:
                continue
            candidate_anchor = previous.crop(
                (
                    0,
                    anchor_y + shift,
                    inner_width,
                    anchor_y + shift + anchor_height,
                )
            ).tobytes()
            if candidate_anchor != current_anchor:
                continue

            validation_end = validation_bottom - shift
            validation_height = validation_end - validation_start
            if validation_height < anchor_height:
                continue
            current_overlap = current.crop(
                (
                    0,
                    validation_start,
                    inner_width,
                    validation_end,
                )
            ).tobytes()
            previous_overlap = previous.crop(
                (
                    0,
                    validation_start + shift,
                    inner_width,
                    validation_bottom,
                )
            ).tobytes()
            if current_overlap == previous_overlap:
                return shift
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    analyzer = load_analyzer()

    results = []
    failed = False
    for path in args.sources:
        with Image.open(path) as opened:
            source = opened.convert("RGB")
        for percent in (value / 100 for value in range(8, 75)):
            first, second, expected = make_pair(source, percent)
            result = analyzer.overlay_pyramid_search(first, second)
            estimated = first_full_overlap_match(first, second, result)
            passed = estimated == expected
            failed = failed or not passed
            results.append(
                {
                    "source": str(path.resolve()),
                    "shift_percent": percent,
                    "expected": expected,
                    "estimated": estimated,
                    "refined_estimates": [
                        int(item["estimated_shift"])
                        for item in result["refined_candidates"]
                    ],
                    "passed": passed,
                }
            )

    report = {
        "case_count": len(results),
        "passed_count": sum(1 for item in results if item["passed"]),
        "failed_count": sum(1 for item in results if not item["passed"]),
        "cases": results,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for item in results:
            status = "PASS" if item["passed"] else "FAIL"
            print(
                f"{status} {Path(item['source']).name} "
                f"{item['shift_percent']:.0%}: expected={item['expected']} "
                f"estimated={item['estimated']} "
                f"refined={item['refined_estimates']}"
            )
        print(
            f"{report['passed_count']}/{report['case_count']} passed; "
            f"{report['failed_count']} failed"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
