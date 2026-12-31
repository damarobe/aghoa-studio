# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [1.0.1] - 2026-12-31

### Added
- Tutorial, method description, and installation, replication and API pages
- `requirements-core.txt` for an installation without PyTorch
- `tests/smoke.py` for the API and `tests/ui.py` for the pages
- `scripts/make_figures.py`, which draws the figures of the documentation

### Fixed
- The formula field on the Simulate page stayed hidden after choosing "Your own formula".
- The 3D map changed its height when the status line needed two lines.

## [1.0.0] - 2026-12-31

### Added
- Simulate, Theory, Race, Study and Neural lab pages
- Python engine with eleven optimizers and the CEC 2017 functions
- Optional C++ engine that repeats the stored runs
