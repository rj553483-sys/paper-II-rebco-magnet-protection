# Changelog

## v1.1.0 — 2026-12-23 (SI Unit Comment Correction & Unit Tests)

### Fixed
- **Contact Resistivity SI Unit Comment:** Fixed the 100x unit comment typo in `src/utils.py` (`15 uOhm*cm^2 = 1.5e-9 Ohm*m^2`, previously mis-commented as `1.5e-11 Ohm*m^2`). The numerical expression `15.0 * 1e-6 * 1e-4` already evaluated to `1.5e-9`.

### Added
- Unit test suite `tests/test_rebco.py` verifying SI unit conversion, REBCO strain scaling, and quench hotspot bound ($T_{\max} \le 200\text{ K}$).
