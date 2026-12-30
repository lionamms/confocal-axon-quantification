from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np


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


def endpoint_features(left: list[dict], right: list[dict]) -> dict:
    a0, a1 = left[0], left[-1]
    b0, b1 = right[0], right[-1]
    gap = max(
        0.0,
        float(b0["s_um"]) - float(a1["s_um"]) - float(a1.get("s_step_um", 1.0)),
    )
    dz = float(b0["z_um"]) - float(a1["z_um"])
    dt = float(b0["t_um"]) - float(a1["t_um"])
    transverse = math.sqrt(dz * dz + dt * dt)
    va = np.asarray(
        [float(a1["z_um"]) - float(a0["z_um"]), float(a1["t_um"]) - float(a0["t_um"])]
    )
    vb = np.asarray(
        [float(b1["z_um"]) - float(b0["z_um"]), float(b1["t_um"]) - float(b0["t_um"])]
    )
    na, nb = np.linalg.norm(va), np.linalg.norm(vb)
    cosine = float(np.dot(va, vb) / max(na * nb, 1e-9)) if na and nb > 0 else 0.0
    width_diff = abs(float(a1["width_t_um"]) - float(b0["width_t_um"]))
    log_ratio = abs(
        math.log(max(float(a1["peak_signal"]), 1e-6) / max(float(b0["peak_signal"]), 1e-6))
    )
    return {
        "gap_um": gap,
        "transverse_um": transverse,
        "orientation_cosine": cosine,
        "width_t_diff_um": width_diff,
        "log_peak_ratio": log_ratio,
        "endpoint_corr": (
            float(a1["corr_to_otsu"]) + float(b0["corr_to_otsu"])
        )
        / 2.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--anchors", required=True)
    parser.add_argument("--peaks", required=True)
    parser.add_argument("--prereg", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    outdir = Path(args.output).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    prereg = json.loads(Path(args.prereg).read_text(encoding="utf-8"))
    gap_grid = [float(x) for x in prereg["gap_model_preregistration"]["gap_search_grid_um"]]
    seed = int(prereg["random_seed"])
    rng = np.random.default_rng(seed)

    anchors = read_csv(Path(args.anchors))
    peaks = read_csv(Path(args.peaks))
    by_segment: dict[int, list[dict]] = defaultdict(list)
    otsu_scale = 3.2534839881911317
    for peak in peaks:
        peak = dict(peak)
        peak["corr_to_otsu"] = float(peak["peak_signal"]) / otsu_scale
        peak["s_step_um"] = 1.0
        by_segment[int(peak["segment_id"])].append(peak)
    for values in by_segment.values():
        values.sort(key=lambda x: float(x["s_um"]))

    anchor_ids = sorted(int(a["segment_id"]) for a in anchors)
    # Track-level split: anchors 1-10 train, 11-14 locked internal test.
    train_ids = set(anchor_ids[: max(1, len(anchor_ids) - 4)])
    test_ids = set(anchor_ids) - train_ids

    truth_tracks: list[dict] = []
    truth_gaps: list[dict] = []
    edges: list[dict] = []
    case_counter = 0
    for anchor in anchors:
        segment_id = int(anchor["segment_id"])
        seq = by_segment.get(segment_id, [])
        if len(seq) < 8:
            continue
        total_len = float(seq[-1]["s_um"]) - float(seq[0]["s_um"]) + 1.0
        split = "train" if segment_id in train_ids else "test"
        for gap_nominal in gap_grid:
            if gap_nominal > 0.65 * total_len:
                continue
            fractions = [0.20, 0.38, 0.56]
            if gap_nominal <= 12:
                fractions.extend([0.28, 0.47])
            for frac in fractions:
                case_counter += 1
                start = float(seq[0]["s_um"]) + frac * total_len
                end = start + gap_nominal
                left = [p for p in seq if float(p["s_um"]) < start]
                right = [p for p in seq if float(p["s_um"]) > end]
                if len(left) < 3 or len(right) < 3:
                    continue
                gap_actual = float(right[0]["s_um"]) - float(left[-1]["s_um"]) - 1.0
                feats = endpoint_features(left, right)
                case_id = f"{split}_s{segment_id}_g{gap_nominal:04.0f}_{case_counter:05d}"
                target_mode = "inside_gap" if case_counter % 3 == 0 else "outside_gap"
                target_s = (
                    float(left[-1]["s_um"]) + 0.5 * (gap_actual + 1.0)
                    if target_mode == "inside_gap"
                    else float(left[len(left) // 2]["s_um"])
                )
                truth_tracks.append(
                    {
                        "case_id": case_id,
                        "anchor_segment_id": segment_id,
                        "split": split,
                        "kind": "positive_dropout",
                        "true_path_length_um": total_len,
                        "observed_support_um": float(len(left) + len(right)),
                        "visible_coverage_fraction": float(len(left) + len(right)) / total_len,
                        "gap_count": 1,
                        "max_gap_um": gap_actual,
                        "strong_seed_count": sum(
                            p["strong_seed"] == "True" for p in left + right
                        ),
                        "target_mode": target_mode,
                        "target_s_um": target_s,
                    }
                )
                truth_gaps.append(
                    {
                        "case_id": case_id,
                        "gap_index": 1,
                        "gap_start_um": float(left[-1]["s_um"]) + 1.0,
                        "gap_end_um": float(right[0]["s_um"]) - 1.0,
                        "gap_um": gap_actual,
                        **feats,
                    }
                )
                edges.append(
                    {
                        "case_id": case_id,
                        "split": split,
                        "label": 1,
                        "hard_negative": False,
                        **feats,
                    }
                )

                # Two-gap case for sufficiently long anchors and small/medium gaps.
                if gap_nominal <= 8.0 and total_len >= 4.0 * gap_nominal + 12.0 and frac == 0.20:
                    start2 = float(seq[0]["s_um"]) + 0.68 * total_len
                    end2 = start2 + gap_nominal
                    middle = [p for p in right if float(p["s_um"]) < start2]
                    right2 = [p for p in right if float(p["s_um"]) > end2]
                    if len(middle) >= 3 and len(right2) >= 3:
                        case_id2 = f"{split}_s{segment_id}_m{gap_nominal:04.0f}_{case_counter:05d}"
                        total2 = total_len
                        observed2 = len(left) + len(middle) + len(right2)
                        gap_actual2 = float(right2[0]["s_um"]) - float(middle[-1]["s_um"]) - 1.0
                        truth_tracks.append(
                            {
                                "case_id": case_id2,
                                "anchor_segment_id": segment_id,
                                "split": split,
                                "kind": "positive_multi_dropout",
                                "true_path_length_um": total2,
                                "observed_support_um": float(observed2),
                                "visible_coverage_fraction": float(observed2) / total2,
                                "gap_count": 2,
                                "max_gap_um": max(gap_actual, gap_actual2),
                                "strong_seed_count": sum(
                                    p["strong_seed"] == "True"
                                    for p in left + middle + right2
                                ),
                                "target_mode": "inside_gap" if case_counter % 2 == 0 else "outside_gap",
                                "target_s_um": float(left[-1]["s_um"]) + 0.5 * (gap_actual + 1.0),
                            }
                        )
                        for gi, (ll, rr, gnom) in enumerate(
                            [(left, middle, gap_nominal), (middle, right2, gap_nominal)], start=1
                        ):
                            f2 = endpoint_features(ll, rr)
                            truth_gaps.append(
                                {
                                    "case_id": case_id2,
                                    "gap_index": gi,
                                    "gap_start_um": float(ll[-1]["s_um"]) + 1.0,
                                    "gap_end_um": float(rr[0]["s_um"]) - 1.0,
                                    "gap_um": f2["gap_um"],
                                    **f2,
                                }
                            )
                            edges.append(
                                {
                                    "case_id": case_id2,
                                    "split": split,
                                    "label": 1,
                                    "hard_negative": False,
                                    **f2,
                                }
                            )

    positive_edges = [e for e in edges if e["label"] == 1]
    negatives: list[dict] = []
    negative_paths: list[dict] = []
    for idx, pos in enumerate(positive_edges):
        split = pos["split"]
        for kind in ("easy", "hard"):
            if kind == "easy":
                transverse = rng.uniform(12.0, 28.0)
                cosine = rng.uniform(-0.8, 0.4)
                width_diff = rng.uniform(0.3, 3.0)
                log_ratio = rng.uniform(0.3, 2.0)
                corr = rng.uniform(4.0, 35.0)
            else:
                transverse = rng.uniform(3.0, 8.0)
                cosine = rng.uniform(0.45, 0.9)
                width_diff = rng.uniform(0.0, 1.2)
                log_ratio = rng.uniform(0.0, 0.6)
                corr = rng.uniform(8.0, 60.0)
            negative_case_id = f"{split}_neg_{idx:05d}_{kind}"
            negative = {
                    "case_id": negative_case_id,
                    "split": split,
                    "label": 0,
                    "hard_negative": kind == "hard",
                    "gap_um": max(0.5, float(pos["gap_um"]) + rng.normal(0, 1.0)),
                    "transverse_um": transverse,
                    "orientation_cosine": cosine,
                    "width_t_diff_um": width_diff,
                    "log_peak_ratio": log_ratio,
                    "endpoint_corr": corr,
                }
            negatives.append(negative)
            left_support = float(rng.uniform(4.0, 14.0))
            right_support = float(rng.uniform(4.0, 14.0))
            gap_value = negative["gap_um"]
            negative_paths.append(
                {
                    "case_id": negative_case_id,
                    "split": split,
                    "hard_negative": kind == "hard",
                    "latent_path_length_um": left_support + right_support + gap_value,
                    "observed_support_um": left_support + right_support,
                    "visible_coverage_fraction": (left_support + right_support)
                    / max(left_support + right_support + gap_value, 1e-9),
                    "gap_count": 1,
                    "max_gap_um": gap_value,
                    "strong_seed_count": int(
                        rng.integers(1, 6) if kind == "hard" else rng.integers(0, 3)
                    ),
                    "gap_posterior": 0.0,
                }
            )
    edges.extend(negatives)
    write_csv(outdir / "truth_tracks.csv", truth_tracks)
    write_csv(outdir / "truth_gaps.csv", truth_gaps)
    write_csv(outdir / "edge_training_data.csv", edges)
    write_csv(outdir / "negative_path_cases.csv", negative_paths)
    manifest = {
        "phase": 3,
        "random_seed": seed,
        "anchor_count": len(anchors),
        "train_anchor_ids": sorted(train_ids),
        "test_anchor_ids": sorted(test_ids),
        "positive_edge_examples": len(positive_edges),
        "negative_edge_examples": len(negatives),
        "negative_path_cases": len(negative_paths),
        "truth_track_cases": len(truth_tracks),
        "truth_gap_rows": len(truth_gaps),
        "gap_grid_um": gap_grid,
        "notes": "Dropouts are synthetic technical simulations, not biological sensitivity labels.",
    }
    (outdir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
