#!/usr/bin/env python3
"""Automatically estimate nerve centerline, proximal direction and injury origin.

The inference input must be an unannotated grayscale MIP in original XY
orientation. Human red/yellow/blue annotations are used only for calibration
and evaluation, never required at runtime. Final axon counting must still use
the original calibrated 3D volume; this MIP result is geometric evidence only.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any


def load_mip(path: Path):
    import numpy as np
    from PIL import Image

    suffix = path.suffix.lower()
    if suffix == ".npy":
        image = np.load(path, allow_pickle=False)
    else:
        image = np.asarray(Image.open(path))
    if image.ndim != 2:
        raise ValueError(f"Automatic injury localization expects a 2D MIP, got shape {image.shape}")
    return image


def infer_saturation_value(image, requested: float | None) -> tuple[float, str]:
    import numpy as np

    if requested is not None:
        if requested <= 0:
            raise ValueError("--saturation-value must be positive")
        return float(requested), "user_supplied"
    dtype = image.dtype
    if np.issubdtype(dtype, np.integer):
        dtype_max = float(np.iinfo(dtype).max)
        observed_max = float(image.max())
        plateau_count = int(np.count_nonzero(image >= observed_max))
        plateau_min_count = max(50, int(1e-5 * image.size))
        if observed_max == dtype_max:
            return dtype_max, "dtype_maximum"
        if observed_max < 0.5 * dtype_max and plateau_count >= plateau_min_count:
            return observed_max, "observed_plateau_maximum"
        return dtype_max, "dtype_maximum"
    return float(image.max()), "floating_maximum"


def resample_to_work(image, max_side: int):
    import numpy as np
    from PIL import Image

    height, width = image.shape
    scale = min(1.0, max_side / max(height, width))
    out_w = max(16, int(round(width * scale)))
    out_h = max(16, int(round(height * scale)))
    pil = Image.fromarray(image.astype("float32"), mode="F").resize(
        (out_w, out_h), Image.Resampling.BILINEAR
    )
    return np.asarray(pil, dtype="float32"), out_w / width, out_h / height


def fit_centerline(mask, dx_um: float, dy_um: float):
    import numpy as np

    ys, xs = np.nonzero(mask)
    if xs.size < 100:
        raise RuntimeError("Tissue mask is too small for centerline fitting")
    points = np.column_stack([(xs + 0.5) * dx_um, (ys + 0.5) * dy_um])
    center = points.mean(axis=0)
    centered = points - center
    covariance = (centered.T @ centered) / max(len(points) - 1, 1)
    eigenvalues, eigenvectors = np.linalg.eigh(covariance)
    major = eigenvectors[:, int(np.argmax(eigenvalues))]
    minor = np.asarray([-major[1], major[0]])
    u = centered @ major
    v = centered @ minor
    u0, u1 = np.percentile(u, [1.0, 99.0])
    edges = np.linspace(u0, u1, 37)
    centers = []
    medians = []
    halfwidths = []
    for index in range(36):
        selected = (u >= edges[index]) & (u < edges[index + 1])
        if int(selected.sum()) < 20:
            continue
        centers.append(0.5 * (edges[index] + edges[index + 1]))
        medians.append(float(np.median(v[selected])))
        low, high = np.percentile(v[selected], [5.0, 95.0])
        halfwidths.append(float(0.5 * (high - low)))
    if len(centers) < 6:
        raise RuntimeError("Too few populated cross-sections for centerline fitting")
    centers_array = np.asarray(centers)
    medians_array = np.asarray(medians)
    polynomial = np.polyfit(centers_array, medians_array, 2)
    residual = medians_array - np.polyval(polynomial, centers_array)
    keep = np.abs(residual) <= max(3.0 * np.median(np.abs(residual)), 1e-6)
    polynomial = np.polyfit(centers_array[keep], medians_array[keep], 2)
    u_samples = np.linspace(u0, u1, 260)
    v_samples = np.polyval(polynomial, u_samples)
    line = center + u_samples[:, None] * major + v_samples[:, None] * minor
    segments = np.diff(line, axis=0)
    arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(segments, axis=1))])
    return line, arc, max(float(np.median(halfwidths)), 5.0)


def smooth(values, fraction: float = 0.025):
    from scipy import ndimage

    sigma = max(1.0, len(values) * fraction)
    return ndimage.gaussian_filter1d(values.astype(float), sigma=sigma, mode="nearest")


def analyze(
    image,
    dx_um: float,
    dy_um: float,
    saturation_value: float,
    min_fraction: float,
    max_fraction: float,
):
    import numpy as np
    from scipy import ndimage

    working, sx, sy = resample_to_work(image, max_side=760)
    dx_work = dx_um / sx
    dy_work = dy_um / sy
    mean_spacing = 0.5 * (dx_work + dy_work)
    sigma_tissue = max(1.5, 15.0 / mean_spacing)
    blurred = ndimage.gaussian_filter(working, sigma=sigma_tissue, mode="nearest")
    q50, q999 = np.percentile(blurred, [50.0, 99.9])
    threshold = q50 + 0.03 * max(q999 - q50, 1.0)
    mask = blurred >= threshold
    mask = ndimage.binary_closing(mask, iterations=3)
    mask = ndimage.binary_opening(mask, iterations=1)
    labels, count = ndimage.label(mask)
    if count > 1:
        sizes = ndimage.sum(mask, labels, range(1, count + 1))
        mask = labels == (1 + int(np.argmax(sizes)))
    mask = ndimage.binary_fill_holes(mask)
    line, arc, halfwidth_um = fit_centerline(mask, dx_work, dy_work)
    tangent = np.gradient(line, axis=0)
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1e-9)
    normal = np.column_stack([-tangent[:, 1], tangent[:, 0]])
    offsets = np.linspace(-0.45 * halfwidth_um, 0.45 * halfwidth_um, 41)
    sample_x = line[:, 0, None] + normal[:, 0, None] * offsets[None, :]
    sample_y = line[:, 1, None] + normal[:, 1, None] * offsets[None, :]
    cols = sample_x / dx_work - 0.5
    rows = sample_y / dy_work - 0.5
    valid = ndimage.map_coordinates(
        mask.astype("uint8"), [rows, cols], order=0, mode="constant", cval=0
    ).astype(bool)
    raw_sections = ndimage.map_coordinates(
        working, [rows, cols], order=1, mode="constant", cval=0.0
    )
    tissue_values = working[mask]
    high = float(np.percentile(tissue_values, 99.8))
    low = float(np.percentile(tissue_values, 25.0))
    scale = max(high - low, 1.0)
    normalized = np.clip((working - low) / scale, 0.0, 1.5)
    prefilter = ndimage.gaussian_filter(normalized, sigma=max(0.6, 2.0 / mean_spacing))
    normalized_sections = ndimage.map_coordinates(
        prefilter, [rows, cols], order=1, mode="constant", cval=0.0
    )
    local_highpass = prefilter - ndimage.gaussian_filter(
        prefilter, sigma=max(1.2, 8.0 / mean_spacing)
    )
    highpass_sections = ndimage.map_coordinates(
        local_highpass, [rows, cols], order=1, mode="constant", cval=0.0
    )
    intensity = []
    saturation = []
    texture = []
    brightness = []
    for index in range(len(arc)):
        selected = valid[index]
        if int(selected.sum()) < 5:
            intensity.append(np.nan)
            saturation.append(np.nan)
            texture.append(np.nan)
            brightness.append(np.nan)
            continue
        values = normalized_sections[index, selected]
        raw_values = raw_sections[index, selected]
        intensity.append(float(np.median(values)))
        saturation.append(float(np.mean(raw_values >= 0.99 * saturation_value)))
        texture.append(float(np.mean(np.abs(highpass_sections[index, selected]))))
        brightness.append(float(np.mean(values > 0.25)))
    profiles = {
        "intensity": np.asarray(intensity),
        "saturation": np.asarray(saturation),
        "texture": np.asarray(texture),
        "brightness": np.asarray(brightness),
    }
    finite = np.isfinite(profiles["intensity"])
    if int(finite.sum()) < 30:
        raise RuntimeError("Too little valid straightened support for automatic injury localization")
    for key, values in profiles.items():
        values[~finite] = np.nanmedian(values[finite])
        profiles[key] = smooth(values)

    # Orient the centerline using multiple corroborating profile-shape evidence,
    # not a single intensity drop.
    tail = max(8, int(0.22 * len(arc)))
    raw_fraction = arc / arc[-1]
    saturation_range = float(
        np.percentile(profiles["saturation"], 95) - np.percentile(profiles["saturation"], 5)
    )

    def end_contrast(values):
        low, high = np.percentile(values, [5.0, 95.0])
        return float(
            (np.mean(values[:tail]) - np.mean(values[-tail:])) / max(high - low, 1e-6)
        )

    def anteriority(values):
        baseline = float(np.percentile(values, 10.0))
        weights = np.maximum(values - baseline, 0.0)
        total = float(weights.sum())
        if total <= 1e-9:
            return 0.0
        centroid = float(np.sum(raw_fraction * weights) / total)
        return float(1.0 - 2.0 * centroid)

    direction_weights = {
        "intensity": 0.25,
        "brightness": 0.25,
        "texture": 0.20,
        "high_density_anteriority": 0.20,
    }
    raw_direction_evidence = {
        "intensity": end_contrast(profiles["intensity"]),
        "brightness": end_contrast(profiles["brightness"]),
        "texture": end_contrast(profiles["texture"]),
        "high_density_anteriority": anteriority(profiles["intensity"]),
    }
    if saturation_range >= 0.05:
        direction_weights["saturation"] = 0.10
        raw_direction_evidence["saturation"] = end_contrast(profiles["saturation"])
    weight_total = sum(direction_weights.values())
    weighted_direction = sum(
        direction_weights[key] * raw_direction_evidence[key] for key in direction_weights
    ) / weight_total
    if weighted_direction < 0:
        line = line[::-1]
        arc = arc[-1] - arc[::-1]
        normal = normal[::-1]
        for key in profiles:
            profiles[key] = profiles[key][::-1]
        raw_fraction = arc / arc[-1]
        raw_direction_evidence = {key: -value for key, value in raw_direction_evidence.items()}
        weighted_direction = -weighted_direction
    direction_evidence = raw_direction_evidence
    supporting_evidence_count = sum(
        1 for value in direction_evidence.values() if value >= 0.15
    )
    if weighted_direction >= 0.35 and supporting_evidence_count >= 3:
        direction_status = "proximal_to_distal_automatic_reliable"
    elif weighted_direction >= 0.20 and supporting_evidence_count >= 2:
        direction_status = "direction_approximate"
    else:
        direction_status = "direction_ambiguous"

    fraction = arc / arc[-1]
    feature_names = ["intensity", "brightness"]
    if saturation_range >= 0.2:
        feature_names.append("saturation")
    gradient_score = np.zeros(len(arc), dtype=float)
    feature_peaks = {}
    for feature in feature_names:
        values = profiles[feature]
        p05, p95 = np.percentile(values, [5.0, 95.0])
        normalized_values = (values - p05) / max(p95 - p05, 1e-6)
        derivative = -np.gradient(ndimage.gaussian_filter1d(normalized_values, 3.0), fraction)
        derivative = ndimage.gaussian_filter1d(derivative, 2.0)
        feature_peaks[feature] = derivative
        gradient_score += derivative
    search = (fraction >= min_fraction) & (fraction <= max_fraction)
    search_indices = np.flatnonzero(search)
    if search_indices.size == 0:
        raise RuntimeError("No centerline positions fall inside the injury search interval")
    best = int(search_indices[int(np.argmax(gradient_score[search_indices]))])
    positive_level = max(float(np.median(np.maximum(gradient_score[search_indices], 0.0))), 1e-6)
    peak_ratio = float(gradient_score[best] / positive_level)
    direction_confidence = min(1.0, max(0.0, weighted_direction) / 0.5)
    peak_confidence = min(1.0, max(0.0, (peak_ratio - 1.0) / 4.0))
    confidence = 0.4 * direction_confidence + 0.6 * peak_confidence
    if (
        direction_status == "proximal_to_distal_automatic_reliable"
        and peak_ratio >= 2.0
        and confidence >= 0.65
    ):
        status = "auto_reliable"
    elif (
        direction_status in {"proximal_to_distal_automatic_reliable", "direction_approximate"}
        and peak_ratio >= 1.3
    ):
        status = "auto_approximate"
    else:
        status = "auto_ambiguous"
    arc_step = float(arc[-1] / max(len(arc) - 1, 1))
    uncertainty_um = max(1.5 * arc_step, 5.0 * 0.5 * (dx_um + dy_um))
    oriented_tangent = np.gradient(line, axis=0)
    oriented_tangent /= np.maximum(
        np.linalg.norm(oriented_tangent, axis=1, keepdims=True), 1e-9
    )
    oriented_normal = np.column_stack(
        [-oriented_tangent[:, 1], oriented_tangent[:, 0]]
    )
    return {
        "working_image": working,
        "tissue_mask": mask,
        "dx_work_um": dx_work,
        "dy_work_um": dy_work,
        "centerline_xy_um": line,
        "arc_um": arc,
        "normal_xy": normal,
        "tangent_xy": oriented_tangent,
        "oriented_normal_xy": oriented_normal,
        "halfwidth_um": halfwidth_um,
        "profiles": profiles,
        "feature_derivatives": feature_peaks,
        "gradient_score": gradient_score,
        "selected_features": feature_names,
        "saturation_range": saturation_range,
        "best_index": best,
        "status": status,
        "confidence": float(confidence),
        "direction_status": direction_status,
        "direction_contrast": float(weighted_direction),
        "direction_evidence": direction_evidence,
        "supporting_direction_evidence_count": int(supporting_evidence_count),
        "peak_prominence_ratio": float(peak_ratio),
        "uncertainty_um": float(uncertainty_um),
    }


def save_overlay(result, output_path: Path, max_side: int = 760):
    import numpy as np
    from PIL import Image, ImageDraw

    working = result["working_image"]
    mask = result["tissue_mask"]
    low, high = np.percentile(working[working > np.percentile(working, 20)], [1.0, 99.7])
    display = np.clip((working - low) / max(high - low, 1.0), 0, 1)
    rgb = np.repeat((display * 255).astype(np.uint8)[:, :, None], 3, axis=2)
    boundary = mask ^ ndimage_erode(mask)
    rgb[boundary] = (0, 200, 0)
    overlay = Image.fromarray(rgb).resize(
        (max(1, int(rgb.shape[1] * min(1.0, max_side / max(rgb.shape[:2])))), max(1, int(rgb.shape[0] * min(1.0, max_side / max(rgb.shape[:2]))))),
        Image.Resampling.BILINEAR,
    )
    draw = ImageDraw.Draw(overlay)
    scale_x = overlay.width / working.shape[1]
    scale_y = overlay.height / working.shape[0]
    line = result["centerline_xy_um"]
    cols = line[:, 0] / result["dx_work_um"]
    rows = line[:, 1] / result["dy_work_um"]
    points = [(float(x * scale_x), float(y * scale_y)) for x, y in zip(cols, rows)]
    draw.line(points, fill=(0, 220, 255), width=3)
    best = result["best_index"]
    bx, by = points[best]
    radius = 8
    draw.ellipse((bx - radius, by - radius, bx + radius, by + radius), outline=(255, 0, 0), width=4)
    normal = result["normal_xy"][best]
    dx = normal[0] / result["dx_work_um"] * 30 * scale_x
    dy = normal[1] / result["dy_work_um"] * 30 * scale_y
    draw.line((bx - dx, by - dy, bx + dx, by + dy), fill=(255, 0, 0), width=3)
    draw.ellipse((points[0][0] - 6, points[0][1] - 6, points[0][0] + 6, points[0][1] + 6), fill=(255, 210, 0))
    draw.ellipse((points[-1][0] - 6, points[-1][1] - 6, points[-1][0] + 6, points[-1][1] + 6), fill=(0, 80, 255))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    overlay.save(output_path)


def ndimage_erode(mask):
    from scipy import ndimage

    return ndimage.binary_erosion(mask, iterations=2)


def infer_command(args) -> int:
    import numpy as np

    input_path = Path(args.input).expanduser().resolve()
    raw_image = load_mip(input_path)
    saturation_value, saturation_basis = infer_saturation_value(raw_image, args.saturation_value)
    result = analyze(
        raw_image,
        args.voxel_x_um,
        args.voxel_y_um,
        saturation_value,
        args.min_search_fraction,
        args.max_search_fraction,
    )
    line = result["centerline_xy_um"]
    arc = result["arc_um"]
    tangent = result["tangent_xy"]
    normal = result["oriented_normal_xy"]
    best = result["best_index"]
    fraction = arc / arc[-1]
    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    centerline_path = Path(args.centerline_output).expanduser().resolve()
    centerline_path.parent.mkdir(parents=True, exist_ok=True)
    with centerline_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["x_um", "y_um", "s_um", "tangent_x", "tangent_y", "normal_x", "normal_y"]
        )
        for index, ((x, y), s) in enumerate(zip(line, arc)):
            writer.writerow(
                [
                    f"{x:.8f}",
                    f"{y:.8f}",
                    f"{s:.8f}",
                    f"{tangent[index, 0]:.8f}",
                    f"{tangent[index, 1]:.8f}",
                    f"{normal[index, 0]:.8f}",
                    f"{normal[index, 1]:.8f}",
                ]
            )
    profiles_path = Path(args.profiles_output).expanduser().resolve()
    profiles_path.parent.mkdir(parents=True, exist_ok=True)
    with profiles_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "x_um",
                "y_um",
                "s_um",
                "s_fraction",
                "intensity_norm",
                "saturation_fraction",
                "brightness_fraction",
                "texture",
                "injury_gradient_score",
            ]
        )
        for index in range(len(arc)):
            writer.writerow(
                [
                    f"{line[index, 0]:.8f}",
                    f"{line[index, 1]:.8f}",
                    f"{arc[index]:.8f}",
                    f"{fraction[index]:.8f}",
                    f"{result['profiles']['intensity'][index]:.8f}",
                    f"{result['profiles']['saturation'][index]:.8f}",
                    f"{result['profiles']['brightness'][index]:.8f}",
                    f"{result['profiles']['texture'][index]:.8f}",
                    f"{result['gradient_score'][index]:.8f}",
                ]
            )
    payload: dict[str, Any] = {
        "method_version": "1.6.1",
        "input_mip": str(input_path),
        "manual_markers_required": False,
        "training_annotations_used_only_for_calibration": True,
        "input_shape_hw": list(raw_image.shape),
        "voxel_xy_um": [float(args.voxel_x_um), float(args.voxel_y_um)],
        "saturation_value": saturation_value,
        "saturation_value_basis": saturation_basis,
        "search_fraction_interval": [float(args.min_search_fraction), float(args.max_search_fraction)],
        "centerline_length_um": float(arc[-1]),
        "work_band_halfwidth_um": float(result["halfwidth_um"]),
        "direction": {
            "global_status": result["direction_status"],
            "committed": result["direction_status"] != "direction_ambiguous",
            "axis_convention": (
                "local centerline tangent is the physical derivative dx/ds, dy/ds after "
                "orienting s from the biologically calibrated proximal side to distal side"
            ),
            "local_tangent_source": "gradient of the oriented physical centerline",
            "weighted_evidence_score": result["direction_contrast"],
            "evidence": result["direction_evidence"],
            "supporting_evidence_count": result["supporting_direction_evidence_count"],
            "injury_to_distal_unit_vector_xy": [
                float(tangent[best, 0]),
                float(tangent[best, 1]),
            ],
            "limitation": (
                "direction is inferred end-to-end without fixed screen orientation; "
                "single intensity contrast is not sufficient, and weak/inconsistent "
                "multi-evidence support must remain direction_ambiguous with both signs retained"
            ),
        },
        "injury_origin": {
            "status": result["status"],
            "source": "automatic_mip_intensity_brightness_transition",
            "x_um": float(line[best, 0]),
            "y_um": float(line[best, 1]),
            "s_um": float(arc[best]),
            "s_fraction": float(fraction[best]),
            "uncertainty_um": result["uncertainty_um"],
            "confidence": result["confidence"],
            "peak_prominence_ratio": result["peak_prominence_ratio"],
            "selected_features": result["selected_features"],
            "saturation_feature_range": result["saturation_range"],
        },
        "outputs": {
            "centerline_csv": str(centerline_path),
            "profiles_csv": str(profiles_path),
            "overlay_png": str(Path(args.overlay_output).expanduser().resolve())
            if args.overlay_output
            else None,
        },
        "final_counting_constraint": (
            "MIP is used only for geometry/injury localization; final axon crossings "
            "must be counted in the original calibrated 3D volume."
        ),
    }
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.overlay_output:
        save_overlay(result, Path(args.overlay_output).expanduser().resolve())
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Infer proximal direction and injury origin from an unannotated grayscale MIP."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    infer = subparsers.add_parser("infer", help="Run automatic direction and injury localization.")
    infer.add_argument("input", help="Unannotated grayscale MIP (.npy/.tif/.png)")
    infer.add_argument("--voxel-x-um", type=float, required=True)
    infer.add_argument("--voxel-y-um", type=float, required=True)
    infer.add_argument("--output", required=True, help="Automatic injury JSON output")
    infer.add_argument("--centerline-output", required=True, help="Physical centerline CSV output")
    infer.add_argument("--profiles-output", required=True, help="Longitudinal feature CSV output")
    infer.add_argument("--overlay-output", help="Optional QC overlay PNG")
    infer.add_argument("--saturation-value", type=float)
    infer.add_argument("--min-search-fraction", type=float, default=0.03)
    infer.add_argument("--max-search-fraction", type=float, default=0.45)
    infer.set_defaults(func=infer_command)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.voxel_x_um <= 0 or args.voxel_y_um <= 0:
            raise ValueError("XY voxel sizes must be positive")
        if not 0 <= args.min_search_fraction < args.max_search_fraction <= 1:
            raise ValueError("Search fractions must satisfy 0 <= min < max <= 1")
        return int(args.func(args))
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
