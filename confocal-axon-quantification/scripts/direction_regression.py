#!/usr/bin/env python3
"""Coordinate-invariance regression for automatic proximal-to-distal direction."""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path


def load_auto_module():
    module_path = Path(__file__).with_name("auto_injury.py")
    spec = importlib.util.spec_from_file_location("confocal_auto_injury", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def transform_case(image, dx, dy, case_name):
    import numpy as np
    from PIL import Image

    height, width = image.shape
    identity = {
        "inverse_point": lambda x, y: (x, y),
        "inverse_vector": lambda vx, vy: (vx, vy),
    }
    if case_name == "identity":
        return image, dx, dy, identity
    if case_name in {"rot90", "rot180", "rot270", "flip_x", "flip_y", "transpose"}:
        if case_name == "rot90":
            transformed = np.rot90(image, 1)
            dx_out, dy_out = dy, dx
            inverse_point = lambda x, y: ((width - 1 - y) * dx + 0.5 * dx, (x + 0.5) * dy)
            inverse_vector = lambda vx, vy: (-vy, vx)
        elif case_name == "rot180":
            transformed = np.rot90(image, 2)
            dx_out, dy_out = dx, dy
            inverse_point = lambda x, y: ((width - 1 - x) * dx + 0.5 * dx, (height - 1 - y) * dy + 0.5 * dy)
            inverse_vector = lambda vx, vy: (-vx, -vy)
        elif case_name == "rot270":
            transformed = np.rot90(image, 3)
            dx_out, dy_out = dy, dx
            inverse_point = lambda x, y: ((y + 0.5) * dx, (height - 1 - x) * dy + 0.5 * dy)
            inverse_vector = lambda vx, vy: (vy, -vx)
        elif case_name == "flip_x":
            transformed = image[:, ::-1]
            dx_out, dy_out = dx, dy
            inverse_point = lambda x, y: (
                (width - 1 - x) * dx + 0.5 * dx,
                (y + 0.5) * dy,
            )
            inverse_vector = lambda vx, vy: (-vx, vy)
        elif case_name == "flip_y":
            transformed = image[::-1, :]
            dx_out, dy_out = dx, dy
            inverse_point = lambda x, y: (
                (x + 0.5) * dx,
                (height - 1 - y) * dy + 0.5 * dy,
            )
            inverse_vector = lambda vx, vy: (vx, -vy)
        else:
            transformed = image.T
            dx_out, dy_out = dy, dx
            inverse_point = lambda x, y: ((y + 0.5) * dx, (x + 0.5) * dy)
            inverse_vector = lambda vx, vy: (vy, vx)
        return transformed, dx_out, dy_out, {
            "inverse_point": inverse_point,
            "inverse_vector": inverse_vector,
        }
    if case_name.startswith("intensity_scale_"):
        factor = float(case_name.rsplit("_", 1)[1])
        # Test a monotonic intensity change without creating artificial clipping/saturation.
        transformed = image.astype(np.float32) * factor
        return transformed, dx, dy, identity
    if case_name.startswith("resample_"):
        factor = float(case_name.rsplit("_", 1)[1])
        new_w = max(16, int(round(width * factor)))
        new_h = max(16, int(round(height * factor)))
        transformed = np.asarray(
            Image.fromarray(image.astype(np.float32), mode="F").resize(
                (new_w, new_h), Image.Resampling.BILINEAR
            )
        ).astype(image.dtype)
        dx_out = dx * width / new_w
        dy_out = dy * height / new_h
        return transformed, dx_out, dy_out, identity
    raise ValueError(f"Unknown transform case: {case_name}")


def point_from_result(result):
    best = result["best_index"]
    point = result["centerline_xy_um"][best]
    tangent = result["tangent_xy"][best]
    return (
        (float(point[0]), float(point[1])),
        (float(tangent[0]), float(tangent[1])),
        float(result["arc_um"][best] / result["arc_um"][-1]),
    )


def regression_command(args) -> int:
    import numpy as np

    module = load_auto_module()
    image = module.load_mip(Path(args.input).expanduser().resolve())
    saturation_value, _ = module.infer_saturation_value(image, args.saturation_value)
    baseline = module.analyze(
        image,
        args.voxel_x_um,
        args.voxel_y_um,
        saturation_value,
        args.min_search_fraction,
        args.max_search_fraction,
    )
    baseline_point, baseline_tangent, baseline_fraction = point_from_result(baseline)
    cases = args.cases or [
        "identity",
        "rot90",
        "rot180",
        "rot270",
        "flip_x",
        "flip_y",
        "transpose",
        "intensity_scale_0.65",
        "intensity_scale_1.25",
        "resample_0.75",
        "resample_1.25",
    ]
    records = []
    for case_name in cases:
        transformed, dx_t, dy_t, mapping = transform_case(
            image, args.voxel_x_um, args.voxel_y_um, case_name
        )
        sat_t, _ = module.infer_saturation_value(transformed, None)
        result = module.analyze(
            transformed,
            dx_t,
            dy_t,
            sat_t,
            args.min_search_fraction,
            args.max_search_fraction,
        )
        point_t, tangent_t, fraction_t = point_from_result(result)
        # Convert transformed physical point back to original physical coordinates.
        if case_name.startswith(("intensity_scale", "resample", "identity")):
            point_original = point_t
            tangent_original = tangent_t
        else:
            col_t = point_t[0] / dx_t - 0.5
            row_t = point_t[1] / dy_t - 0.5
            point_original = mapping["inverse_point"](col_t, row_t)
            tangent_original = mapping["inverse_vector"](*tangent_t)
        point_error = float(
            np.linalg.norm(
                np.asarray(point_original) - np.asarray(baseline_point)
            )
        )
        tangent_norm = float(np.linalg.norm(tangent_original))
        cosine = (
            float(np.dot(tangent_original, baseline_tangent) / tangent_norm)
            if tangent_norm > 0
            else 0.0
        )
        fraction_delta = abs(fraction_t - baseline_fraction)
        passed = (
            result["direction_status"] == "proximal_to_distal_automatic_reliable"
            and point_error <= args.max_point_error_um
            and cosine >= args.min_direction_cosine
            and fraction_delta <= args.max_fraction_delta
        )
        records.append(
            {
                "case": case_name,
                "direction_status": result["direction_status"],
                "injury_status": result["status"],
                "point_in_original_um": list(point_original),
                "point_error_um": point_error,
                "direction_cosine": cosine,
                "s_fraction_delta": fraction_delta,
                "passed": bool(passed),
            }
        )
    report = {
        "input": str(Path(args.input).expanduser().resolve()),
        "baseline": {
            "injury_point_um": list(baseline_point),
            "tangent_xy": list(baseline_tangent),
            "s_fraction": baseline_fraction,
            "direction_status": baseline["direction_status"],
            "direction_evidence": baseline["direction_evidence"],
        },
        "thresholds": {
            "max_point_error_um": args.max_point_error_um,
            "min_direction_cosine": args.min_direction_cosine,
            "max_fraction_delta": args.max_fraction_delta,
        },
        "all_passed": all(record["passed"] for record in records),
        "cases": records,
    }
    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["all_passed"] else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Test automatic direction under rotations, flips, intensity scaling and resampling."
    )
    parser.add_argument("input", help="Unannotated grayscale MIP (.npy/.tif/.png)")
    parser.add_argument("--voxel-x-um", type=float, required=True)
    parser.add_argument("--voxel-y-um", type=float, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--saturation-value", type=float)
    parser.add_argument("--min-search-fraction", type=float, default=0.03)
    parser.add_argument("--max-search-fraction", type=float, default=0.45)
    parser.add_argument("--max-point-error-um", type=float, default=50.0)
    parser.add_argument("--min-direction-cosine", type=float, default=0.95)
    parser.add_argument("--max-fraction-delta", type=float, default=0.03)
    parser.add_argument("--cases", nargs="*")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(regression_command(args))
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
