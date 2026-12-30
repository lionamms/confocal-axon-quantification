#!/usr/bin/env python3
"""Evaluate cross-device robustness invariants without treating counts as ground truth."""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from pathlib import Path


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    result = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            result[order[k]] = avg
        i = j + 1
    return result


def pearson(x: list[float], y: list[float]) -> float:
    mx, my = statistics.mean(x), statistics.mean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = math.sqrt(
        sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)
    )
    return 0.0 if den == 0 else num / den


def spearman(x: list[float], y: list[float]) -> float:
    return pearson(ranks(x), ranks(y))


def read_funnel(results_dir: Path, dataset: str) -> list[dict[str, str]]:
    per_dataset = results_dir / f"{dataset}_candidate_funnel.csv"
    if per_dataset.exists():
        return read_csv(per_dataset)
    combined = results_dir / "candidate_funnel.csv"
    if combined.exists():
        rows = read_csv(combined)
        if rows and "dataset" in rows[0]:
            return [row for row in rows if row["dataset"] == dataset]
    raise FileNotFoundError(
        f"Missing funnel table for {dataset}: {per_dataset.name} or dataset-tagged candidate_funnel.csv"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, required=True)
    parser.add_argument("--output-prefix", type=Path)
    parser.add_argument("--min-trend-pass-fraction", type=float, default=0.8)
    parser.add_argument("--min-directional-pass-fraction", type=float, default=0.8)
    parser.add_argument("--min-curve-reliable-fraction", type=float, default=0.6)
    parser.add_argument(
        "--expected-trend",
        choices=["negative", "positive"],
        default="negative",
    )
    args = parser.parse_args()

    results_dir = args.results_dir
    prefix = args.output_prefix or (results_dir / "robustness_evaluation")
    prefix.parent.mkdir(parents=True, exist_ok=True)
    counts = read_csv(results_dir / "axon_counts_3d.csv")
    long_rows = read_csv(results_dir / "deblending_sensitivity_long.csv")
    datasets = sorted({row["dataset"] for row in counts})
    configs = sorted(
        {
            row["config"]
            for row in long_rows
            if row["config"] != "weak_only_no_strong"
        }
    )
    evaluation: list[dict[str, object]] = []

    # 1. Relative within-dataset arc-length trend.
    for dataset in datasets:
        supported = 0
        rhos: list[float] = []
        for config in configs:
            rows = sorted(
                (
                    row
                    for row in long_rows
                    if row["dataset"] == dataset and row["config"] == config
                ),
                key=lambda row: float(row["distance_um"]),
            )
            if len(rows) < 4:
                continue
            distances = [float(row["distance_um"]) for row in rows]
            accepted = [int(float(row["accepted_total"])) for row in rows]
            rho = spearman(distances, accepted)
            rhos.append(rho)
            split = max(1, len(accepted) // 2)
            early = statistics.median(accepted[:split])
            late = statistics.median(accepted[split:])
            if args.expected_trend == "negative":
                supported += int(rho <= -0.5 and late < early)
            else:
                supported += int(rho >= 0.5 and late > early)
        fraction = supported / max(1, len(rhos))
        if fraction >= args.min_trend_pass_fraction:
            status = "pass"
        elif fraction >= 0.5:
            status = "partial"
        else:
            status = "fail"
        evaluation.append(
            {
                "challenge": "relative_arc_length_trend",
                "dataset": dataset,
                "status": status,
                "value": fraction,
                "evidence": (
                    f"{supported}/{len(rhos)} configs satisfy expected trend; "
                    f"median rho={statistics.median(rhos) if rhos else 'NA'}"
                ),
            }
        )

    # 2. Funnel additivity.
    terminal_columns = [
        "rejected_boundary_or_invalid_support",
        "rejected_no_qualified_3d_component",
        "ambiguous_count",
        "short_track_strong_count",
        "short_track_weak_count",
        "rejected_no_strong_seed_count",
        "rejected_other_count",
        "accepted_strong_target_count",
        "accepted_weak_hysteresis_recovered_count",
    ]
    for dataset in datasets:
        rows = read_funnel(results_dir, dataset)
        terminal_ok = all(
            sum(int(float(row[col])) for col in terminal_columns)
            == int(float(row["candidate_total"]))
            for row in rows
        )
        accepted_ok = all(
            int(float(row["accepted_strong_target_count"]))
            + int(float(row["accepted_weak_hysteresis_recovered_count"]))
            == int(float(row["accepted_total"]))
            for row in rows
        )
        evaluation.append(
            {
                "challenge": "candidate_funnel_additivity",
                "dataset": dataset,
                "status": "pass" if terminal_ok and accepted_ok else "fail",
                "value": float(terminal_ok and accepted_ok),
                "evidence": (
                    f"terminal_sum_ok={terminal_ok}; accepted_sum_ok={accepted_ok}; "
                    f"{len(rows)} distances checked"
                ),
            }
        )

    # 3. Expected monotonic direction of standard deblending parameters.
    expected_pairs = [
        ("tweak_low", "base", "ge"),
        ("tweak_high", "base", "le"),
        ("tstrong_high", "base", "le"),
        ("length_low", "base", "ge"),
        ("length_high", "base", "le"),
        ("minsep_high", "minsep_low", "le"),
        ("link_high", "link_low", "ge"),
        ("gap_high", "gap_low", "ge"),
    ]
    for dataset in datasets:
        lookup = {
            (row["config"], float(row["distance_um"])): int(
                float(row["accepted_total"])
            )
            for row in long_rows
            if row["dataset"] == dataset
        }
        passed = total = 0
        missing_pairs: list[str] = []
        for left, right, relation in expected_pairs:
            pair_tests = []
            for distance in sorted({d for cfg, d in lookup if cfg == left}):
                if (right, distance) not in lookup:
                    continue
                a = lookup[(left, distance)]
                b = lookup[(right, distance)]
                ok = a >= b if relation == "ge" else a <= b
                pair_tests.append(ok)
                passed += int(ok)
                total += 1
            if not pair_tests:
                missing_pairs.append(f"{left}/{right}")
        fraction = passed / max(1, total)
        if fraction >= args.min_directional_pass_fraction:
            status = "pass"
        elif fraction >= 0.6:
            status = "partial"
        else:
            status = "fail"
        evidence = f"{passed}/{total} expected inequalities"
        if missing_pairs:
            evidence += f"; missing={','.join(missing_pairs)}"
        evaluation.append(
            {
                "challenge": "deblending_directional_response",
                "dataset": dataset,
                "status": status,
                "value": fraction,
                "evidence": evidence,
            }
        )
        weak_only = [
            int(float(row["accepted_total"]))
            for row in long_rows
            if row["dataset"] == dataset and row["config"] == "weak_only_no_strong"
        ]
        if not weak_only:
            weak_status = "not_evaluated"
            weak_evidence = "weak_only_no_strong configuration missing"
        else:
            weak_status = "pass" if max(weak_only) == 0 else "fail"
            weak_evidence = f"max accepted without strong seeds={max(weak_only)}"
        evaluation.append(
            {
                "challenge": "no_unconstrained_weak_entries",
                "dataset": dataset,
                "status": weak_status,
                "value": float(max(weak_only) == 0) if weak_only else None,
                "evidence": weak_evidence,
            }
        )

    # 4. Per-distance reliability and curve-level usability.
    for dataset in datasets:
        rows = [row for row in counts if row["dataset"] == dataset]
        reliable = [row for row in rows if row["status"] == "reliable"]
        approximate = [row for row in rows if row["status"] != "reliable"]
        reliable_widths = [
            int(float(row["count_high"])) - int(float(row["count_low"]))
            for row in reliable
        ]
        rel_envelope = [
            (
                int(float(row["count_high"])) - int(float(row["count_low"]))
            )
            / max(1, int(float(row["count_base"])))
            for row in approximate
        ]
        consistency = (
            (all(width == 0 for width in reliable_widths) if reliable else True)
            and (not rel_envelope or statistics.median(rel_envelope) > 0.5)
        )
        evaluation.append(
            {
                "challenge": "reliability_envelope_consistency",
                "dataset": dataset,
                "status": "pass" if consistency else "partial",
                "value": float(consistency),
                "evidence": (
                    f"reliable={len(reliable)}; approximate={len(approximate)}; "
                    f"median_approx_relative_width="
                    f"{statistics.median(rel_envelope) if rel_envelope else 'NA'}"
                ),
            }
        )
        reliable_fraction = len(reliable) / max(1, len(rows))
        curve_status = (
            "pass"
            if reliable_fraction >= args.min_curve_reliable_fraction
            else "flagged"
        )
        evaluation.append(
            {
                "challenge": "curve_level_usability",
                "dataset": dataset,
                "status": curve_status,
                "value": reliable_fraction,
                "evidence": (
                    f"{len(reliable)}/{len(rows)} distances reliable; "
                    f"required fraction={args.min_curve_reliable_fraction}"
                ),
            }
        )

    csv_path = prefix.with_suffix(".csv")
    json_path = prefix.with_suffix(".json")
    md_path = prefix.with_suffix(".md")
    fieldnames = ["challenge", "dataset", "status", "value", "evidence"]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(evaluation)
    payload = {
        "role": "cross_device_robustness_challenge_not_ground_truth",
        "thresholds": {
            "min_trend_pass_fraction": args.min_trend_pass_fraction,
            "min_directional_pass_fraction": args.min_directional_pass_fraction,
            "min_curve_reliable_fraction": args.min_curve_reliable_fraction,
            "expected_trend": args.expected_trend,
        },
        "evaluation": evaluation,
    }
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        "# Cross-device robustness challenge evaluation",
        "",
        "This challenge tests self-consistency and failure-mode detection. "
        "It is not absolute-count accuracy validation.",
        "",
        "| challenge | dataset | status | evidence |",
        "|---|---|---|---|",
    ]
    for row in evaluation:
        lines.append(
            f"| {row['challenge']} | {row['dataset']} | "
            f"{row['status']} | {row['evidence']} |"
        )
    lines.extend(
        [
            "",
            "A failed or flagged dataset is a valid challenge outcome when its "
            "instability is correctly identified. Cross-device absolute counts "
            "require independent fluorescence comparability evidence.",
        ]
    )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {csv_path}")
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")


if __name__ == "__main__":
    main()
