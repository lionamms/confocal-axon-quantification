# Changelog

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
