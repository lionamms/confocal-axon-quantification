# Changelog

## [1.9.0] - 2026-12-30

### Added

- Explicit injury-origin plane role: `counted_direct`, `excluded_localization_only`, or `not_assessable`.
- `excluded_localization_only` policy that preserves `s_injury` while consistently removing `0 µm` from formal counts, funnels, envelopes, sums, curves, and formal QC aggregates.
- Requirement that `analysis_summary.md` directly embed key process figures with a synchronized `figure_manifest.csv/.json`.
- DeepSeek/reporting compatibility guidance for embedded evidence and consistent counting policy.

### Changed

- Updated the core skill contract, analysis protocol, QC/reporting reference, bilingual README, and DeepSeek prompt pack for v1.9.0.
- Clarified that an excluded injury-origin plane is a scope rule, not a zero count or a generic rejected candidate.

## [1.8.0] - 2026-12-30

### Added

- Faithful streaming CZI/mosaic interface with per-Z dtype/min/max/hash audit and no implicit integer downcast.
- Latent-continuity workflow separating observed segments, inferred bridged crossings, ambiguous bridges, and low-coverage candidates.
- Synthetic dropout benchmark and v2 validation tools for latent tracks and funnel invariants.
- Synchronized v1.8.0 DeepSeek/general-harness prompt pack.

### Changed

- Direct observed crossings are never mixed with long-gap inferred crossings without an explicit length-tier contract.
- Empirical gap models must be identifiable; otherwise `gap_model_not_identifiable` is reported.
- Updated bilingual README, DeepSeek instructions, citation metadata, and skill version.

## [1.7.1] - 2026-12-30

### Added

- Cross-device robustness-challenge protocol and `scripts/robustness_eval.py` for relative arc-length trends, funnel additivity, directional deblending response, strong-seed constraints, reliability/envelope consistency, and curve-level usability.
- Curve-level `curve_status` criteria in addition to per-distance reliability.
- Exact target-section tissue evidence requirements, boundary-contact reporting, and out-of-tissue candidate leakage QC.
- Separate provenance for downsampled geometry grids, final 3D detection grids, uncertainty, and local refinement.
- Series semantics for raw/deconvolved/merged/tile/thumbnail/duplicate content and streaming strategy for large volumes.
- Synchronized v1.7.1 DeepSeek/general-harness prompt with Appendices A-G.

### Changed

- Robustness-challenge success is explicitly separated from absolute-count accuracy validation.
- Fluorescence intensity/count comparability is treated generically across samples and instruments without requiring unvalidated normalisation.
- Acquisition date is not a general required variable; time and exposure history are recorded only for time series, repeated scans of the same field, photobleaching studies, or explicit user requests.
- Updated the bilingual README and method references for v1.7.1.

## [1.6.1] - 2026-12-24

### Added

- Coordinate-invariance regression script for automatic proximal-to-distal direction under rotations, mirrors, transpose, intensity scaling, and resampling.
- Explicit separation of local centerline tangent, global proximal-to-distal direction, and injury-to-distal unit direction.
- Per-evidence direction scores, weighted direction score, supporting-evidence count, and `direction_ambiguous` downgrade behavior.

### Changed

- Automatic direction no longer relies on a single intensity drop or fixed screen orientation.
- Direction requires at least three corroborating end-to-end evidence classes before committing a sign.
- Symmetric weak-evidence cases retain both directions and cannot enter automatic quantification.

## [1.6.0] - 2026-12-24

### Added

- `scripts/auto_injury.py` for marker-free automatic centerline, direction, and injury-origin inference from an unannotated grayscale MIP.
- Automatic saturation-plateau detection and confidence/uncertainty fields.
- Marker-free runtime mode; yellow-proximal, blue-distal, and red-line annotations are used only for calibration and evaluation.

### Changed

- Extended `references/injury-origin.md`, analysis protocol, and QC schema with automatic injury-origin states and outputs.
- Clarified that MIP analysis is geometric evidence only and final crossings still require the calibrated 3D volume.

## [1.5.0] - 2026-12-24

### Added

- `scripts/injury_annotation.py` with red-line detection/mapping, yellow-proximal and blue-distal anchor detection, and physical centerline intersection.
- `references/injury-origin.md` describing manual annotation, direction anchoring, uncertainty, and annotation-bounded gradient refinement.

### Changed

- Manual annotations are geometric evidence only and never substitute for quantitative fluorescence intensity.
- Gradient refinement may override a manual injury estimate only inside its declared uncertainty interval.

## [1.4.1] - 2026-12-24

### Fixed

- Real-file compatibility for `readlif 0.6.6`, `nd2 0.12.1`, and `aicspylibczi 4.0.1`.
- LIF series dimensions, mosaic exposure, scale ordering/sign, and final-merged series recommendation.
- ND2 `VoxelSize(x,y,z)` named attributes, axis parsing, and array extraction.
- CZI `get_dims_shape()` support and SI-metre XML scaling conversion.
- Explicit calibration basis and safer unverified/missing calibration states.

## [1.4.0] - 2026-12-24

### Added

- Mutually exclusive `terminal_status` for every target candidate and additive candidate-funnel invariants.
- Machine-readable calibration status, source hashes, backend versions, source axes, normalized crop indices, and quantification-readiness flags.
- Pre-registered reliability policy, support-domain denominator, and explicit missing-support `null/NA` handling.

### Changed

- Separated 3D segmentation thresholds `T_low/T_high` from target-section trajectory thresholds `T_weak/T_strong`.
- Hardened axis normalization, output-path protection, vendor-unit handling, and explicit invalid-mask filtering.

## [1.3.0] - 2026-12-22

### Added

- Executable `scripts/confocal_io.py` with `inspect` and `extract` commands.
- Direct LSM/TIFF/BigTIFF/OME-TIFF metadata inspection and calibrated ZYX extraction.
- Optional adapters for CZI, LIF, ND2, OIF/OIB, BioIO, and AICSImageIO readers.
- Standard metadata manifest with series axes, shape, dtype, channels, voxel sizes, recommendations, warnings, and reader attempts.
- Memory-guarded extraction to calibrated `(Z,Y,X)` `.npy` plus metadata sidecar.

### Changed

- Expanded the data-and-formats reference with backend installation guidance and manifest schema.
- Updated skill instructions to begin format inspection with the executable tool when available.
- Updated package metadata to `1.3.0`.

The quantitative counting logic is unchanged from `v1.2.0`.

## [1.2.0] - 2026-12-22

### Added

- Target-section peak and ridge deblending with physical-scale non-maximum suppression and saddle prominence.
- Strong-seed and weak-extension longitudinal tracking for target crossings.
- Candidate funnel distinguishing accepted strong targets, hysteresis-recovered weak targets, short-track candidates, missing seeds, missing 3D labels, boundary rejection, and ambiguous cases.
- Apparent physical width recording and thickness-bias audit stratified by width or peak intensity.
- Dedicated `deblending-and-audit.md` reference and updated DeepSeek single-file prompt.

### Changed

- Updated the core skill, algorithm specification, quality-control schema, and reporting requirements.
- Made apparent width and thickness audit metrics explicit; they remain QC evidence and are not standalone counting thresholds.
- Updated package metadata to `1.2.0`.

This release changes the method for dense or touching axon regions while preserving the 3D-signal-first and physical-scale requirements.

## [1.1.0] - 2026-12-22

### Added

- DeepSeek-compatible single-file system prompt that expands the skill and all references.
- DeepSeek installation guide and release package layout.
- Dual-format repository documentation for Codex and DeepSeek harnesses.

### Changed

- Updated package metadata to `1.1.0`.

The quantitative method and counting rules are unchanged from `1.0.1`.

## [1.0.1] - 2026-12-22

### Added

- Public repository README with installation and usage instructions.
- MIT license, citation metadata, changelog, and data-safe `.gitignore`.

### Changed

- Removed a local Windows absolute path from the public method review.
- Updated package metadata to `1.0.1`.

The quantitative method and counting rules are unchanged from `1.0.0`.

## [1.0.0] - 2026-12-22

### Added

- Initial reusable `confocal-axon-quantification` skill.
- Detailed geometry, segmentation, counting, quality-control, and reporting references.
- Method review documenting logical corrections and structural improvements.
