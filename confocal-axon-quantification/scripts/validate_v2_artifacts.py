from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader), list(reader.fieldnames or [])


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate latent-continuity v2 artifacts and result separation."
    )
    parser.add_argument("--sample-dir", required=True)
    parser.add_argument(
        "--segments-dir",
        help="Directory containing observed_segments and segment_peaks; defaults to --sample-dir.",
    )
    parser.add_argument("--sample-id", required=True)
    parser.add_argument("--output-json", required=True)
    args = parser.parse_args()
    directory = Path(args.sample_dir).resolve()
    segments_dir = Path(args.segments_dir).resolve() if args.segments_dir else directory
    sample = args.sample_id
    errors: list[str] = []
    warnings: list[str] = []
    checked: dict[str, int | bool | str] = {}

    required = {
        "segments": segments_dir / f"observed_segments_{sample}.csv",
        "peaks": segments_dir / f"segment_peaks_{sample}.csv",
        "candidate_edges": directory / f"all_candidate_edges_{sample}.csv",
        "accepted_gaps": directory / f"latent_gaps_{sample}.csv",
        "ambiguous_gaps": directory / f"ambiguous_bridges_{sample}.csv",
        "latent_tracks": directory / f"latent_tracks_{sample}.csv",
        "crossings": directory / f"crossings_v2_{sample}.csv",
        "counts": directory / f"counts_by_distance_and_tier_{sample}.csv",
        "summary": directory / f"v2_summary_{sample}.json",
    }
    for key, path in required.items():
        if not path.exists():
            errors.append(f"missing required artifact: {key} ({path.name})")

    if not errors:
        tracks, track_fields = read_csv(required["latent_tracks"])
        crossings, crossing_fields = read_csv(required["crossings"])
        counts, count_fields = read_csv(required["counts"])
        gaps, gap_fields = read_csv(required["accepted_gaps"])
        summary = json.loads(required["summary"].read_text(encoding="utf-8"))
        checked.update(
            {
                "segments": len(read_csv(required["segments"])[0]),
                "peaks": len(read_csv(required["peaks"])[0]),
                "candidate_edges": len(read_csv(required["candidate_edges"])[0]),
                "accepted_gaps": len(gaps),
                "ambiguous_gaps": len(read_csv(required["ambiguous_gaps"])[0]),
                "latent_tracks": len(tracks),
                "crossings": len(crossings),
                "count_rows": len(counts),
            }
        )
        for name, fields, required_fields in [
            (
                "latent_tracks",
                track_fields,
                [
                    "latent_path_length_um",
                    "observed_support_um",
                    "visible_coverage_fraction",
                    "min_gap_posterior",
                    "strong_seed_count",
                ],
            ),
            (
                "crossings",
                crossing_fields,
                ["crossing_type", "distance_um", "status"],
            ),
            (
                "accepted_gaps",
                gap_fields,
                ["gap_um", "probability", "bridge_status"],
            ),
        ]:
            missing = [field for field in required_fields if field not in fields]
            if missing:
                errors.append(f"{name} missing fields: {missing}")

        allowed_types = {
            "observed_direct_crossing",
            "inferred_bridged_crossing",
            "bridge_ambiguous",
        }
        bad_types = sorted(
            {
                row.get("crossing_type", "")
                for row in crossings
                if row.get("crossing_type") not in allowed_types
            }
        )
        if bad_types:
            errors.append(f"unexpected crossing_type values: {bad_types}")

        for row in gaps:
            try:
                p = float(row["probability"])
                if not 0.0 <= p <= 1.0:
                    errors.append(f"gap probability outside [0,1]: {p}")
                    break
            except (KeyError, ValueError):
                errors.append("non-numeric gap probability")
                break

        coverage_errors = 0
        for row in tracks:
            try:
                latent = float(row["latent_path_length_um"])
                observed = float(row["observed_support_um"])
                coverage = float(row["visible_coverage_fraction"])
                expected = observed / max(latent, 1e-9)
                if abs(expected - coverage) > 1e-5:
                    coverage_errors += 1
            except (KeyError, ValueError):
                coverage_errors += 1
        if coverage_errors:
            errors.append(f"coverage inconsistencies: {coverage_errors}")

        required_count_fields = {
            "distance_um",
            "length_tier_um",
            "observed_direct_count",
            "inferred_bridged_count",
            "total_including_inferred",
        }
        missing_count = sorted(required_count_fields - set(count_fields))
        if missing_count:
            errors.append(f"count table missing fields: {missing_count}")
        else:
            for row in counts:
                direct = int(row["observed_direct_count"])
                inferred = int(row["inferred_bridged_count"])
                total = int(row["total_including_inferred"])
                if min(direct, inferred, total) < 0 or direct + inferred != total:
                    errors.append(
                        "count additivity failure at distance "
                        f"{row['distance_um']} tier {row['length_tier_um']}"
                    )
                    break

        if int(summary.get("negative_control_strong_seed_zero_accepted_total", -1)) != 0:
            errors.append("strong-seed negative control accepted total is not zero")
        if not bool(summary.get("direct_and_inferred_crossings_separated", True)):
            errors.append("summary does not assert direct/inferred separation")
        if len(counts) == 0:
            warnings.append("counts table is empty")
        if len(tracks) == 0:
            warnings.append("latent tracks table is empty")

    result = {
        "sample_id": sample,
        "sample_dir": str(directory),
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "checked": checked,
    }
    output = Path(args.output_json)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
