#!/usr/bin/env python3
"""Inspect and extract normalized 3D volumes with calibration status.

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

OME_UNIT_TO_UM = {
    "nm": 1e-3,
    "nanometer": 1e-3,
    "nanometers": 1e-3,
    "µm": 1.0,
    "μm": 1.0,
    "um": 1.0,
    "micron": 1.0,
    "microns": 1.0,
    "micrometer": 1.0,
    "micrometers": 1.0,
    "mm": 1e3,
    "millimeter": 1e3,
    "millimeters": 1e3,
    "cm": 1e4,
    "m": 1e6,
    "meter": 1e6,
    "meters": 1e6,
    "inch": 25400.0,
    "inches": 25400.0,
}

SAMPLE_AXIS_BACKENDS = {"tifffile", "oiffile", "nd2"}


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
    backend: str = "generic",
    scenes: int | None = None,
    calibration_basis: str | None = None,
    calibration_verified: bool = False,
) -> dict[str, Any]:
    axes = axes or ""
    shape_list = [int(x) for x in shape] if shape is not None else []
    mapping = axes_shape_dict(axes, shape_list)
    sample_axis_s = "S" in mapping and backend in SAMPLE_AXIS_BACKENDS
    if channels is None:
        channels = mapping.get("C") or (mapping.get("S") if sample_axis_s else None) or 1
    if scenes is None and "S" in mapping and not sample_axis_s:
        scenes = mapping["S"]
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
        "scenes": scenes,
        "voxel_size_um": voxel_size_um or {"z": None, "y": None, "x": None},
    }
    if details:
        record["details"] = details
    if calibration_basis:
        record["calibration_basis"] = calibration_basis
    if calibration_verified:
        record["_calibration_verified"] = True
    return record


def recommend_series(series: list[dict[str, Any]]) -> int | None:
    candidates = [item for item in series if item.get("is_3d")]
    if not candidates:
        candidates = [item for item in series if item.get("spatial_shape_zyx")]
    if not candidates:
        return None

    def score(item: dict[str, Any]) -> tuple[int, int, int, int, int, int]:
        spatial = item.get("spatial_shape_zyx") or [1, 1, 1]
        volume = spatial[0] * spatial[1] * spatial[2]
        name = str(item.get("name") or "").lower()
        penalty_tokens = ("phase", "macro", "thumbnail", "preview")
        name_penalty = sum(1 for token in penalty_tokens if token in name)
        details = item.get("details") or {}
        acquisition = details.get("acquisition") or {}
        acquisition_count = len(acquisition) if isinstance(acquisition, dict) else 0
        return (
            volume,
            int(spatial[0]),
            int(item.get("channels") or 1),
            -name_penalty,
            acquisition_count,
            -int(item.get("index") or 0),
        )

    return int(max(candidates, key=score)["index"])


def nd2_axis_letters(sizes: dict[Any, Any]) -> tuple[str, dict[str, int]]:
    letters: list[str] = []
    raw: dict[str, int] = {}
    for name, size in sizes.items():
        token = getattr(name, "name", None)
        if token is None:
            token = str(name)
        token = str(token).strip()
        if "." in token:
            token = token.rsplit(".", 1)[-1]
        token = token.strip("_ ")
        if not token:
            raise ValueError(f"Unable to determine ND2 axis label for {name!r}")
        letter = token[0].upper()
        if letter not in "ZYXCTSQIPMB":
            raise ValueError(f"Unsupported or ambiguous ND2 axis label {name!r}")
        letters.append(letter)
        raw[str(name)] = int(size)
    return "".join(letters), raw


def calibration_assessment(
    backend: str | None,
    voxel_size_um: dict[str, Any] | None,
    verified: bool = False,
) -> dict[str, Any]:
    voxel = voxel_size_um or {}
    issues: list[str] = []
    valid_axes = 0
    for axis in ("z", "y", "x"):
        value = clean_number(voxel.get(axis))
        if value is None:
            issues.append(f"missing_spacing:{axis}")
        elif value <= 0:
            issues.append(f"nonpositive_spacing:{axis}")
        else:
            valid_axes += 1
    if valid_axes == 3 and (backend == "tifffile" or verified):
        status = "calibrated"
    elif valid_axes and (backend == "tifffile" or verified):
        status = "partially_calibrated"
    elif valid_axes:
        status = "calibration_unverified"
        issues.append("vendor_or_generic_spacing_requires_versioned_validation")
    else:
        status = "calibration_missing"
    return {"calibration_status": status, "calibration_issues": issues}


def xml_local_name(element: Any) -> str:
    tag = getattr(element, "tag", "")
    return str(tag).rsplit("}", 1)[-1]


def parse_czi_metadata_summary(czi: Any) -> dict[str, Any]:
    root = getattr(czi, "meta", None)
    if root is None:
        meta_root = getattr(czi, "meta_root", None)
        try:
            root = meta_root.getroot()
        except AttributeError:
            root = None
    result: dict[str, Any] = {
        "voxel_size_um": {"z": None, "y": None, "x": None},
        "scaling_raw_m": {},
        "channel_names": [],
    }
    if root is None or not hasattr(root, "iter"):
        return result
    element_list = list(root.iter())
    for element in element_list:
        if xml_local_name(element) != "Channels":
            continue
        for child in list(element):
            if xml_local_name(child) != "Channel":
                continue
            name = child.attrib.get("Name")
            if name and name not in result["channel_names"]:
                result["channel_names"].append(name)
    scaling_elements = [element for element in element_list if xml_local_name(element) == "Scaling"]
    if scaling_elements:
        scaling = scaling_elements[0]
        for element in scaling.iter():
            if xml_local_name(element) != "Distance":
                continue
            axis = str(element.attrib.get("Id", "")).strip().lower()
            if axis not in {"x", "y", "z"}:
                continue
            value = None
            for child in element.iter():
                if xml_local_name(child) == "Value":
                    value = clean_number(child.text)
                    break
            if value is not None and value > 0:
                result["scaling_raw_m"][axis] = value
                result["voxel_size_um"][axis] = value * 1e6
    return result


def czi_dimension_specs(czi: Any) -> tuple[str, list[dict[str, list[int]]]]:
    if hasattr(czi, "get_dims_shape"):
        order = str(getattr(czi, "dims", "") or "").upper()
        raw_entries = czi.get_dims_shape()
        entries: list[dict[str, list[int]]] = []
        for entry in raw_entries:
            normalized = {}
            for axis, span in entry.items():
                if isinstance(span, (list, tuple)) and len(span) == 2:
                    normalized[str(axis).upper()] = [int(span[0]), int(span[1])]
            entries.append(normalized)
        if not order and entries:
            order = "".join(entries[0].keys())
        return order, entries
    dims = []
    for dim in czi.get_dims():
        name = str(getattr(dim, "name", "") or "")
        letter = "C" if name.upper().startswith("C") else name[:1].upper()
        dims.append((letter, int(getattr(dim, "size", 0) or 0)))
    order = "".join(letter for letter, _ in dims)
    return order, [{letter: [0, size] for letter, size in dims}]


def parse_ome_spacing(
    ome_xml: str | None, warnings: list[str] | None = None
) -> dict[str, float | None]:
    result: dict[str, float | None] = {"z": None, "y": None, "x": None}
    if not ome_xml:
        return result
    for axis, tag in (("z", "PhysicalSizeZ"), ("y", "PhysicalSizeY"), ("x", "PhysicalSizeX")):
        match = re.search(rf'{tag}="([^"]+)"', ome_xml)
        if match and clean_number(match.group(1)) is not None:
            value = float(match.group(1))
            unit_match = re.search(rf'{tag}Unit="([^"]+)"', ome_xml)
            unit = (
                (unit_match.group(1) if unit_match else "µm")
                .strip()
                .lower()
                .replace("μ", "µ")
            )
            # Leave unsupported units unset instead of silently treating them as micrometres.
            scale = OME_UNIT_TO_UM.get(unit)
            if scale is not None:
                result[axis] = value * scale
            elif warnings is not None:
                message = (
                    f"Unsupported OME physical unit '{unit}' for {tag}; "
                    "the corresponding spacing was left unset."
                )
                if message not in warnings:
                    warnings.append(message)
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
        base_spacing = parse_ome_spacing(ome_xml, warnings)
        if lsm_info:
            for axis in ("z", "y", "x"):
                lsm_value = lsm_info["voxel_size_um"][axis]
                if lsm_value is not None:
                    base_spacing[axis] = lsm_value
        if imagej:
            spacing = clean_number(imagej.get("spacing"))
            if spacing is not None and base_spacing["z"] is None:
                unit = str(imagej.get("unit") or "").strip().lower().replace("μ", "µ")
                scale = OME_UNIT_TO_UM.get(unit)
                if scale is not None:
                    base_spacing["z"] = spacing * scale
                else:
                    warnings.append(
                        "ImageJ Z spacing was found but its physical unit is missing or unsupported; "
                        "Z spacing was left unset."
                    )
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
                backend="tifffile",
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
                    backend="oiffile",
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
        dims = getattr(image, "dims", None)
        if dims is not None:
            nx = int(getattr(dims, "x", 1) or 1)
            ny = int(getattr(dims, "y", 1) or 1)
            nz = int(getattr(dims, "z", 1) or 1)
            nt = int(getattr(dims, "t", 1) or 1)
            nm = int(getattr(dims, "m", 1) or 1)
        else:
            nx = int(getattr(image, "nx", 1) or 1)
            ny = int(getattr(image, "ny", 1) or 1)
            nz = int(getattr(image, "nz", 1) or 1)
            nt = int(getattr(image, "nt", 1) or 1)
            nm = int(getattr(image, "n_mosaic", 1) or 1)
        axes_parts: list[str] = []
        shape: list[int] = []
        if nt > 1:
            axes_parts.append("T")
            shape.append(nt)
        if nm > 1:
            axes_parts.append("M")
            shape.append(nm)
        axes_parts.extend(["Z", "Y", "X"])
        shape.extend([nz, ny, nx])
        scale = getattr(image, "scale", None)
        voxel = {"z": None, "y": None, "x": None}
        verified = False
        if isinstance(scale, (tuple, list)) and len(scale) >= 3:
            vx = clean_number(scale[0])
            vy = clean_number(scale[1])
            vz = clean_number(scale[2])
            if vx is not None and vy is not None and vz is not None:
                voxel = {"z": abs(vz), "y": vy, "x": vx}
                verified = all(voxel[axis] is not None and voxel[axis] > 0 for axis in ("z", "y", "x"))
        bit_depth = getattr(image, "bit_depth", None)
        dtype = None
        if isinstance(bit_depth, (tuple, list)) and len(bit_depth) == 1:
            dtype = f"uint{int(bit_depth[0])}"
        settings = getattr(image, "settings", {}) or {}
        setting_keys = (
            "MicroscopeModel",
            "ObjectiveName",
            "Magnification",
            "NumericalAperture",
            "Zoom",
            "Pinhole",
            "PinholeAiry",
            "PixelDwellTime",
            "LineAverage",
            "ScanSpeed",
            "ZUseModeName",
            "ScanMode",
        )
        acquisition = {key: settings.get(key) for key in setting_keys if key in settings}
        records.append(
            make_series_record(
                index=index,
                name=getattr(image, "name", None),
                axes="".join(axes_parts),
                shape=shape,
                dtype=dtype,
                voxel_size_um=voxel,
                channels=int(getattr(image, "channels", 1) or 1),
                details={
                    "timepoints": nt,
                    "mosaic_tiles": nm,
                    "bit_depth": list(bit_depth) if isinstance(bit_depth, (tuple, list)) else bit_depth,
                    "scale_raw": list(scale) if isinstance(scale, (tuple, list)) else scale,
                    "acquisition": acquisition,
                },
                backend="readlif",
                calibration_basis=(
                    "readlif scale tuple is (x, y, z) in micrometres; "
                    "the absolute z scale is used because its sign encodes scan direction"
                    if verified
                    else None
                ),
                calibration_verified=verified,
            )
        )
    return {
        "detected_format": "Leica LIF",
        "backend": "readlif",
        "backend_version": package_version("readlif"),
        "series": records,
        "recommended_series": recommend_series(records),
        "warnings": [],
    }


def inspect_nd2(path: Path) -> dict[str, Any]:
    nd2 = importlib.import_module("nd2")
    warnings: list[str] = []
    with nd2.ND2File(path) as nd2_file:
        sizes = dict(getattr(nd2_file, "sizes", {}) or {})
        shape = list(getattr(nd2_file, "shape", []))
        axes = ""
        raw_axes: dict[str, int] = {}
        try:
            axes, raw_axes = nd2_axis_letters(sizes)
        except ValueError as exc:
            warnings.append(str(exc))
        voxel = {"z": None, "y": None, "x": None}
        voxel_raw: Any = None
        verified = False
        try:
            raw_voxel = nd2_file.voxel_size()
            if all(hasattr(raw_voxel, axis) for axis in ("x", "y", "z")):
                voxel = {
                    "z": clean_number(raw_voxel.z),
                    "y": clean_number(raw_voxel.y),
                    "x": clean_number(raw_voxel.x),
                }
                voxel_raw = {
                    "x": clean_number(raw_voxel.x),
                    "y": clean_number(raw_voxel.y),
                    "z": clean_number(raw_voxel.z),
                }
                verified = all(
                    voxel[axis] is not None and voxel[axis] > 0 for axis in ("z", "y", "x")
                )
            else:
                voxel_raw = [str(value) for value in raw_voxel] if isinstance(raw_voxel, (tuple, list)) else str(raw_voxel)
        except Exception:
            voxel_raw = None
        channels_info = []
        axes_calibrated = None
        metadata = getattr(nd2_file, "metadata", None)
        for channel in list(getattr(metadata, "channels", []) or []):
            channel_meta = getattr(channel, "channel", None)
            microscope = getattr(channel, "microscope", None)
            volume = getattr(channel, "volume", None)
            if axes_calibrated is None and volume is not None:
                axes_calibrated = getattr(volume, "axesCalibrated", None)
            channels_info.append(
                {
                    "name": getattr(channel_meta, "name", None),
                    "excitation_nm": getattr(channel_meta, "excitationLambdaNm", None),
                    "emission_nm": getattr(channel_meta, "emissionLambdaNm", None),
                    "objective_name": getattr(microscope, "objectiveName", None),
                    "objective_magnification": getattr(microscope, "objectiveMagnification", None),
                    "numerical_aperture": getattr(microscope, "objectiveNumericalAperture", None),
                    "zoom_magnification": getattr(microscope, "zoomMagnification", None),
                    "pinhole_diameter_um": getattr(microscope, "pinholeDiameterUm", None),
                    "axes_calibrated": getattr(volume, "axesCalibrated", None),
                }
            )
        if verified and axes_calibrated is not None and not all(axes_calibrated):
            verified = False
            warnings.append("ND2 metadata reports one or more uncalibrated spatial axes.")
        record = make_series_record(
            index=0,
            name=path.name,
            axes=axes,
            shape=shape,
            dtype=getattr(nd2_file, "dtype", None),
            voxel_size_um=voxel,
            details={
                "sizes_raw": raw_axes,
                "voxel_size_raw": voxel_raw,
                "channels": channels_info,
            },
            backend="nd2",
            calibration_basis=(
                "nd2 VoxelSize named tuple exposes x, y, z attributes in micrometres; "
                "metadata axesCalibrated are all true"
                if verified
                else None
            ),
            calibration_verified=verified,
        )
    return {
        "detected_format": "Nikon ND2",
        "backend": "nd2",
        "backend_version": package_version("nd2"),
        "series": [record],
        "recommended_series": 0 if record["is_3d"] else None,
        "warnings": warnings,
    }


def inspect_czi(path: Path) -> dict[str, Any]:
    czi_module = importlib.import_module("aicspylibczi")
    czi = czi_module.CziFile(str(path))
    order, dimension_entries = czi_dimension_specs(czi)
    metadata = parse_czi_metadata_summary(czi)
    voxel = metadata["voxel_size_um"]
    verified = all(voxel[axis] is not None and voxel[axis] > 0 for axis in ("z", "y", "x"))
    pixel_type = str(getattr(czi, "pixel_type", "") or "")
    dtype_map = {
        "gray8": "uint8",
        "gray16": "uint16",
        "gray32": "uint32",
        "gray32float": "float32",
        "gray64float": "float64",
    }
    dtype = dtype_map.get(pixel_type.lower(), pixel_type or None)
    records = []
    for position, entry in enumerate(dimension_entries):
        scene_span = entry.get("S")
        if len(dimension_entries) == 1 and scene_span and scene_span[1] - scene_span[0] > 1:
            scene_indices = list(range(scene_span[0], scene_span[1]))
        elif scene_span:
            scene_indices = [scene_span[0]]
        else:
            scene_indices = [position]
        for scene_index in scene_indices:
            axes_parts = []
            shape = []
            for axis in order:
                if axis == "S" or axis not in entry:
                    continue
                axes_parts.append(axis)
                shape.append(entry[axis][1] - entry[axis][0])
            records.append(
                make_series_record(
                    index=int(scene_index),
                    name=f"{path.name} scene {scene_index}",
                    axes="".join(axes_parts),
                    shape=shape,
                    dtype=dtype,
                    voxel_size_um=voxel,
                    details={
                        "scene_index": int(scene_index),
                        "dimension_ranges": entry,
                        "pixel_type": pixel_type,
                        "scaling_raw_m": metadata["scaling_raw_m"],
                        "channel_names": metadata["channel_names"],
                    },
                    backend="aicspylibczi",
                    scenes=len(scene_indices) if len(dimension_entries) == 1 else len(dimension_entries),
                    calibration_basis=(
                        "CZI Scaling/Distance values are SI metres and were converted to micrometres"
                        if verified
                        else None
                    ),
                    calibration_verified=verified,
                )
            )
    warnings = []
    if not verified:
        warnings.append(
            "CZI Scaling X/Y/Z values were incomplete or unreadable; voxel_size_um remains null."
        )
    try:
        if czi.is_mosaic():
            warnings.append("CZI metadata reports a mosaic acquisition; verify tile fusion before quantification.")
    except Exception:
        pass
    return {
        "detected_format": "Zeiss CZI",
        "backend": "aicspylibczi",
        "backend_version": package_version("aicspylibczi"),
        "series": records,
        "recommended_series": recommend_series(records),
        "warnings": warnings,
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
                        backend="bioio",
                        scenes=scene_count,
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
                        backend="bioio",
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
                backend="aicsimageio",
                scenes=len(getattr(image, "scenes", []) or []) or None,
            )
        ]
    return {
        "detected_format": "generic microscopy container",
        "backend": module_name,
        "backend_version": package_version(module_name),
        "series": records,
        "recommended_series": recommend_series(records),
        "warnings": [
            "Generic reader fallback used; verify axis order and spacing units.",
            *(
                [
                    "AICSImage inspection/extraction currently exposes series index 0 only; "
                    "use BioIO or export each scene separately when a file has multiple scenes."
                ]
                if module_name == "aicsimageio"
                else []
            ),
        ],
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
    for item in manifest.get("series", []):
        verified = bool(item.pop("_calibration_verified", False))
        item.update(
            calibration_assessment(
                manifest.get("backend"), item.get("voxel_size_um"), verified=verified
            )
        )
    manifest["attempts"] = attempts
    return manifest


def ensure_non_destructive_output(source: Path, output: Path) -> None:
    if output.resolve(strict=False) == source.resolve(strict=False):
        raise ValueError("Output path must differ from the read-only input file")


def parse_range(text: str | None, axis: str, size: int) -> slice | None:
    if not text:
        return None
    parts = text.split(":")
    if len(parts) != 2:
        raise ValueError(f"Range must be start:stop, got {text}")
    start = int(parts[0]) if parts[0] else 0
    stop = int(parts[1]) if parts[1] else size
    if start < 0 or stop < 0:
        raise ValueError(f"{axis} range must use non-negative indices, got {text}")
    if stop <= start:
        raise ValueError(f"{axis} range must be non-empty, got {text}")
    if start >= size or stop > size:
        raise ValueError(
            f"{axis} range {start}:{stop} is outside the selected axis size {size}"
        )
    return slice(start, stop)


def squeeze_selected_axes(
    array, axes: str, channel: int, time: int, backend: str = "generic"
):
    import numpy as np

    source_axes = str(axes).upper()
    if len(set(source_axes)) != len(source_axes):
        raise ValueError(f"Duplicate axis labels are ambiguous: {axes}")
    axes_list = list(source_axes)
    sample_axis_backends = {"tifffile", "oiffile", "nd2"}
    channel_axis = (
        "C"
        if "C" in source_axes
        else ("S" if "S" in source_axes and backend in sample_axis_backends else None)
    )
    selections = {"T": time}
    if channel_axis is not None:
        selections[channel_axis] = channel
    for axis in list(axes_list):
        if axis in selections:
            index = selections[axis]
            size = array.shape[axes_list.index(axis)]
            if index < 0 or index >= size:
                raise IndexError(f"Axis {axis} index {index} outside size {size}")
            array = np.take(array, index, axis=axes_list.index(axis))
            axes_list.pop(axes_list.index(axis))
    if channel != 0 and channel_axis is None:
        raise ValueError(
            f"Requested channel index {channel}, but the source axes are '{source_axes}'."
        )
    if time != 0 and "T" not in source_axes:
        raise ValueError(
            f"Requested time index {time}, but the source axes are '{source_axes}'."
        )
    axes = "".join(axes_list)
    for axis in list(axes):
        size = array.shape[axes.index(axis)]
        if axis in "ZYX":
            continue
        if size == 1:
            array = np.take(array, 0, axis=axes.index(axis))
            axes = axes.replace(axis, "", 1)
        else:
            raise ValueError(
                f"Axis {axis} has size {size}; select or remove it explicitly before extraction."
            )
    if set(axes) not in ({"Z", "Y", "X"}, {"Y", "X"}):
        raise ValueError(f"Selected data axes are not exactly YX or ZYX: {axes}")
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
        squeezed, normalized_axes = squeeze_selected_axes(
            array, str(series.axes), channel, time, backend="tifffile"
        )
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
        return squeeze_selected_axes(array, axes, channel, time, backend="oiffile")


def extract_lif(path: Path, series_index: int, channel: int, time: int):
    import numpy as np

    reader_module = importlib.import_module("readlif.reader")
    lif_file = reader_module.LifFile(str(path))
    images = list(lif_file.get_iter_image())
    if not 0 <= series_index < len(images):
        raise IndexError(f"LIF series index {series_index} outside size {len(images)}")
    image = images[series_index]
    dims = getattr(image, "dims", None)
    if dims is not None:
        nz = int(getattr(dims, "z", 1) or 1)
        nt = int(getattr(dims, "t", 1) or 1)
        nm = int(getattr(dims, "m", 1) or 1)
    else:
        nz = int(getattr(image, "nz", 1) or 1)
        nt = int(getattr(image, "nt", 1) or 1)
        nm = int(getattr(image, "n_mosaic", 1) or 1)
    nc = int(getattr(image, "channels", getattr(image, "nc", 1)) or 1)
    if nm > 1:
        raise ValueError(
            f"LIF series {series_index} contains {nm} mosaic tiles; "
            "fuse or select one tile explicitly before ZYX extraction."
        )
    if not 0 <= channel < nc:
        raise IndexError(f"LIF channel index {channel} outside size {nc}")
    if not 0 <= time < nt:
        raise IndexError(f"LIF time index {time} outside size {nt}")
    frames = [np.asarray(image.get_frame(z=z, t=time, c=channel)) for z in range(nz)]
    return np.stack(frames, axis=0), "ZYX"


def extract_nd2(path: Path, series_index: int, channel: int, time: int):
    import numpy as np

    nd2 = importlib.import_module("nd2")
    with nd2.ND2File(path) as nd2_file:
        sizes = dict(getattr(nd2_file, "sizes", {}) or {})
        axes, _ = nd2_axis_letters(sizes)
        array = np.asarray(nd2_file.asarray())
        return squeeze_selected_axes(array, axes, channel, time, backend="nd2")


def extract_czi(path: Path, series_index: int, channel: int, time: int):
    import numpy as np

    czi_module = importlib.import_module("aicspylibczi")
    czi = czi_module.CziFile(str(path))
    if hasattr(czi, "get_dims_shape"):
        order, entries = czi_dimension_specs(czi)
        if len(entries) == 1:
            entry = entries[0]
        elif 0 <= series_index < len(entries):
            entry = entries[series_index]
        else:
            raise IndexError(
                f"CZI series/scene index {series_index} outside size {len(entries)}"
            )
        kwargs: dict[str, int] = {}
        if "S" in entry or "S" in order:
            kwargs["S"] = series_index
        elif series_index != 0 and len(entries) > 1:
            raise ValueError(
                "CZI reader exposes multiple shape entries without an S axis; "
                "scene selection is ambiguous."
            )
        if "C" in order:
            kwargs["C"] = channel
        if "T" in order:
            kwargs["T"] = time
        selected_axes = {"S", "C", "T", "Z", "Y", "X"}
        for axis in order:
            if axis in selected_axes:
                continue
            span = entry.get(axis, [0, 1])
            size = span[1] - span[0]
            if size > 1:
                raise ValueError(
                    f"CZI axis {axis} has size {size}; select or remove it explicitly "
                    "before extraction."
                )
            kwargs[axis] = span[0]
        result = czi.read_image(**kwargs)
        selected_channel = 0
        selected_time = 0
    else:
        result = czi.read_image(scene=series_index)
        selected_channel = channel
        selected_time = time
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
            axis_letters = []
            for item in dim_spec:
                if isinstance(item, (list, tuple)) and item:
                    token = item[0]
                else:
                    token = getattr(item, "name", item)
                if token is None or not str(token).strip():
                    raise RuntimeError("CZI reader returned an empty axis label")
                axis_letters.append(str(token).strip()[0].upper())
            axes = "".join(axis_letters)
    if len(axes) != np.asarray(array).ndim:
        raise RuntimeError(
            "CZI reader did not expose enough axis information for safe extraction; "
            "use inspect output and convert to calibrated OME-TIFF if necessary."
        )
    return squeeze_selected_axes(
        np.asarray(array),
        axes,
        selected_channel,
        selected_time,
        backend="aicspylibczi",
    )


def extract_generic(path: Path, series_index: int, channel: int, time: int, backend: str):
    if backend == "bioio":
        module = importlib.import_module("bioio")
        image = module.BioImage(path)
        image.set_scene(series_index)
        data = image.get_image_data("ZYX", C=channel, T=time)
        return data, "ZYX"
    if backend == "aicsimageio":
        module = importlib.import_module("aicsimageio")
        image = module.AICSImage(path)
        data = image.get_image_data("ZYX", C=channel, T=time)
        return data, "ZYX"
    raise RuntimeError(f"Unsupported generic extraction backend: {backend}")


def extract_command(args) -> int:
    import numpy as np

    path = Path(args.input).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()
    if args.series < 0:
        raise ValueError("--series must be non-negative")
    if args.channel < 0:
        raise ValueError("--channel must be non-negative")
    if args.time < 0:
        raise ValueError("--time must be non-negative")
    ensure_non_destructive_output(path, output)
    manifest = inspect_file(path, include_hash=True)
    backend = manifest.get("backend")
    if not backend:
        raise RuntimeError("No reader backend is available. Run 'inspect' for installation hints.")
    selected_series = next(
        (item for item in manifest.get("series", []) if item.get("index") == args.series),
        None,
    )
    if selected_series is None:
        raise RuntimeError(
            f"Series {args.series} was not found in the inspection manifest "
            f"({len(manifest.get('series', []))} series available)."
        )
    channel_count = selected_series.get("channels")
    if isinstance(channel_count, int) and args.channel >= channel_count:
        raise IndexError(
            f"Channel index {args.channel} is outside the selected series size {channel_count}."
        )
    time_count = selected_series.get("timepoints")
    if isinstance(time_count, int) and args.time >= time_count:
        raise IndexError(
            f"Time index {args.time} is outside the selected series size {time_count}."
        )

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
        array, axes = extract_generic(path, args.series, args.channel, args.time, backend)

    if getattr(array, "ndim", None) != 3:
        raise RuntimeError(f"Normalized extraction must have 3 axes, got {getattr(array, 'shape', None)}")
    full_shape = [int(size) for size in array.shape]
    z_range = parse_range(args.z_range, "z", full_shape[0])
    y_range = parse_range(args.y_range, "y", full_shape[1])
    x_range = parse_range(args.x_range, "x", full_shape[2])
    if z_range:
        array = array[z_range, :, :]
    if y_range:
        array = array[:, y_range, :]
    if x_range:
        array = array[:, :, x_range]
    array = np.asarray(array)
    if not math.isfinite(args.max_memory_gb) or args.max_memory_gb <= 0:
        raise ValueError("--max-memory-gb must be a finite positive number")
    bytes_required = array.nbytes
    if bytes_required > args.max_memory_gb * (1024**3) and not args.force:
        raise RuntimeError(
            f"Selected volume needs {bytes_required / 1024**3:.2f} GiB, above "
            f"--max-memory-gb={args.max_memory_gb}. Use cropping or --force."
        )

    sidecar_path = output.with_suffix(output.suffix + ".metadata.json")
    ensure_non_destructive_output(path, sidecar_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as handle:
        np.save(handle, array, allow_pickle=False)
    sidecar = {
        "source": str(path),
        "source_sha256": manifest.get("file", {}).get("sha256"),
        "reader_backend": backend,
        "backend_version": manifest.get("backend_version"),
        "series_index": args.series,
        "source_axes": selected_series.get("axes"),
        "source_spatial_shape_zyx": selected_series.get("spatial_shape_zyx"),
        "selected_axes": axes,
        "array_shape_zyx": list(array.shape),
        "dtype": str(array.dtype),
        "is_3d": bool(array.shape[0] > 1),
        "selected_channel": args.channel,
        "selected_timepoint": args.time,
        "voxel_size_um": selected_series.get("voxel_size_um"),
        "calibration_status": selected_series.get("calibration_status"),
        "calibration_issues": selected_series.get("calibration_issues"),
        "calibration_basis": selected_series.get("calibration_basis"),
        "quantification_ready": bool(
            selected_series.get("calibration_status") == "calibrated"
            and array.shape[0] > 1
        ),
        "crop": {
            "z": args.z_range,
            "y": args.y_range,
            "x": args.x_range,
        },
        "crop_indices": {
            "z": {"start": z_range.start if z_range else 0, "stop": z_range.stop if z_range else full_shape[0]},
            "y": {"start": y_range.start if y_range else 0, "stop": y_range.stop if y_range else full_shape[1]},
            "x": {"start": x_range.start if x_range else 0, "stop": x_range.stop if x_range else full_shape[2]},
        },
        "output_npy": str(output),
    }
    sidecar_path.write_text(json.dumps(sidecar, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(sidecar, indent=2, ensure_ascii=False))
    return 0


def inspect_command(args) -> int:
    path = Path(args.input).expanduser().resolve()
    if args.output:
        output = Path(args.output).expanduser().resolve()
        ensure_non_destructive_output(path, output)
    manifest = inspect_file(path, include_hash=not args.no_hash)
    text = json.dumps(manifest, indent=2, ensure_ascii=False)
    if args.output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
        print(f"Wrote {output}")
    print(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect or extract normalized confocal volumes with calibration status."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect", help="Inspect metadata and list standardized series.")
    inspect_parser.add_argument("input", help="Input microscopy file")
    inspect_parser.add_argument("--output", help="Write metadata manifest JSON")
    inspect_parser.add_argument("--no-hash", action="store_true", help="Skip SHA-256 hashing")
    inspect_parser.set_defaults(func=inspect_command)

    extract_parser = subparsers.add_parser(
        "extract", help="Extract a selected channel/time/series to normalized ZYX .npy with calibration status"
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
