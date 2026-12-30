#!/usr/bin/env python3
"""Detect and map a human red-line injury annotation, then intersect a centerline.

The annotated JPEG is used only as geometric evidence. Quantitative intensity
must still come from the original calibrated volume.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any


def load_rgb(path: Path):
    import numpy as np
    from PIL import Image

    return np.asarray(Image.open(path).convert("RGB"))


def red_annotation_mask(image, red_min: int, red_delta: int):
    import numpy as np

    r = image[:, :, 0].astype(np.int16)
    g = image[:, :, 1].astype(np.int16)
    b = image[:, :, 2].astype(np.int16)
    return (r >= red_min) & ((r - np.maximum(g, b)) >= red_delta)


def colored_anchor_mask(image, color: str):
    import numpy as np

    r = image[:, :, 0].astype(np.int16)
    g = image[:, :, 1].astype(np.int16)
    b = image[:, :, 2].astype(np.int16)
    if color == "yellow":
        return (r >= 170) & (g >= 130) & (b <= 120) & (r - b >= 80) & (g - b >= 60) & (r - g <= 120)
    if color == "blue":
        return (b >= 130) & (b - np.maximum(r, g) >= 45)
    raise ValueError(f"Unsupported anchor color: {color}")


def connected_components(mask):
    import numpy as np

    try:
        from scipy import ndimage
    except ModuleNotFoundError:
        labels = np.zeros(mask.shape, dtype=np.int32)
        labels[mask] = 1
        return labels, 1 if mask.any() else 0
    labeled, count = ndimage.label(mask, structure=np.ones((3, 3), dtype=np.uint8))
    return labeled, int(count)


def fit_marker_component(component):
    import numpy as np

    ys, xs = np.nonzero(component)
    if xs.size < 3:
        return None
    points = np.column_stack([xs.astype(float), ys.astype(float)])
    center = points.mean(axis=0)
    centered = points - center
    covariance = (centered.T @ centered) / max(len(points) - 1, 1)
    eigenvalues = np.linalg.eigvalsh(covariance)
    aspect = math.sqrt(max(float(eigenvalues[-1]), 0.0) / max(float(eigenvalues[0]), 1e-12))
    return {
        "pixel_count": int(xs.size),
        "bbox_xyxy": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
        "centroid_xy": [float(center[0]), float(center[1])],
        "equivalent_radius_px": float(math.sqrt(xs.size / math.pi)),
        "pca_aspect_ratio": float(aspect),
    }


def detect_colored_anchor(image, color: str, min_area: int) -> dict[str, Any] | None:
    mask = colored_anchor_mask(image, color)
    labels, count = connected_components(mask)
    candidates = []
    for label_index in range(1, count + 1):
        component = labels == label_index
        if int(component.sum()) < min_area:
            continue
        fit = fit_marker_component(component)
        if fit is None or fit["pca_aspect_ratio"] > 2.5:
            continue
        candidates.append(fit)
    if not candidates:
        return None
    candidates.sort(key=lambda item: item["pixel_count"], reverse=True)
    return candidates[0]


def fit_line_component(component):
    import numpy as np

    ys, xs = np.nonzero(component)
    if xs.size < 3:
        return None
    points = np.column_stack([xs.astype(float), ys.astype(float)])
    center = points.mean(axis=0)
    centered = points - center
    covariance = (centered.T @ centered) / max(len(points) - 1, 1)
    eigenvalues, eigenvectors = np.linalg.eigh(covariance)
    order = np.argsort(eigenvalues)[::-1]
    major_value = max(float(eigenvalues[order[0]]), 0.0)
    minor_value = max(float(eigenvalues[order[1]]), 1e-12)
    major = eigenvectors[:, order[0]].astype(float)
    minor = eigenvectors[:, order[1]].astype(float)
    if major[0] < 0 or (abs(major[0]) < 1e-12 and major[1] < 0):
        major *= -1.0
    projections = centered @ major
    orthogonal = centered @ minor
    q_low, q_high = np.percentile(projections, [0.25, 99.75])
    endpoint_a = center + q_low * major
    endpoint_b = center + q_high * major
    midpoint = 0.5 * (endpoint_a + endpoint_b)
    thickness = float(np.percentile(orthogonal, 99.0) - np.percentile(orthogonal, 1.0))
    length = float(np.linalg.norm(endpoint_b - endpoint_a))
    elongation = math.sqrt(major_value / minor_value)
    linearity = major_value / max(major_value + minor_value, 1e-12)
    return {
        "pixel_count": int(xs.size),
        "bbox_xyxy": [
            int(xs.min()),
            int(ys.min()),
            int(xs.max()),
            int(ys.max()),
        ],
        "centroid_xy": [float(center[0]), float(center[1])],
        "endpoints_xy": [
            [float(endpoint_a[0]), float(endpoint_a[1])],
            [float(endpoint_b[0]), float(endpoint_b[1])],
        ],
        "midpoint_xy": [float(midpoint[0]), float(midpoint[1])],
        "direction_xy": [float(major[0]), float(major[1])],
        "normal_xy": [float(-major[1]), float(major[0])],
        "length_px": length,
        "thickness_px": thickness,
        "elongation": float(elongation),
        "linearity": float(linearity),
    }


def map_point_to_source(
    point_xy: list[float],
    annotated_shape_hw: tuple[int, int],
    source_shape_hw: tuple[int, int],
) -> list[float]:
    ann_h, ann_w = annotated_shape_hw
    source_h, source_w = source_shape_hw
    nx = (float(point_xy[0]) + 0.5) / ann_w
    ny = (float(point_xy[1]) + 0.5) / ann_h
    return [nx * source_w - 0.5, ny * source_h - 0.5]


def map_crop_box_to_source(
    bbox_xyxy: list[int],
    annotated_shape_hw: tuple[int, int],
    source_shape_hw: tuple[int, int],
) -> list[int]:
    x0, y0, x1, y1 = bbox_xyxy
    mapped_a = map_point_to_source([x0, y0], annotated_shape_hw, source_shape_hw)
    mapped_b = map_point_to_source([x1, y1], annotated_shape_hw, source_shape_hw)
    return [
        int(round(mapped_a[0])),
        int(round(mapped_a[1])),
        int(round(mapped_b[0])),
        int(round(mapped_b[1])),
    ]


def write_mask_and_overlay(
    image,
    selected_mask,
    fit: dict[str, Any],
    mask_output: Path | None,
    overlay_output: Path | None,
):
    import numpy as np
    from PIL import Image, ImageDraw

    x0, y0, x1, y1 = fit["bbox_xyxy"]
    pad = max(12, int(math.ceil(fit["thickness_px"] * 2.0)))
    height, width = selected_mask.shape
    crop = (
        max(0, x0 - pad),
        max(0, y0 - pad),
        min(width, x1 + pad + 1),
        min(height, y1 + pad + 1),
    )
    if mask_output is not None:
        mask_output.parent.mkdir(parents=True, exist_ok=True)
        cropped = (selected_mask[crop[1] : crop[3], crop[0] : crop[2]].astype(np.uint8) * 255)
        Image.fromarray(cropped, mode="L").save(mask_output)
    if overlay_output is not None:
        overlay_output.parent.mkdir(parents=True, exist_ok=True)
        overlay = Image.fromarray(image).crop(crop).convert("RGB")
        draw = ImageDraw.Draw(overlay)
        offset_x, offset_y = crop[0], crop[1]
        endpoints = []
        for point in fit["endpoints_xy"]:
            endpoints.append((point[0] - offset_x, point[1] - offset_y))
        draw.line(endpoints, fill=(0, 220, 255), width=3)
        radius = 8
        for x, y in endpoints:
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=(0, 255, 0), width=3)
        midpoint = fit["midpoint_xy"]
        mx, my = midpoint[0] - offset_x, midpoint[1] - offset_y
        draw.ellipse((mx - radius, my - radius, mx + radius, my + radius), outline=(255, 255, 0), width=3)
        overlay.save(overlay_output)
    return crop


def detect_command(args) -> int:
    import numpy as np

    input_path = Path(args.input).expanduser().resolve()
    image = load_rgb(input_path)
    mask = red_annotation_mask(image, args.red_min, args.red_delta)
    labels, count = connected_components(mask)
    candidates = []
    for label_index in range(1, count + 1):
        component = labels == label_index
        if int(component.sum()) < args.min_area:
            continue
        fit = fit_line_component(component)
        if fit is None or fit["elongation"] < args.min_elongation:
            continue
        fit["score"] = fit["pixel_count"] * fit["elongation"] * fit["linearity"]
        candidates.append((component, fit))
    if not candidates:
        raise RuntimeError(
            "No elongated red annotation was detected. Adjust --red-min/--red-delta "
            "or provide a higher-quality annotation export."
        )
    candidates.sort(key=lambda item: item[1]["score"], reverse=True)
    selected_mask, fit = candidates[0]
    ambiguous = len(candidates) > 1 and candidates[1][1]["score"] >= 0.75 * fit["score"]
    annotated_h, annotated_w = image.shape[:2]
    x0, y0, x1, y1 = fit["bbox_xyxy"]
    fit["touches_image_border"] = bool(
        x0 <= 0 or y0 <= 0 or x1 >= annotated_w - 1 or y1 >= annotated_h - 1
    )
    fit["linearity_warning"] = bool(fit["linearity"] < 0.98)
    crop_box = write_mask_and_overlay(
        image,
        selected_mask,
        fit,
        Path(args.mask_output).expanduser().resolve() if args.mask_output else None,
        Path(args.overlay_output).expanduser().resolve() if args.overlay_output else None,
    )
    annotation: dict[str, Any] = {
        "input": str(input_path),
        "annotated_shape_hw": [int(annotated_h), int(annotated_w)],
        "detection": {
            "method": "RGB red-dominance mask + connected component PCA",
            "red_min": int(args.red_min),
            "red_delta": int(args.red_delta),
            "candidate_count": len(candidates),
            "ambiguous": bool(ambiguous),
            "fit": fit,
            "mask_crop_xyxy": [int(value) for value in crop_box],
        },
    }
    proximal_marker = detect_colored_anchor(image, "yellow", max(20, args.min_area // 2))
    distal_marker = detect_colored_anchor(image, "blue", max(20, args.min_area // 2))
    annotation["human_direction_anchors"] = {
        "legend": {
            "yellow": "injury proximal side",
            "blue": "injury distal side",
        },
        "proximal_yellow": proximal_marker,
        "distal_blue": distal_marker,
    }
    if args.source_shape:
        if len(args.source_shape) != 2:
            raise ValueError("--source-shape expects HEIGHT WIDTH")
        source_h, source_w = int(args.source_shape[0]), int(args.source_shape[1])
        annotation_shape = (annotated_h, annotated_w)
        source_shape = (source_h, source_w)
        mapped_endpoints = [
            map_point_to_source(point, annotation_shape, source_shape)
            for point in fit["endpoints_xy"]
        ]
        mapped_midpoint = map_point_to_source(fit["midpoint_xy"], annotation_shape, source_shape)
        source_fit = {
            "shape_hw": [source_h, source_w],
            "mapping_basis": "full-canvas normalized mapping; orientation must be verified in QC overlay",
            "endpoints_xy": mapped_endpoints,
            "midpoint_xy": mapped_midpoint,
            "midpoint_normalized_xy": [
                (mapped_midpoint[0] + 0.5) / source_w,
                (mapped_midpoint[1] + 0.5) / source_h,
            ],
            "mask_crop_xyxy": map_crop_box_to_source(fit["bbox_xyxy"], annotation_shape, source_shape),
        }
        ratio_ann = annotated_w / annotated_h
        ratio_source = source_w / source_h
        aspect_delta = abs(math.log(ratio_ann / ratio_source))
        source_fit["aspect_ratio_log_delta"] = float(aspect_delta)
        if aspect_delta > 0.02:
            source_fit["warning"] = "Annotation and source canvas aspect ratios differ by more than about 2%."
        if args.voxel_x_um is not None and args.voxel_y_um is not None:
            vx, vy = float(args.voxel_x_um), float(args.voxel_y_um)
            if vx <= 0 or vy <= 0:
                raise ValueError("Voxel sizes must be positive")
            physical_endpoints = [[x * vx, y * vy] for x, y in mapped_endpoints]
            physical_midpoint = [mapped_midpoint[0] * vx, mapped_midpoint[1] * vy]
            dx = (mapped_endpoints[1][0] - mapped_endpoints[0][0]) * vx
            dy = (mapped_endpoints[1][1] - mapped_endpoints[0][1]) * vy
            norm = math.hypot(dx, dy)
            thickness_um = fit["thickness_px"] * math.sqrt(vx * vy)
            source_fit["line_um"] = {
                "endpoints_xy": physical_endpoints,
                "midpoint_xy": physical_midpoint,
                "direction": [dx / norm, dy / norm] if norm > 0 else [0.0, 0.0],
                "length_um": norm,
                "thickness_um": float(thickness_um),
                "voxel_xy_um": [vx, vy],
            }
        annotation["source_line"] = source_fit
        for key, marker in (
            ("proximal_yellow", proximal_marker),
            ("distal_blue", distal_marker),
        ):
            if marker is None:
                continue
            mapped_point = map_point_to_source(marker["centroid_xy"], annotation_shape, source_shape)
            marker["source_centroid_xy"] = mapped_point
            if args.voxel_x_um is not None and args.voxel_y_um is not None:
                marker["source_centroid_um"] = [
                    mapped_point[0] * float(args.voxel_x_um),
                    mapped_point[1] * float(args.voxel_y_um),
                ]
    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(annotation, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(annotation, indent=2, ensure_ascii=False))
    return 0


def load_centerline(path: Path) -> list[dict[str, float]]:
    if path.suffix.lower() == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        required = {"x_um", "y_um", "s_um"}
        if not rows or not required.issubset(rows[0]):
            raise ValueError("Centerline CSV must contain x_um, y_um, s_um columns")
        return [{key: float(row[key]) for key in required} for row in rows]
    data = json.loads(path.read_text(encoding="utf-8"))
    raw_points = data.get("points") if isinstance(data, dict) else data
    if not isinstance(raw_points, list) or len(raw_points) < 2:
        raise ValueError("Centerline JSON must contain at least two points")
    points = []
    for point in raw_points:
        if isinstance(point, dict):
            points.append(
                {
                    "x_um": float(point["x_um"]),
                    "y_um": float(point["y_um"]),
                    "s_um": float(point["s_um"]),
                }
            )
        elif isinstance(point, (list, tuple)) and len(point) >= 3:
            points.append({"x_um": float(point[0]), "y_um": float(point[1]), "s_um": float(point[2])})
        else:
            raise ValueError("Unsupported centerline point format")
    return points


def cross2(a, b) -> float:
    return a[0] * b[1] - a[1] * b[0]


def intersect_command(args) -> int:
    import numpy as np

    annotation = json.loads(Path(args.annotation).read_text(encoding="utf-8"))
    line = ((annotation.get("source_line") or {}).get("line_um"))
    if not line:
        raise ValueError("Annotation JSON lacks source_line.line_um; run detect with source shape and XY voxel sizes")
    a = np.asarray(line["endpoints_xy"][0], dtype=float)
    b = np.asarray(line["endpoints_xy"][1], dtype=float)
    r = b - a
    r_norm = float(np.linalg.norm(r))
    if r_norm <= 0:
        raise ValueError("Degenerate annotation line")
    centerline = load_centerline(Path(args.centerline).expanduser().resolve())
    intersections = []
    for index in range(len(centerline) - 1):
        p0 = centerline[index]
        p1 = centerline[index + 1]
        start = np.asarray([p0["x_um"], p0["y_um"]], dtype=float)
        end = np.asarray([p1["x_um"], p1["y_um"]], dtype=float)
        segment = end - start
        denominator = cross2(r, segment)
        if abs(denominator) < 1e-12:
            continue
        delta = start - a
        line_t = cross2(delta, segment) / denominator
        segment_t = cross2(delta, r) / denominator
        if -1e-9 <= line_t <= 1.0 + 1e-9 and -1e-9 <= segment_t <= 1.0 + 1e-9:
            segment_t = min(1.0, max(0.0, segment_t))
            intersections.append(
                {
                    "centerline_index": index,
                    "segment_t": segment_t,
                    "s_um": p0["s_um"] + segment_t * (p1["s_um"] - p0["s_um"]),
                    "x_um": float(start[0] + segment_t * segment[0]),
                    "y_um": float(start[1] + segment_t * segment[1]),
                    "line_t": float(line_t),
                }
            )
    status = "no_intersection"
    direction_status = "unoriented_pending_confirmed_proximal_side"
    selected = None
    if intersections:
        intersections.sort(key=lambda item: item["s_um"])
        clusters = [[intersections[0]]]
        cluster_radius = max(float(args.centerline_uncertainty_um), 1.0)
        for item in intersections[1:]:
            if abs(item["s_um"] - clusters[-1][-1]["s_um"]) <= cluster_radius:
                clusters[-1].append(item)
            else:
                clusters.append([item])
        valid_clusters = []
        for cluster in clusters:
            best = min(cluster, key=lambda item: abs(item["line_t"] - 0.5))
            valid_clusters.append(best)
        if len(valid_clusters) == 1:
            selected = valid_clusters[0]
            status = "intersection"
        else:
            status = "multiple_intersections_ambiguous"
    else:
        best_point = None
        best_distance = float("inf")
        u = r / r_norm
        for point in centerline:
            p = np.asarray([point["x_um"], point["y_um"]], dtype=float)
            t = float(np.clip(np.dot(p - a, u) / r_norm, 0.0, 1.0))
            q = a + t * r
            distance = float(np.linalg.norm(p - q))
            if distance < best_distance:
                best_distance = distance
                best_point = point
        if best_point is not None and best_distance <= float(args.max_distance_um):
            selected = {
                "s_um": best_point["s_um"],
                "x_um": best_point["x_um"],
                "y_um": best_point["y_um"],
                "distance_to_annotation_um": best_distance,
            }
            status = "nearest_within_tolerance"
    result = {
        "status": status,
        "direction_status": direction_status,
        "annotation_file": str(Path(args.annotation).expanduser().resolve()),
        "centerline_file": str(Path(args.centerline).expanduser().resolve()),
        "intersection_count": len(intersections),
        "intersections": intersections,
        "injury_origin": selected,
        "injury_origin_source": "manual_red_line_annotation",
        "uncertainty_um": float(
            max(line.get("thickness_um", 0.0) / 2.0, args.centerline_uncertainty_um)
        ),
        "next_refinement_rule": (
            "A negative intensity-gradient maximum may refine s_injury only inside the "
            "predeclared annotation tolerance and valid support; otherwise retain the annotation origin."
        ),
    }
    output = Path(args.output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Detect/map a red injury annotation and intersect it with a physical centerline."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    detect = subparsers.add_parser("detect", help="Detect and parameterize the red annotation line.")
    detect.add_argument("input", help="RGB annotated JPEG/PNG")
    detect.add_argument("--output", required=True, help="Annotation JSON output")
    detect.add_argument("--red-min", type=int, default=120)
    detect.add_argument("--red-delta", type=int, default=45)
    detect.add_argument("--min-area", type=int, default=50)
    detect.add_argument("--min-elongation", type=float, default=4.0)
    detect.add_argument("--source-shape", nargs=2, type=int, metavar=("HEIGHT", "WIDTH"))
    detect.add_argument("--voxel-x-um", type=float)
    detect.add_argument("--voxel-y-um", type=float)
    detect.add_argument("--mask-output", help="Optional cropped red-mask PNG")
    detect.add_argument("--overlay-output", help="Optional QC overlay PNG")
    detect.set_defaults(func=detect_command)

    intersect = subparsers.add_parser("intersect", help="Intersect an annotation line with a centerline.")
    intersect.add_argument("--annotation", required=True)
    intersect.add_argument("--centerline", required=True, help="CSV or JSON with x_um,y_um,s_um")
    intersect.add_argument("--output", required=True)
    intersect.add_argument("--max-distance-um", type=float, default=20.0)
    intersect.add_argument("--centerline-uncertainty-um", type=float, default=0.0)
    intersect.set_defaults(func=intersect_command)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
