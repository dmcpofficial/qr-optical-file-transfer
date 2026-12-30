# Changelog

All notable changes to **QR Optical File Transfer** are documented here.

## [0.1.0-wip] - 2026-12-30
### Added
- Unit tests for BFS cascading `FountainSolver` and `xor_bytes` (`tests/test_fountain.py`).
- GitHub Actions Python 3.11–3.12 CI workflow with `libzbar0`, custom SVG banner, and WIP roadmap docs.

### Fixed
- Critical `NameError: name 'pyzbar' is not defined` in `receiver.py`.
- Cascading degree-1 overwrite bug in `FountainSolver` (`receiver.py` & `receiver.html`).
- Camera `stream` variable shadowing and `Math.max` XOR null-padding mismatch in `receiver.html`.
- Per-frame DOM/canvas GC churn in `index.html` and blocking shutdown in `FrameGrabber.read()`.
