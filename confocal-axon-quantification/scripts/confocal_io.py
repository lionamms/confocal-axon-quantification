#!/usr/bin/env python3
"""Inspect and extract calibrated 3D volumes from common confocal formats.

The script uses tifffile for LSM/TIFF/OME-TIFF and optional format-specific
readers for other containers. Missing optional readers are reported as
installation guidance rather than hard failures during inspection.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any


INSTALL_HINTS = {
    "tifffile": "pip install tifffile",
    "oiffile": "pip install oiffile",
    "readlif": "pip install readlif",
    "nd2": "pip install nd2",
    "aicspylibczi": "pip install aicspylibczi",
    "bioio": "pip install bioio bioio-ome-tiff",
    "aicsimageio": "pip install aicsimageio",
}


def package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def axes_shape_dict(axes: str, shape: list[int] | tuple[int, ...]) -> dict[str, int]:
    return {str(axis): int(size) for axis, size in zip(axes, shape)}


def spatial_shape(axes: str, shape: list[int] | tuple[int, ...]) -> list[int] | None:
    mapping = axes_shape_dict(axes, shape)
    if all(axis in mapping for axis in "ZYX"):
        return [mapping["Z"], mapping["Y"], mapping["X"]]
    if all(axis in mapping for axis in "YX"):
        return [1, mapping["Y"], mapping["X"]]
    return None


def make_series_record(
    index: int,
    name: str | None,
    axes: str | None,
    shape: list[int] | tuple[int, ...] | None,
    dtype: str | None,
    voxel_size_um: dict[str, float | None] | None = None,
    channels: int | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    axes = axes or ""
    shape_list = [int(x) for x in shape] if shape is not None else []
    mapping = axes_shape_dict(axes, shape_list)
    if channels is None:
        channels = mapping.get("C") or mapping.get("S") or 1
    record = {
        "index": index,
        "name": name,
        "axes": axes,
        "shape": shape_list,
        "dtype": str(dtype) if dtype is not None else None,
        "spatial_shape_zyx": spatial_shape(axes, shape_list),
        "is_3d": bool(mapping.get("Z", 1) > 1 and "Y" in mapping and "X" in mapping),
        "z_planes": mapping.get("Z"),
        "channels": int(channels),
        "timepoints": mapping.get("T"),
        "voxel_size_um": voxel_size_um or {"z": None, "y": None, "x": None},
    }
    if details:
        record["details"] = details
    return record


def recommend_series(series: list[dict[str, Any]]) -> int | None:
    candidates = [item for item in series if item.get("is_3d")]
    if not candidates:
        candidates = [item for item in series if item.get("spatial_shape_zyx")]
    if not candidates:
        return None

    def score(item: dict[str, Any]) -> tuple[int, int, int]:
        spatial = item.get("spatial_shape_zyx") or [1, 1, 1]
        volume = spatial[0] * spatial[1] * spatial[2]
        return (volume, int(spatial[0]), int(item.get("channels") or 1))

    return int(max(candidates, key=score)["index"])


def parse_ome_spacing(ome_xml: str | None) -> dict[str, float | None]:
    result: dict[str, float | None] = {"z": None, "y": None, "x": None}
    if not ome_xml:
        return result
    for axis, tag in (("z", "PhysicalSizeZ"), ("y", "PhysicalSizeY"), ("x", "PhysicalSizeX")):
        match = re.search(rf'{tag}="([^"]+)"', ome_xml)
        if match and clean_number(match.group(1)) is not None:
            value = float(match.group(1))
            unit_match = re.search(rf'{tag}Unit="([^"]+)"', ome_xml)
            unit = (unit_match.group(1) if unit_match else "µm").lower()
            if unit in {"nm", "nanometer", "nanometers"}:
                value /= 1000.0
            elif unit in {"m", "meter", "meters"}:
                value *= 1e6
            elif unit in {"mm", "millimeter", "millimeters"}:
                value *= 1000.0
            result[axis] = value
    return result


def inspect_tiff(path: Path, include_hash: bool) -> dict[str, Any]:
    tifffile = importlib.import_module("tifffile")
    series_records: list[dict[str, Any]] = []
    warnings: list[str] = []
    lsm_info = None
    with tifffile.TiffFile(path) as tif:
        lsm = tif.lsm_metadata
        ome_xml = tif.ome_metadata
        imagej = tif.imagej_metadata
        if lsm:
            vx = clean_number(lsm.get("VoxelSizeX"))
            vy = clean_number(lsm.get("VoxelSizeY"))
            vz = clean_number(lsm.get("VoxelSizeZ"))
            lsm_info = {
                "dimension_x": lsm.get("DimensionX"),
                "dimension_y": lsm.get("DimensionY"),
                "dimension_z": lsm.get("DimensionZ"),
                "dimension_channels": lsm.get("DimensionChannels"),
                "dimension_time": lsm.get("DimensionTime"),
                "channel_colors": lsm.get("ChannelColors"),
                "voxel_size_um": {
                    "x": vx * 1e6 if vx is not None else None,
                    "y": vy * 1e6 if vy is not None else None,
                    "z": vz * 1e6 if vz is not None else None,
                },
            }
        base_spacing = parse_ome_spacing(ome_xml)
        if lsm_info:
            for axis in ("z", "y", "x"):
                base_spacing[axis] = lsm_info["voxel_size_um"][axis]
        if imagej:
            spacing = clean_number(imagej.get("spacing"))
            if spacing is not None and base_spacing["z"] is None:
                unit = str(imagej.get("unit") or "um").lower()
                if unit in {"nm", "nanometer", "nanometers"}:
                    spacing /= 1000.0
                base_spacing["z"] = spacing
        for index, tif_series in enumerate(tif.series):
            axes = str(tif_series.axes or "")
            shape = list(tif_series.shape)
            record = make_series_record(
                index=index,
                name=tif_series.name,
                axes=axes,
                shape=shape,
                dtype=tif_series.dtype,
                voxel_size_um=dict(base_spacing),
            )
            if not record["is_3d"]:
                record["spatial_shape_zyx"] = spatial_shape(axes, shape)
            series_records.append(record)
        if len(series_records) > 1:
            warnings.append(
                "Multiple TIFF series/IFDs were found. Select by axes, shape, and metadata, "
                "not by page parity or file order."
            )
        if not ome_xml and not lsm and not imagej:
            warnings.append("No LSM, OME, or ImageJ calibration metadata was detected.")
    return {
        "detected_format": "LSM/TIFF family",
        "backend": "tifffile",
        "backend_version": getattr(tifffile, "__version__", package_version("tifffile")),
        "series": series_records,
        "recommended_series": recommend_series(series_records),
        "lsm_metadata_summary": lsm_info,
        "warnings": warnings,
    }


def inspect_oif(path: Path) -> dict[str, Any]:
    oiffile = importlib.import_module("oiffile")
    records: list[dict[str, Any]] = []
    with oiffile.OifFile(path) as oif:
        axes = getattr(oif, "axes", None)
        names = []
        try:
            names = list(oif)
        except TypeError:
            names = [None]
        for index, name in enumerate(names):
            item = oif[name] if name is not None else oif
            shape = list(getattr(item, "shape", []))
            item_axes = getattr(item, "axes", axes)
            records.append(
                make_series_record(
                    index=index,
                    name=name,
                    axes=item_axes,
                    shape=shape,
                    dtype=getattr(item, "dtype", None),
                    details={"comments_available": bool(getattr(oif, "comments", None))},
                )
            )
        if records:
            records[0]["details"]["metadata_keys"] = sorted(
                list((getattr(oif, "comments", {}) or {}).keys())[:30]
            )
    return {
        "detected_format": "Olympus OIF/OIB",
        "backend": "oiffile",
        "backend_version": package_version("oiffile"),
        "series": records,
        "recommended_series": recommend_series(records),
        "warnings": [
            "OIF/OIB calibration is often stored in comments; verify axes order and voxel sizes manually."
        ],
    }


def inspect_lif(path: Path) -> dict[str, Any]:
    reader_module = importlib.import_module("readlif.reader")
    lif_file = reader_module.LifFile(str(path))
    records = []
    for index, image in enumerate(lif_file.get_iter_image()):
        nz = getattr(image, "nz", None)
        ny = getattr(image, "ny", None)
        nx = getattr(image, "nx", None)
        nt = getattr(image, "nt", None)
        nc = getattr(image, "nc", None)
        shape = [nz or 1, ny or 1, nx or 1]
        scale = getattr(image, "scale", None)
        voxel = {"z": None, "y": None, "x": None}
        if isinstance(scale, (tuple, list)) and len(scale) >= 3:
            voxel = {"x": clean_number(scale[0]), "y": clean_number(scale[1]), "z": clean_number(scale[2])}
        records.append(
            make_series_record(
                index=index,
                name=getattr(image, "name", None),
                axes="ZYX",
                shape=shape,
                dtype=None,
                voxel_size_um=voxel,
                channels=nc or 1,
                details={"timepoints": nt, "scale_raw": scale},
            )
        )
    return {
        "detected_format": "Leica LIF",
        "backend": "readlif",
        "backend_version": package_version("readlif"),
        "series": records,
        "recommended_series": recommend_series(records),
        "warnings": ["Verify LIF scale units with readlif for the installed version."],
    }


def inspect_nd2(path: Path) -> dict[str, Any]:
    nd2 = importlib.import_module("nd2")
    with nd2.ND2File(path) as nd2_file:
        sizes = dict(getattr(nd2_file, "sizes", {}) or {})
        shape = list(getattr(nd2_file, "shape", []))
        axes = "".join(str(name)[0] for name in sizes.keys())
        voxel = {"z": None, "y": None, "x": None}
        try:
            voxel_raw = nd2_file.voxel_size()
            if isinstance(voxel_raw, (tuple, list)) and len(voxel_raw) >= 3:
                voxel = {
                    "z": clean_number(voxel_raw[0]),
                    "y": clean_number(voxel_raw[1]),
                    "x": clean_number(voxel_raw[2]),
                }
        except Exception:
            pass
        record = make_series_record(
            index=0,
            name=path.name,
            axes=axes or "ZYX",
            shape=shape,
            dtype=getattr(nd2_file, "dtype", None),
            voxel_size_um=voxel,
            details={"sizes": {str(k): int(v) for k, v in sizes.items()}},
        )
    return {
        "detected_format": "Nikon ND2",
        "backend": "nd2",
        "backend_version": package_version("nd2"),
        "series": [record],
        "recommended_series": 0 if record["is_3d"] else None,
        "warnings": ["Confirm ND2 voxel_size ordering and units for the installed nd2 version."],
    }


def inspect_czi(path: Path) -> dict[str, Any]:
    czi_module = importlib.import_module("aicspylibczi")
    czi = czi_module.CziFile(str(path))
    dims = []
    for dim in czi.get_dims():
        dims.append(
            {
                "name": getattr(dim, "name", None),
                "size": getattr(dim, "size", None),
                "dim_index": getattr(dim, "dim_index", None),
            }
        )
    axis_letters = []
    shape = []
    for dim in dims:
        name = str(dim["name"] or "")
        letter = "C" if name.upper().startswith("C") else name[:1].upper()
        axis_letters.append(letter)
        shape.append(int(dim["size"] or 1))
    scenes = []
    try:
        scenes = [list(bounds) for bounds in czi.get_all_scene_bounds()[:20]]
    except Exception:
        pass
    record = make_series_record(
        index=0,
        name=path.name,
        axes="".join(axis_letters),
        shape=shape,
        dtype=None,
        details={"dimensions": dims, "scene_bounds": scenes},
    )
    return {
        "detected_format": "Zeiss CZI",
        "backend": "aicspylibczi",
        "backend_version": package_version("aicspylibczi"),
        "series": [record],
        "recommended_series": 0 if record["is_3d"] else None,
        "warnings": [
            "CZI scaling may be stored in metadata XML; verify physical voxel sizes before quantification."
        ],
    }


def inspect_bioio(path: Path, module_name: str) -> dict[str, Any]:
    if module_name == "bioio":
        module = importlib.import_module("bioio")
        image = module.BioImage(path)
        scene_count = len(getattr(image, "scenes", []) or [0])
        records = []
        for scene in range(scene_count):
            try:
                image.set_scene(scene)
                dims = image.dims
                axes = str(getattr(dims, "order", ""))
                shape = [int(x) for x in getattr(dims, "shape", [])]
                pixel = getattr(image, "physical_pixel_sizes", None)
                voxel = {
                    "z": clean_number(getattr(pixel, "Z", None)),
                    "y": clean_number(getattr(pixel, "Y", None)),
                    "x": clean_number(getattr(pixel, "X", None)),
                }
                records.append(
                    make_series_record(
                        index=scene,
                        name=getattr(image, "scene_names", [None])[scene]
                        if getattr(image, "scene_names", None)
                        else f"scene_{scene}",
                        axes=axes,
                        shape=shape,
                        dtype=str(getattr(image, "dtype", "")),
                        voxel_size_um=voxel,
                    )
                )
            except Exception as exc:
                records.append(
                    make_series_record(
                        index=scene,
                        name=f"scene_{scene}",
                        axes=None,
                        shape=None,
                        dtype=None,
                        details={"error": str(exc)},
                    )
                )
    else:
        module = importlib.import_module("aicsimageio")
        image = module.AICSImage(path)
        axes = str(image.dims.order)
        shape = [int(x) for x in image.shape]
        pixel = getattr(image, "physical_pixel_sizes", None)
        voxel = {
            "z": clean_number(getattr(pixel, "Z", None)),
            "y": clean_number(getattr(pixel, "Y", None)),
            "x": clean_number(getattr(pixel, "X", None)),
        }
        records = [
            make_series_record(
                index=0,
                name=path.name,
                axes=axes,
                shape=shape,
                dtype=str(getattr(image, "dtype", "")),
                voxel_size_um=voxel,
            )
        ]
    return {
        "detected_format": "generic microscopy container",
        "backend": module_name,
        "backend_version": package_version(module_name),
        "series": records,
        "recommended_series": recommend_series(records),
        "warnings": ["Generic reader fallback used; verify axis order and spacing units."],
    }


def inspect_file(path: Path, include_hash: bool = True) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(path)
    suffix = path.name.lower()
    manifest: dict[str, Any] = {
        "file": {
            "path": str(path),
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path) if include_hash else None,
        },
    }
    attempts: list[dict[str, str]] = []

    def attempt(backend: str, inspector) -> dict[str, Any] | None:
        try:
            return inspector()
        except ModuleNotFoundError as exc:
            module = exc.name or backend
            attempts.append(
                {
                    "backend": backend,
                    "status": "missing_dependency",
                    "module": module,
                    "install_hint": INSTALL_HINTS.get(module, f"pip install {module}"),
                }
            )
        except Exception as exc:
            attempts.append({"backend": backend, "status": "error", "error": f"{type(exc).__name__}: {exc}"})
        return None

    result = None
    if suffix.endswith((".lsm", ".tif", ".tiff", ".tif.short", ".ome.tif", ".ome.tiff")):
        result = attempt("tifffile", lambda: inspect_tiff(path, include_hash))
    elif suffix.endswith((".oif", ".oib")):
        result = attempt("oiffile", lambda: inspect_oif(path))
    elif suffix.endswith(".lif"):
        result = attempt("readlif", lambda: inspect_lif(path))
    elif suffix.endswith(".nd2"):
        result = attempt("nd2", lambda: inspect_nd2(path))
    elif suffix.endswith(".czi"):
        result = attempt("aicspylibczi", lambda: inspect_czi(path))
    if result is None:
        result = attempt("bioio", lambda: inspect_bioio(path, "bioio"))
    if result is None:
        result = attempt("aicsimageio", lambda: inspect_bioio(path, "aicsimageio"))
    if result is None:
        manifest.update(
            {
                "detected_format": "unknown_or_reader_unavailable",
                "backend": None,
                "series": [],
                "recommended_series": None,
                "warnings": [
                    "No available reader could inspect this file.",
                    "Install the matching reader or convert the file to calibrated OME-TIFF with Bio-Formats.",
                ],
                "attempts": attempts,
            }
        )
        return manifest
    manifest.update(result)
    manifest["attempts"] = attempts
    return manifest


def parse_range(text: str | None) -> slice | None:
    if not text:
        return None
    parts = text.split(":")
    if len(parts) != 2:
        raise ValueError(f"Range must be start:stop, got {text}")
    return slice(int(parts[0]) if parts[0] else None, int(parts[1]) if parts[1] else None)


def squeeze_selected_axes(array, axes: str, channel: int, time: int):
    import numpy as np

    axes_list = list(axes)
    selections = {"C": channel, "S": channel, "T": time, "Q": 0, "I": 0, "B": 0}
    for axis in list(axes_list):
        if axis in selections:
            index = selections[axis]
            size = array.shape[axes_list.index(axis)]
            if index < 0 or index >= size:
                raise IndexError(f"Axis {axis} index {index} outside size {size}")
            array = np.take(array, index, axis=axes_list.index(axis))
            axes_list.pop(axes_list.index(axis))
    axes = "".join(axes_list)
    for axis in list(axes):
        size = array.shape[axes.index(axis)]
        if axis not in "ZYX" and size == 1:
            array = np.take(array, 0, axis=axes.index(axis))
            axes = axes.replace(axis, "", 1)
    if not all(axis in axes for axis in "YX"):
        raise ValueError(f"Selected data axes are not spatial YX/ZYX: {axes}")
    if "Z" in axes:
        array = np.moveaxis(array, [axes.index("Z"), axes.index("Y"), axes.index("X")], [0, 1, 2])
        return np.asarray(array), "ZYX"
    array = np.moveaxis(array, [axes.index("Y"), axes.index("X")], [0, 1])
    return np.asarray(array)[None, ...], "ZYX"


def extract_tiff(path: Path, series_index: int, channel: int, time: int):
    tifffile = importlib.import_module("tifffile")
    with tifffile.TiffFile(path) as tif:
        series = tif.series[series_index]
        array = series.asarray()
        squeezed, normalized_axes = squeeze_selected_axes(array, str(series.axes), channel, time)
        return squeezed, normalized_axes


def extract_oif(path: Path, series_index: int, channel: int, time: int):
    import numpy as np

    oiffile = importlib.import_module("oiffile")
    with oiffile.OifFile(path) as oif:
        names = []
        try:
            names = list(oif)
        except TypeError:
            names = [None]
        name = names[series_index] if series_index < len(names) else None
        item = oif[name] if name is not None else oif
        array = np.asarray(item)
        axes = str(getattr(item, "axes", getattr(oif, "axes", "ZYX")))
        return squeeze_selected_axes(array, axes, channel, time)


def extract_lif(path: Path, series_index: int, channel: int, time: int):
    import numpy as np

    reader_module = importlib.import_module("readlif.reader")
    lif_file = reader_module.LifFile(str(path))
    images = list(lif_file.get_iter_image())
    image = images[series_index]
    nz = int(getattr(image, "nz", 1) or 1)
    frames = [np.asarray(image.get_frame(z=z, t=time, c=channel)) for z in range(nz)]
    return np.stack(frames, axis=0), "ZYX"


def extract_nd2(path: Path, series_index: int, channel: int, time: int):
    import numpy as np

    nd2 = importlib.import_module("nd2")
    with nd2.ND2File(path) as nd2_file:
        sizes = dict(getattr(nd2_file, "sizes", {}) or {})
        axes = "".join(str(name)[:1].upper() for name in sizes.keys())
        array = np.asarray(nd2_file.to_dask_array())
        return squeeze_selected_axes(array, axes, channel, time)


def extract_czi(path: Path, series_index: int, channel: int, time: int):
    import numpy as np

    czi_module = importlib.import_module("aicspylibczi")
    czi = czi_module.CziFile(str(path))
    result = czi.read_image(scene=series_index)
    if isinstance(result, tuple) and len(result) == 2:
        array, dim_spec = result
    else:
        array, dim_spec = result, None
    axes = ""
    if dim_spec is not None:
        if isinstance(dim_spec, str):
            axes = dim_spec
        elif isinstance(dim_spec, dict):
            axes = "".join(str(key) for key in dim_spec.keys())
        elif isinstance(dim_spec, (list, tuple)):
            axes = "".join(str(item)[:1].upper() for item in dim_spec)
    if len(axes) != np.asarray(array).ndim:
        raise RuntimeError(
            "CZI reader did not expose enough axis information for safe extraction; "
            "use inspect output and convert to calibrated OME-TIFF if necessary."
        )
    return squeeze_selected_axes(np.asarray(array), axes, channel, time)


def extract_generic(path: Path, series_index: int, channel: int, time: int):
    try:
        module = importlib.import_module("bioio")
        image = module.BioImage(path)
        image.set_scene(series_index)
        data = image.get_image_data("ZYX", C=channel, T=time)
        return data, "ZYX"
    except ModuleNotFoundError:
        module = importlib.import_module("aicsimageio")
        image = module.AICSImage(path)
        data = image.get_image_data("ZYX", C=channel, T=time)
        return data, "ZYX"


def extract_command(args) -> int:
    import numpy as np

    path = Path(args.input).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()
    manifest = inspect_file(path, include_hash=False)
    backend = manifest.get("backend")
    if not backend:
        raise RuntimeError("No reader backend is available. Run 'inspect' for installation hints.")

    extractors = {
        "tifffile": extract_tiff,
        "oiffile": extract_oif,
        "readlif": extract_lif,
        "nd2": extract_nd2,
        "aicspylibczi": extract_czi,
    }
    extractor = extractors.get(backend)
    if extractor is not None:
        array, axes = extractor(path, args.series, args.channel, args.time)
    else:
        array, axes = extract_generic(path, args.series, args.channel, args.time)

    z_range = parse_range(args.z_range)
    y_range = parse_range(args.y_range)
    x_range = parse_range(args.x_range)
    if z_range:
        array = array[z_range, :, :]
    if y_range:
        array = array[:, y_range, :]
    if x_range:
        array = array[:, :, x_range]
    array = np.asarray(array)
    bytes_required = array.nbytes
    if bytes_required > args.max_memory_gb * (1024**3) and not args.force:
        raise RuntimeError(
            f"Selected volume needs {bytes_required / 1024**3:.2f} GiB, above "
            f"--max-memory-gb={args.max_memory_gb}. Use cropping or --force."
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as handle:
        np.save(handle, array, allow_pickle=False)
    selected_series = next(
        (item for item in manifest.get("series", []) if item.get("index") == args.series),
        {},
    )
    sidecar = {
        "source": str(path),
        "reader_backend": backend,
        "series_index": args.series,
        "selected_axes": axes,
        "array_shape_zyx": list(array.shape),
        "dtype": str(array.dtype),
        "selected_channel": args.channel,
        "selected_timepoint": args.time,
        "voxel_size_um": selected_series.get("voxel_size_um"),
        "crop": {
            "z": args.z_range,
            "y": args.y_range,
            "x": args.x_range,
        },
        "output_npy": str(output),
    }
    sidecar_path = output.with_suffix(output.suffix + ".metadata.json")
    sidecar_path.write_text(json.dumps(sidecar, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(sidecar, indent=2, ensure_ascii=False))
    return 0


def inspect_command(args) -> int:
    path = Path(args.input).expanduser().resolve()
    manifest = inspect_file(path, include_hash=not args.no_hash)
    text = json.dumps(manifest, indent=2, ensure_ascii=False)
    if args.output:
        output = Path(args.output).expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
        print(f"Wrote {output}")
    print(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect or extract calibrated confocal volumes across microscopy formats."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect", help="Inspect metadata and list standardized series.")
    inspect_parser.add_argument("input", help="Input microscopy file")
    inspect_parser.add_argument("--output", help="Write metadata manifest JSON")
    inspect_parser.add_argument("--no-hash", action="store_true", help="Skip SHA-256 hashing")
    inspect_parser.set_defaults(func=inspect_command)

    extract_parser = subparsers.add_parser(
        "extract", help="Extract a selected channel/time/series to calibrated ZYX .npy"
    )
    extract_parser.add_argument("input", help="Input microscopy file")
    extract_parser.add_argument("--output", required=True, help="Output .npy path")
    extract_parser.add_argument("--series", type=int, default=0)
    extract_parser.add_argument("--channel", type=int, default=0)
    extract_parser.add_argument("--time", type=int, default=0)
    extract_parser.add_argument("--z-range", help="Optional z start:stop slice")
    extract_parser.add_argument("--y-range", help="Optional y start:stop slice")
    extract_parser.add_argument("--x-range", help="Optional x start:stop slice")
    extract_parser.add_argument("--max-memory-gb", type=float, default=8.0)
    extract_parser.add_argument("--force", action="store_true", help="Override memory safety limit")
    extract_parser.set_defaults(func=extract_command)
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
