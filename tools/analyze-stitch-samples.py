"""Offline QA for long-screenshot displacement detection.

This script is intentionally independent from the text shown in the screenshots.
It measures visual overlap between consecutive images and reports the strongest
and runner-up vertical shifts.  It is a development/QA tool; the distributable
shortcut does not upload screenshots or call this script.
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


def load_gray(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(ImageOps.grayscale(image), dtype=np.int16)


def load_rgb(path: Path) -> Image.Image:
    with Image.open(path) as image:
        return image.convert("RGB")


def jpeg_size(image: Image.Image, quality: int = 32) -> int:
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=quality, optimize=False)
    return output.tell()


def overlay_coarse_search(
    previous: Image.Image,
    current: Image.Image,
    reference_percent: float = 0.12,
    band_percent: float = 0.12,
    step: int = 1,
    analysis_width: int = 80,
) -> dict[str, object]:
    """Prototype a fast action-native overlay/size coarse matcher.

    The full screenshots are resized once. Candidate evaluation then needs only
    a crop, one 50-percent overlay, and a file-size query/conversion.
    """

    if previous.size != current.size:
        raise ValueError(f"image dimensions differ: {previous.size} != {current.size}")
    width, height = previous.size
    inner_width = round(width * 0.88)
    left = (width - inner_width) // 2
    previous = previous.crop((left, 0, left + inner_width, height))
    current = current.crop((left, 0, left + inner_width, height))

    analysis_height = round(height * analysis_width / inner_width)
    target_size = (analysis_width, analysis_height)
    previous = previous.resize(target_size, Image.Resampling.LANCZOS)
    current = current.resize(target_size, Image.Resampling.LANCZOS)

    reference_y = round(analysis_height * reference_percent)
    band_height = round(analysis_height * band_percent)
    reference = current.crop(
        (0, reference_y, analysis_width, reference_y + band_height)
    )
    reference_size = jpeg_size(reference)
    minimum = round(analysis_height * 0.10)
    maximum = min(
        round(analysis_height * 0.75),
        analysis_height - reference_y - band_height,
    )

    scored: list[tuple[float, int, int]] = []
    for scaled_shift in range(minimum, maximum + 1, step):
        candidate_y = reference_y + scaled_shift
        candidate = previous.crop(
            (0, candidate_y, analysis_width, candidate_y + band_height)
        )
        candidate_size = jpeg_size(candidate)
        composite = Image.blend(candidate, reference, 0.5)
        composite_size = jpeg_size(composite)
        # Correct alignment adds almost no new edge complexity.
        score = abs(2 * composite_size - reference_size - candidate_size)
        scored.append((score, scaled_shift, composite_size))

    scored.sort()
    top = []
    for score, scaled_shift, composite_size in scored:
        original_shift = round(scaled_shift * height / analysis_height)
        if any(abs(original_shift - item["estimated_shift"]) < round(height * 0.01) for item in top):
            continue
        top.append(
            {
                "scaled_shift": scaled_shift,
                "estimated_shift": original_shift,
                "estimated_percent": round(original_shift / height * 100, 3),
                "score": score,
                "composite_size": composite_size,
            }
        )
        if len(top) == 5:
            break
    return {
        "analysis_size": [analysis_width, analysis_height],
        "reference_percent": reference_percent,
        "band_percent": band_percent,
        "step": step,
        "reference_y": reference_y,
        "band_height": band_height,
        "top_candidates": top,
    }


def overlay_pyramid_search(
    previous: Image.Image,
    current: Image.Image,
    reference_percent: float = 0.10,
    band_percent: float = 0.15,
) -> dict[str, object]:
    """Run the proposed two-resolution action-native candidate search."""

    width, height = previous.size
    inner_width = round(width * 0.88)
    left = (width - inner_width) // 2
    previous = previous.crop((left, 0, left + inner_width, height))
    current = current.crop((left, 0, left + inner_width, height))

    # Keep these constants aligned with the distributable Cherri source.
    coarse_width = 64
    coarse_height = round(height * coarse_width / inner_width)
    coarse_size = (coarse_width, coarse_height)
    coarse_previous = previous.resize(coarse_size, Image.Resampling.LANCZOS)
    coarse_current = current.resize(coarse_size, Image.Resampling.LANCZOS)
    coarse_reference_y = round(coarse_height * reference_percent)
    coarse_band_height = round(coarse_height * band_percent)
    coarse_reference = coarse_current.crop(
        (
            0,
            coarse_reference_y,
            coarse_width,
            coarse_reference_y + coarse_band_height,
        )
    )
    coarse_reference_size = jpeg_size(coarse_reference)
    coarse_minimum = round(coarse_height * 0.08)
    coarse_maximum = min(
        round(coarse_height * 0.74),
        coarse_height - coarse_reference_y - coarse_band_height,
    )
    zone_count = 4
    coarse_span = coarse_maximum - coarse_minimum
    coarse_quarter = round(coarse_span / 4)
    zone_ends = (
        coarse_minimum + coarse_quarter,
        coarse_minimum + coarse_quarter * 2,
        coarse_minimum + coarse_quarter * 3,
    )
    zone_best = [[999999, coarse_minimum] for _ in range(zone_count)]
    zone_second = [[999999, coarse_minimum] for _ in range(zone_count)]
    coarse_evaluations = 0
    for scaled_shift in range(coarse_minimum, coarse_maximum + 1):
        candidate_y = coarse_reference_y + scaled_shift
        candidate = coarse_previous.crop(
            (
                0,
                candidate_y,
                coarse_width,
                candidate_y + coarse_band_height,
            )
        )
        candidate_size = jpeg_size(candidate)
        composite_size = jpeg_size(Image.blend(candidate, coarse_reference, 0.5))
        score = abs(2 * composite_size - coarse_reference_size - candidate_size)
        if scaled_shift <= zone_ends[0]:
            zone = 0
        elif scaled_shift <= zone_ends[1]:
            zone = 1
        elif scaled_shift <= zone_ends[2]:
            zone = 2
        else:
            zone = 3

        # Mirror the shortcut's single-pass best/runner-up state exactly.
        if score < zone_best[zone][0]:
            if abs(scaled_shift - zone_best[zone][1]) >= 3:
                zone_second[zone] = zone_best[zone].copy()
            zone_best[zone] = [score, scaled_shift]
        elif (
            abs(scaled_shift - zone_best[zone][1]) >= 3
            and score < zone_second[zone][0]
        ):
            zone_second[zone] = [score, scaled_shift]
        coarse_evaluations += 1

    coarse_candidates = []
    for zone in range(zone_count):
        for rank, (score, scaled_shift) in enumerate(
            (zone_best[zone], zone_second[zone]), start=1
        ):
            original_shift = round(scaled_shift * height / coarse_height)
            coarse_candidates.append(
                {
                    "zone": zone + 1,
                    "rank": rank,
                    "scaled_shift": scaled_shift,
                    "estimated_shift": original_shift,
                    "estimated_percent": round(original_shift / height * 100, 3),
                    "score": score,
                }
            )

    analysis_width = 64
    analysis_height = round(height * analysis_width / inner_width)
    target_size = (analysis_width, analysis_height)
    previous = previous.resize(target_size, Image.Resampling.LANCZOS)
    current = current.resize(target_size, Image.Resampling.LANCZOS)
    reference_y = round(analysis_height * reference_percent)
    band_height = round(analysis_height * band_percent)
    reference = current.crop(
        (0, reference_y, analysis_width, reference_y + band_height)
    )
    reference_size = jpeg_size(reference)

    refined = []
    refined_evaluations = 0
    for coarse_item in coarse_candidates:
        center = round(coarse_item["estimated_shift"] * analysis_height / height)
        zone_scored: list[tuple[int, int]] = []
        for scaled_shift in range(center, center + 1):
            candidate_y = reference_y + scaled_shift
            if candidate_y < 0 or candidate_y + band_height > analysis_height:
                continue
            candidate = previous.crop(
                (0, candidate_y, analysis_width, candidate_y + band_height)
            )
            candidate_size = jpeg_size(candidate)
            composite_size = jpeg_size(Image.blend(candidate, reference, 0.5))
            score = abs(2 * composite_size - reference_size - candidate_size)
            zone_scored.append((score, scaled_shift))
            refined_evaluations += 1
        zone_scored.sort()
        score, scaled_shift = zone_scored[0]
        original_shift = round(scaled_shift * height / analysis_height)
        refined.append(
            {
                "zone": coarse_item["zone"],
                "rank": coarse_item["rank"],
                "scaled_shift": scaled_shift,
                "estimated_shift": original_shift,
                "estimated_percent": round(original_shift / height * 100, 3),
                "score": score,
            }
        )

    # Direct boundary centers mirror the shortcut's low-cost fallback. They
    # skip the JPEG refinement and are only reached if ranked centers fail.
    for fallback_zone, scaled_shift in enumerate(
        (
            coarse_minimum + round(coarse_quarter / 4),
            coarse_minimum + round(coarse_quarter / 4) * 2,
            coarse_minimum + round(coarse_quarter / 4) * 3,
            zone_ends[0],
            zone_ends[1],
            zone_ends[2],
            coarse_minimum,
            coarse_maximum,
        ),
        start=5,
    ):
        original_shift = round(scaled_shift * height / coarse_height)
        refined.append(
            {
                "zone": fallback_zone,
                "rank": 1,
                "scaled_shift": scaled_shift,
                "estimated_shift": original_shift,
                "estimated_percent": round(original_shift / height * 100, 3),
                "score": None,
            }
        )
    return {
        "coarse_analysis_size": [coarse_width, coarse_height],
        "coarse_evaluation_count": coarse_evaluations,
        "coarse_zone_candidates": coarse_candidates,
        "refined_analysis_size": [analysis_width, analysis_height],
        "refined_candidate_count": refined_evaluations,
        "refined_candidates": refined,
    }


def score_shift(previous: np.ndarray, current: np.ndarray, shift: int) -> float:
    """Return a robust sparse-pixel error for one candidate displacement."""

    height, width = previous.shape
    # Ignore side gutters, the status/navigation area, and the fixed bottom bar.
    x0, x1 = round(width * 0.14), round(width * 0.86)
    y0 = round(height * 0.13)
    y1 = min(round(height * 0.43), height - shift - 1)
    if y1 - y0 < round(height * 0.08):
        return float("inf")

    a = current[y0:y1:3, x0:x1:4]
    b = previous[y0 + shift : y1 + shift : 3, x0:x1:4]
    difference = np.abs(a - b)
    # The percentile term keeps a mostly blank false match from winning.
    return float(difference.mean() + np.percentile(difference, 75))


def find_shift(previous: np.ndarray, current: np.ndarray) -> dict[str, object]:
    if previous.shape != current.shape:
        raise ValueError(f"image dimensions differ: {previous.shape} != {current.shape}")

    height, _ = previous.shape
    minimum = round(height * 0.15)
    maximum = round(height * 0.75)
    scored = [(score_shift(previous, current, shift), shift) for shift in range(minimum, maximum + 1)]
    scored.sort()
    best_score, best_shift = scored[0]

    # A runner-up must be spatially separate from the best basin.
    exclusion = max(3, round(height * 0.004))
    runner_score, runner_shift = next(
        (score, shift)
        for score, shift in scored[1:]
        if abs(shift - best_shift) > exclusion
    )
    return {
        "height": height,
        "search_minimum": minimum,
        "search_maximum": maximum,
        "best_shift": best_shift,
        "best_shift_percent": round(best_shift / height * 100, 3),
        "best_score": round(best_score, 4),
        "runner_up_shift": runner_shift,
        "runner_up_shift_percent": round(runner_shift / height * 100, 3),
        "runner_up_score": round(runner_score, 4),
        "score_ratio": round(runner_score / best_score, 4),
        "stitched_height_increment": best_shift,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("images", nargs="+", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if len(args.images) < 2:
        parser.error("provide at least two screenshots")

    arrays = [load_gray(path) for path in args.images]
    rgb_images = [load_rgb(path) for path in args.images]
    seams = [find_shift(arrays[index - 1], arrays[index]) for index in range(1, len(arrays))]
    overlay_searches = [
        overlay_pyramid_search(rgb_images[index - 1], rgb_images[index])
        for index in range(1, len(rgb_images))
    ]
    result = {
        "images": [str(path.resolve()) for path in args.images],
        "seams": seams,
        "overlay_coarse_searches": overlay_searches,
        "expected_output_height": arrays[0].shape[0]
        + sum(int(seam["stitched_height_increment"]) for seam in seams),
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for index, seam in enumerate(seams, start=1):
            print(
                f"seam {index}: shift={seam['best_shift']} "
                f"({seam['best_shift_percent']}%), score={seam['best_score']}, "
                f"runner={seam['runner_up_shift']} ({seam['runner_up_score']}), "
                f"ratio={seam['score_ratio']}"
            )
        print(f"expected output height: {result['expected_output_height']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
