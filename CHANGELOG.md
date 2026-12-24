# Changelog

## v2.0.0 — 2026-12-23 (Lab-Standard Publication Figures, Typeset PDFs & README Upgrade)

### Upgraded
- Added reproducible `scripts/generate_figures.py` generating 300-DPI PNG and crisp vector SVG publication figures directly from the fixed solvers.
- Rebuilt all `docs/*.pdf` manuscripts and technical artifacts via WeasyPrint with journal-grade typesetting, formatted equations, verified benchmark tables, embedded figures, physical discussions, and peer-reviewed DOIs (exported in release archive).
- Upgraded `README.md` to national-lab standard with badges, governing equations, verified benchmark tables, embedded vector figure previews, and exact reproduction commands.

## v1.1.0 — 2026-12-23 (SI Unit Comment Correction & Unit Tests)

### Fixed
- **Contact Resistivity SI Unit Comment:** Fixed the 100x unit comment typo in `src/utils.py` (`15 uOhm*cm^2 = 1.5e-9 Ohm*m^2`, previously mis-commented as `1.5e-11 Ohm*m^2`). The numerical expression `15.0 * 1e-6 * 1e-4` already evaluated to `1.5e-9`.

### Added
- Unit test suite `tests/test_rebco.py` verifying SI unit conversion, REBCO strain scaling, and quench hotspot bound ($T_{\max} \le 200\text{ K}$).
