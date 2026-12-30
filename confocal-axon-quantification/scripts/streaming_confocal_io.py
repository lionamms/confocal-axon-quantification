from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from aicspylibczi import CziFile


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output-json", required=True)
    parser.add_argument(
        "--save-mip-max",
        action="store_true",
        help="Save a dtype-preserving Z maximum projection beside the JSON manifest.",
    )
    args = parser.parse_args()
    source = Path(args.source)
    output = Path(args.output_json)
    output.parent.mkdir(parents=True, exist_ok=True)

    czi = CziFile(str(source))
    dims = czi.get_dims_shape()[0]
    z_count = int(dims["Z"][1] - dims["Z"][0])
    y_count = int(dims["Y"][1] - dims["Y"][0])
    x_count = int(dims["X"][1] - dims["X"][0])
    m_count = int(dims.get("M", [0, 1])[1] - dims.get("M", [0, 1])[0])

    tiles = {}
    if m_count > 1 and hasattr(czi, "get_all_mosaic_tile_bounding_boxes"):
        tiles = czi.get_all_mosaic_tile_bounding_boxes()
    by_m: dict[int, list[tuple[int, int, int, int]]] = defaultdict(list)
    if tiles:
        for info, bbox in tiles.items():
            by_m[int(info.m_index)].append(
                (int(bbox.x), int(bbox.y), int(bbox.w), int(bbox.h))
            )

    def read_plane(z: int) -> np.ndarray:
        if m_count > 1:
            return np.asarray(czi.read_mosaic(Z=z, C=0, T=0))
        result = czi.read_image(Z=z, C=0, T=0)
        if isinstance(result, tuple) and len(result) == 2:
            result = result[0]
        return np.asarray(result)

    first = read_plane(0)
    first2d = np.squeeze(first)
    dtype = first.dtype
    mosaic_h, mosaic_w = first2d.shape
    max_value = int(np.iinfo(dtype).max) if np.issubdtype(dtype, np.integer) else None
    histogram_size = max_value + 1 if max_value is not None else 0
    histogram = np.zeros(histogram_size, dtype=np.uint64) if histogram_size else None
    mip_max = np.zeros((mosaic_h, mosaic_w), dtype=dtype) if args.save_mip_max else None
    stream_hash = hashlib.sha256()
    layer_records = []
    min_observed = None
    max_observed = None
    for z in range(z_count):
        plane = read_plane(z)
        squeezed = np.squeeze(plane)
        if squeezed.dtype != dtype:
            raise RuntimeError(f"dtype changed at Z={z}: {squeezed.dtype} != {dtype}")
        if squeezed.shape != (mosaic_h, mosaic_w):
            raise RuntimeError(f"shape changed at Z={z}: {squeezed.shape}")
        if mip_max is not None:
            np.maximum(mip_max, squeezed, out=mip_max)
        stream_hash.update(np.ascontiguousarray(squeezed).tobytes())
        current_min = int(squeezed.min())
        current_max = int(squeezed.max())
        min_observed = current_min if min_observed is None else min(min_observed, current_min)
        max_observed = current_max if max_observed is None else max(max_observed, current_max)
        if histogram is not None:
            histogram += np.bincount(squeezed.ravel(), minlength=histogram_size).astype(np.uint64)
        layer_records.append(
            {
                "z": z,
                "min": current_min,
                "max": current_max,
                "dtype": str(squeezed.dtype),
            }
        )

    position_records = []
    for m in sorted(by_m):
        boxes = by_m[m]
        unique = sorted(set(boxes))
        position_records.append(
            {
                "m_index": m,
                "box_count_across_z": len(boxes),
                "unique_boxes": [
                    {"x": x, "y": y, "width": w, "height": h}
                    for x, y, w, h in unique
                ],
            }
        )

    summary = {
        "reader": "aicspylibczi",
        "reader_version": "4.0.1",
        "source": str(source),
        "source_zxy_m_shape": [z_count, y_count, x_count, m_count],
        "mosaic_positions": m_count,
        "all_z_planes_read": z_count,
        "mosaic_output_shape_yx": [mosaic_h, mosaic_w],
        "dtype": str(dtype),
        "dtype_preserved_all_z": True,
        "no_uint8_downcast": dtype != np.uint8,
        "observed_min": min_observed,
        "observed_max": max_observed,
        "dtype_maximum": max_value,
        "dtype_maximum_fraction": (
            float(histogram[-1] / histogram.sum()) if histogram is not None else None
        ),
        "stream_sha256_over_reader_output": stream_hash.hexdigest(),
        "tile_positions": position_records,
        "layer_records": layer_records,
        "notes": "All Z planes were decoded plane-by-plane and hashed without casting or downscaling. Mosaic files use read_mosaic; single-canvas files use read_image with explicit Z. The full volume was streamed in memory and not written to disk.",
    }
    if mip_max is not None:
        mip_path = output.parent / (output.stem + ".mip_max.npy")
        np.save(mip_path, mip_max, allow_pickle=False)
        summary["mip_max_path"] = str(mip_path)
        summary["mip_max_sha256"] = hashlib.sha256(
            np.ascontiguousarray(mip_max).tobytes()
        ).hexdigest()
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                k: summary[k]
                for k in [
                    "source",
                    "source_zxy_m_shape",
                    "mosaic_output_shape_yx",
                    "dtype",
                    "dtype_preserved_all_z",
                    "observed_min",
                    "observed_max",
                    "dtype_maximum_fraction",
                    "stream_sha256_over_reader_output",
                ]
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
