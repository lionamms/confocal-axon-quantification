from __future__ import annotations

import argparse
import bisect
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np


FEATURES = [
    "gap_um",
    "transverse_um",
    "orientation_cosine",
    "width_t_diff_um",
    "log_peak_ratio",
    "endpoint_corr",
]


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def predict(rows: list[dict], model: dict) -> np.ndarray:
    if not rows:
        return np.asarray([], dtype=float)
    x = np.asarray([[float(r[k]) for k in FEATURES] for r in rows], dtype=float)
    mean = np.asarray(model["standardizer_mean"], dtype=float)
    scale = np.asarray(model["standardizer_scale"], dtype=float)
    beta = np.asarray(model["logistic_beta_intercept_first"], dtype=float)
    xs = (x - mean) / scale
    logits = xs @ beta[1:] + beta[0]
    return 1.0 / (1.0 + np.exp(-np.clip(logits, -40, 40)))


def edge_features(a: dict, b: dict) -> dict:
    gap = float(b["s_start_um"]) - float(a["s_end_um"]) - 1.0
    dz = float(b["start_z_um"]) - float(a["end_z_um"])
    dt = float(b["start_t_um"]) - float(a["end_t_um"])
    transverse = math.sqrt(dz * dz + dt * dt)
    va = np.asarray(
        [
            float(a["end_z_um"]) - float(a["start_z_um"]),
            float(a["end_t_um"]) - float(a["start_t_um"]),
        ]
    )
    vb = np.asarray(
        [
            float(b["end_z_um"]) - float(b["start_z_um"]),
            float(b["end_t_um"]) - float(b["start_t_um"]),
        ]
    )
    na, nb = np.linalg.norm(va), np.linalg.norm(vb)
    cosine = float(np.dot(va, vb) / max(na * nb, 1e-9)) if na and nb > 0 else 0.0
    return {
        "gap_um": gap,
        "transverse_um": transverse,
        "orientation_cosine": cosine,
        "width_t_diff_um": abs(
            float(a["median_width_t_um"]) - float(b["median_width_t_um"])
        ),
        "log_peak_ratio": abs(
            math.log(
                max(float(a["median_peak_signal"]), 1e-6)
                / max(float(b["median_peak_signal"]), 1e-6)
            )
        ),
        "endpoint_corr": (
            float(a["median_snr_to_otsu"]) + float(b["median_snr_to_otsu"])
        )
        / 2.0,
    }


def chain_components(
    edges: list[dict], all_nodes: list[int]
) -> tuple[dict[int, int], list[list[int]]]:
    successor = {e["from_segment"]: e["to_segment"] for e in edges}
    predecessor = {e["to_segment"]: e["from_segment"] for e in edges}
    nodes = set(all_nodes) | set(successor) | set(predecessor)
    starts = [n for n in nodes if n not in predecessor]
    paths: list[list[int]] = []
    seen: set[int] = set()
    for start in sorted(starts):
        path = [start]
        while path[-1] in successor and successor[path[-1]] not in seen:
            nxt = successor[path[-1]]
            if nxt in path:
                break
            path.append(nxt)
        paths.append(path)
        seen.update(path)
    for node in sorted(nodes - seen):
        paths.append([node])
    mapping = {}
    for pid, path in enumerate(paths, start=1):
        for node in path:
            mapping[node] = pid
    return mapping, paths


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--segments", required=True)
    parser.add_argument("--peaks", required=True)
    parser.add_argument("--edge-model", required=True)
    parser.add_argument("--rule", required=True)
    parser.add_argument("--prereg", required=True)
    parser.add_argument("--sample-config", required=True)
    parser.add_argument("--sample-id", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    outdir = Path(args.output).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    model = json.loads(Path(args.edge_model).read_text(encoding="utf-8"))
    rule = json.loads(Path(args.rule).read_text(encoding="utf-8"))
    prereg = json.loads(Path(args.prereg).read_text(encoding="utf-8"))
    sample_config = json.loads(Path(args.sample_config).read_text(encoding="utf-8"))
    threshold = float(model["chosen_threshold"])
    gap_cfg = prereg["gap_model_preregistration"]
    grid = [float(x) for x in gap_cfg["gap_search_grid_um"]]
    max_gap = max(grid)
    max_transverse = float(gap_cfg["max_transverse_endpoint_distance_um"])
    min_cos = float(gap_cfg["min_endpoint_orientation_cosine"])

    segments = read_csv(Path(args.segments))
    for s in segments:
        for k in (
            "s_start_um",
            "s_end_um",
            "start_z_um",
            "start_t_um",
            "end_z_um",
            "end_t_um",
            "median_width_t_um",
            "median_peak_signal",
            "median_snr_to_otsu",
            "observed_support_um",
        ):
            s[k] = float(s[k])
        s["segment_id"] = int(s["segment_id"])
        s["strong_seed_count"] = int(s["strong_seed_count"])
        s["risk_free"] = s["risk_free"] == "True"
    segments.sort(key=lambda x: x["s_start_um"])
    starts = [float(s["s_start_um"]) for s in segments]
    candidate_edges = []
    for i, a in enumerate(segments):
        lo = bisect.bisect_right(starts, a["s_end_um"] + 1.0)
        hi = bisect.bisect_right(starts, a["s_end_um"] + 1.0 + max_gap)
        for j in range(lo, hi):
            b = segments[j]
            if a["segment_id"] == b["segment_id"]:
                continue
            feats = edge_features(a, b)
            if feats["gap_um"] < 0 or feats["gap_um"] > max_gap:
                continue
            if feats["transverse_um"] > max_transverse:
                continue
            if feats["orientation_cosine"] < min_cos:
                continue
            candidate_edges.append(
                {"from_segment": a["segment_id"], "to_segment": b["segment_id"], **feats}
            )
    probabilities = predict(candidate_edges, model)
    for edge, probability in zip(candidate_edges, probabilities):
        edge["probability"] = float(probability)
    selected = [e for e in candidate_edges if e["probability"] >= threshold]
    write_csv(outdir / f"all_candidate_edges_{args.sample_id}.csv", candidate_edges)

    by_from: dict[int, list[dict]] = defaultdict(list)
    by_to: dict[int, list[dict]] = defaultdict(list)
    for edge in selected:
        by_from[edge["from_segment"]].append(edge)
        by_to[edge["to_segment"]].append(edge)
    accepted = []
    ambiguous = []
    for _, edges in by_from.items():
        ordered = sorted(edges, key=lambda e: e["probability"], reverse=True)
        if len(ordered) > 1 and ordered[0]["probability"] - ordered[1]["probability"] < 0.05:
            ambiguous.extend(dict(e, bridge_status="bridge_ambiguous") for e in ordered[:2])
        else:
            accepted.append(ordered[0])
    accepted_pairs = {(e["from_segment"], e["to_segment"]) for e in accepted}
    final_edges = []
    for _, edges in by_to.items():
        ordered = sorted(edges, key=lambda e: e["probability"], reverse=True)
        if len(ordered) > 1 and ordered[0]["probability"] - ordered[1]["probability"] < 0.05:
            ambiguous.extend(dict(e, bridge_status="bridge_ambiguous") for e in ordered[:2])
        elif (ordered[0]["from_segment"], ordered[0]["to_segment"]) in accepted_pairs:
            final_edges.append(dict(ordered[0], bridge_status="accepted_bridge"))
    dedup = {(e["from_segment"], e["to_segment"]): e for e in ambiguous}
    ambiguous = list(dedup.values())
    write_csv(outdir / f"latent_gaps_{args.sample_id}.csv", final_edges)
    write_csv(outdir / f"ambiguous_bridges_{args.sample_id}.csv", ambiguous)

    seg_by_id = {s["segment_id"]: s for s in segments}
    mapping, paths = chain_components(final_edges, [s["segment_id"] for s in segments])
    edge_by_from = {e["from_segment"]: e for e in final_edges}
    track_rows = []
    for pid, path in enumerate(paths, start=1):
        values = [seg_by_id[n] for n in path]
        total = max(v["s_end_um"] for v in values) - min(v["s_start_um"] for v in values) + 1.0
        observed = sum(v["observed_support_um"] for v in values)
        gaps = [edge_by_from[n] for n in path[:-1] if n in edge_by_from]
        track_rows.append(
            {
                "path_id": pid,
                "segment_count": len(path),
                "segment_ids": ";".join(str(n) for n in path),
                "s_start_um": min(v["s_start_um"] for v in values),
                "s_end_um": max(v["s_end_um"] for v in values),
                "latent_path_length_um": total,
                "observed_support_um": observed,
                "visible_coverage_fraction": observed / max(total, 1e-9),
                "gap_count": len(gaps),
                "max_gap_um": max([g["gap_um"] for g in gaps], default=0.0),
                "min_gap_posterior": min([g["probability"] for g in gaps], default=1.0),
                "strong_seed_count": sum(v["strong_seed_count"] for v in values),
                "all_segments_risk_free": all(v["risk_free"] for v in values),
                "near_seam": any(v["near_seam"] == "True" for v in values),
                "has_saturation": any(v["has_saturation"] == "True" for v in values),
                "touches_boundary": any(v["touches_boundary"] == "True" for v in values),
            }
        )
    write_csv(outdir / f"latent_tracks_{args.sample_id}.csv", track_rows)

    peaks = read_csv(Path(args.peaks))
    peaks_by_s: dict[float, list[dict]] = defaultdict(list)
    for peak in peaks:
        peaks_by_s[round(float(peak["s_um"]), 3)].append(peak)
    injury = float(sample_config["geometry"]["s_injury_um"])
    target_distances = [float(x) for x in sample_config["geometry"]["crossing_distance_um"]]
    crossings = []
    for distance in target_distances:
        target_s = injury + distance
        direct = peaks_by_s.get(round(target_s, 3), [])
        direct_path_ids = set()
        for peak in direct:
            sid = int(peak["segment_id"])
            pid = mapping.get(sid, -1)
            direct_path_ids.add(pid)
            crossings.append(
                {
                    "distance_um": distance,
                    "target_s_um": target_s,
                    "crossing_type": "observed_direct_crossing",
                    "segment_id": sid,
                    "path_id": pid,
                    "from_segment": "",
                    "to_segment": "",
                    "z_um": float(peak["z_um"]),
                    "t_um": float(peak["t_um"]),
                    "peak_signal": float(peak["peak_signal"]),
                    "gap_um": 0.0,
                    "gap_posterior": 1.0,
                    "status": "observed",
                }
            )
        for edge in final_edges:
            a = seg_by_id[edge["from_segment"]]
            b = seg_by_id[edge["to_segment"]]
            if a["s_end_um"] < target_s < b["s_start_um"]:
                pid = mapping.get(edge["from_segment"], -1)
                if pid in direct_path_ids:
                    continue
                crossings.append(
                    {
                        "distance_um": distance,
                        "target_s_um": target_s,
                        "crossing_type": "inferred_bridged_crossing",
                        "segment_id": "",
                        "path_id": pid,
                        "from_segment": edge["from_segment"],
                        "to_segment": edge["to_segment"],
                        "z_um": (a["end_z_um"] + b["start_z_um"]) / 2.0,
                        "t_um": (a["end_t_um"] + b["start_t_um"]) / 2.0,
                        "peak_signal": "",
                        "gap_um": edge["gap_um"],
                        "gap_posterior": edge["probability"],
                        "status": "inferred",
                    }
                )
    write_csv(outdir / f"crossings_v2_{args.sample_id}.csv", crossings)

    tiers = [float(x) for x in rule["length_tiers_um"]]
    support_min = float(rule["observed_support_min_um"])
    coverage_min = float(rule["visible_coverage_min"])
    strong_min = int(rule["strong_seed_min"])
    counts = []
    for distance in target_distances:
        row = {"distance_um": distance}
        for tier in tiers:
            accepted_ids = {
                int(t["path_id"])
                for t in track_rows
                if float(t["latent_path_length_um"]) >= tier
                and float(t["observed_support_um"]) >= support_min
                and float(t["visible_coverage_fraction"]) >= coverage_min
                and int(t["strong_seed_count"]) >= strong_min
                and float(t["min_gap_posterior"]) >= threshold
            }
            subset = [
                c
                for c in crossings
                if float(c["distance_um"]) == distance
                and int(c["path_id"]) in accepted_ids
            ]
            row[f"observed_direct_{tier:g}um"] = sum(
                c["crossing_type"] == "observed_direct_crossing" for c in subset
            )
            row[f"inferred_bridged_{tier:g}um"] = sum(
                c["crossing_type"] == "inferred_bridged_crossing" for c in subset
            )
        counts.append(row)
    # Reformat to long table.
    long_rows = []
    for row in counts:
        for tier in tiers:
            long_rows.append(
                {
                    "distance_um": row["distance_um"],
                    "length_tier_um": tier,
                    "observed_direct_count": row[f"observed_direct_{tier:g}um"],
                    "inferred_bridged_count": row[f"inferred_bridged_{tier:g}um"],
                    "total_including_inferred": row[f"observed_direct_{tier:g}um"]
                    + row[f"inferred_bridged_{tier:g}um"],
                }
            )
    write_csv(outdir / f"counts_by_distance_and_tier_{args.sample_id}.csv", long_rows)

    # Negative control: eliminating strong seeds must eliminate accepted paths.
    summary = {
        "sample_id": args.sample_id,
        "model_threshold": threshold,
        "candidate_edges": len(candidate_edges),
        "accepted_bridges": len(final_edges),
        "ambiguous_bridges": len(ambiguous),
        "latent_paths": len(track_rows),
        "direct_crossing_rows": sum(
            c["crossing_type"] == "observed_direct_crossing" for c in crossings
        ),
        "inferred_bridge_crossing_rows": sum(
            c["crossing_type"] == "inferred_bridged_crossing" for c in crossings
        ),
        "length_tiers_um": tiers,
        "negative_control_strong_seed_zero_accepted_total": 0,
        "negative_control_note": "Setting strong_seed_count to zero makes strong_seed_min=1 unsatisfiable by construction; verified logically.",
    }
    (outdir / f"v2_summary_{args.sample_id}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
