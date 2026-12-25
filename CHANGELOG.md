# Changelog

## v2.1.1 — 2026-12-24 (Batch 2 checklist)

- Re-rendered Figures 1-2 at 300 dpi and inspected legends and callouts; they were readable and not clipped, and plotted values were unchanged. Added REPRODUCIBILITY.md, LICENSE-CC-BY-4.0.txt, and a README Scope & Limitations box.


## Coupled Electro-Thermal NI Quench ODE Remediation — 2026-12-24

- **Replaced prescribed hot-spot exponential with a genuine coupled thermal-electromagnetic ODE solver** (`scipy.integrate.solve_ivp`, Radau) in `src/solver.py`:
  - Implemented real NIST cryogenic OFHC copper electrical resistivity $\rho_{\mathrm{Cu}}(T, B)$ with Kohler magnetoresistance (Matula 1979; NIST Monograph 177) and composite volumetric heat capacity $C_{\mathrm{eff}}(T)$ for Cu / Hastelloy C-276 / REBCO-Ag (Marquardt et al. 2000) in `src/utils.py`.
  - Derived pancake inductance $L = 11.514\text{ mH}$ (Brooks/Wheeler) and turn-to-turn radial contact resistance $R_c(\rho_{ct}) = \sum_{k=1}^{N-1} \rho_{ct}/(2\pi r_k w_t)$ directly from coil geometry so $\rho_{ct}$ actively governs $\tau_{L/R} = L/R_c$, radial bypass current $I_r(t)$, coil voltage, quench integral (MIITs), and $T_{\max}$.
  - Computed nominal compact NI pancake ($I_{\mathrm{op}} = 250\text{ A}, B_0 = 20\text{ T}, T_0 = 4.2\text{ K}, \rho_{ct} = 15\ \mu\Omega\cdot\text{cm}^2$): $T_{\max} = 178.93\text{ K}$ ($+21.08\text{ K}$ margin below $200\text{ K}$), $\tau_{L/R} = 47.74\text{ s}$, $\mathrm{MIITs} = 0.004284\ \text{MA}^2\cdot\text{s}$, $v_{\mathrm{NZ}} = 0.1786\text{ m/s}$.
  - Demonstrated physical threshold behavior: $\rho_{ct} = 45\ \mu\Omega\cdot\text{cm}^2$ reaches $253.44\text{ K}$ ($> 200\text{ K}$), insulated operation with $R_{\mathrm{dump}} = 50\text{ m}\Omega$ reaches $373.08\text{ K}$, and the fusion-scale SPARC TFMC open-circuit quench benchmark ($31.5\text{ kA}, 20.1\text{ T}, 20\text{ K}, 110\text{ MJ}$) reaches $316.91\text{ K}$ at $30\text{ s}$ (reproducing the localized-damage finding of Hartwig et al. 2024 / Whyte et al. 2024 / Korsun et al. 2025).
- **Removed unused Spacetime Algebra (`sta_multivector_rotor`) code and rhetoric** across `src/utils.py`, `src/solver.py`, `src/__init__.py`, `README.md`, and `scripts/build_docs.py`.
- **Rebuilt `scripts/generate_figures.py`** so every curve in Figures 1 and 2 is computed live from `QuenchProtectionSolver` (zero hard-coded curves), preserving byte-identical deterministic SVG generation.
- **Expanded verification suite to 29/29 passing tests** (`tests/test_rebco.py`, `tests/test_peer_benchmarks.py`, `tests/test_shared_constants.py`, `tests/test_solver_figure_decoupling.py`), including Hahn (2011) sudden-discharge analytical validation and adiabatic MIITs energy-balance consistency.

## Peer-Reviewed Benchmark Fixtures — 2026-12-24

- Added `data/peer_benchmarks.json` with published reference values transcribed from primary sources (Barth, Mondonico & Senatore 2015 irreversible tensile strain limits at 4.2 K, 19 T; Hartwig et al. 2024 SPARC TFMC; Whyte et al. 2024; Korsun et al. 2025; Hahn et al. 2011; Lacroix et al. 2022 NZPV; van der Laan et al. 2010), each with DOI/URL and source location.
- Added `tests/test_peer_benchmarks.py` (10 tests). They confirm the +0.35 % tensile edge of the strain window lies below the lowest published irreversible tensile limit (0.45 %), and they record audited discrepancies: the solver hot-spot trajectory does not depend on rho_ct, rises monotonically toward 200 K (199.75 K at 10 s), so the reported 185.0 K is an intermediate value near t = 3.85 s rather than a peak; and no NZPV is computed.
- README test badge updated to 22/22.

## Repository Metadata Polish - 2026-12-24

- Added live GitHub Actions CI badge to `README.md`.
- Synchronized `CITATION.cff` (author Jacob James Rasmussen, ORCID 0009-0009-7084-6523).
- Added `.zenodo.json` deposition metadata (used by Zenodo for any future archived release).

## Deterministic SVG Output — 2026-12-24 (Final Compliance Cleanup)

- **`scripts/generate_figures.py`**: set `matplotlib.rcParams['svg.hashsalt'] = 'paper-II-rebco-magnet-protection'` so Matplotlib's internal SVG element IDs are stable across runs, and passed `metadata={"Date": None, "Creator": None}` to every `.svg` `savefig(...)` call so the generation timestamp and Matplotlib creator string are omitted.
- Regenerated the 2 committed `figures/*_vector.svg` file(s). Two consecutive runs produce byte-identical SVGs (identical SHA-256). Compared with the previous committed SVGs, the drawing content is unchanged after normalizing the Matplotlib timestamp/creator metadata and internal element IDs.
- **`data/raw_simulation_data.csv`** refreshed with `python -m src.solver` to the current solver output (14 of 4,509 numeric cells changed; maximum relative difference 2.28e-15, i.e. last-digit floating-point rounding only). A second solver run leaves the working tree unchanged.
- No solver, physics, or numerical result was changed.

## Figure-Source Decoupling — 2026-12-24

### Changed
- **`src/solver.py` no longer writes figures by default.** Previously, running `python src/solver.py` / `python -m src.solver` (including the CI "Run solver verification" step) silently overwrote the committed `figures/*_vector.svg` with legacy solver-side plots of different dimensions and styling. The default solver run now only computes and writes the `data/` CSV/JSON outputs; its numerical results are unchanged.
- The legacy solver-side plotting code is retained but opt-in only: `python -m src.solver --write-figures [--figure-dir DIR]` writes diagnostic plots to a scratch directory (default `scratch/solver_figures/`, now git-ignored) and refuses to write into the committed `figures/` directory.
- **`scripts/generate_figures.py` is the single deterministic builder of the committed `figures/*_vector.svg`** (it uses the same verified physics functions in `src/utils.py` as the solver).

### Added
- **`tests/test_solver_figure_decoupling.py`**: runs `python -m src.solver` and `python src/solver.py` and asserts every committed `figures/*.svg` is byte-for-byte unchanged; also checks that `--figure-dir figures/` is refused and that opt-in diagnostic plots go only to the scratch directory.

## Compliance Pass — 2026-12-24 (GitHub Repository Compliance Checklist)

### Added
- **Scope & Status banner** near the top of `README.md` (tier classification, explicit 0D/1D screening vs. 3D FEM/CFD/MHD validity boundary, MIT code vs. CC BY 4.0 prose/figures licensing note).
- **`pyproject.toml`** (setuptools, `requires-python = ">=3.10"`, CI baseline Python 3.12, `src` package) so `pip install -e .` works without `PYTHONPATH` hacks.
- **`.gitignore`** ignoring `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.venv/`, packaging artifacts, and locally generated `docs/*.pdf` and `figures/*_300dpi.png` (rebuilt via `scripts/build_docs.py` / `scripts/generate_figures.py`; distributed through release archives).
- **`src/constants_loader.py`** and **`tests/test_shared_constants.py`**: load `data/shared_physical_constants.json`, validate schema `v2.1.0`, required SI keys/units and unit conversions, confirm the file is byte-identical to the canonical mirror (SHA-256 `2e3ad1a0…aec`), and assert this repository's solver parameters match the shared reference. Implemented design-point values (ARC-class `a = 1.10 m`) are kept explicitly separate from literature reference values (published ARC `a = 1.13 m`). No solver output was changed.

### Changed
- **CI** (`.github/workflows/python-test.yml`): `actions/checkout@v4`, `actions/setup-python@v5` (`"3.12"`), `pip install -r requirements.txt` + `pip install -e . --no-deps`, shared-constants JSON schema check, `python -m src.constants_loader`, solver run, and `python -m pytest -v`.
- **README**: reproduction commands use `python -m pytest -v`; test count updated from 3/3 to 8/8 (adds 5 shared-constants compliance tests); added Artifact Policy & Licensing section.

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
