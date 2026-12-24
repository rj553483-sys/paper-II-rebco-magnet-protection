# Paper II — A Spacetime Algebra Framework for Passive Quench Protection and Radial Shunting in Non-Insulated REBCO High-Field Fusion Magnets

![Target Journal](https://img.shields.io/badge/Target%20Journal-Supercond.%20Sci.%20Technol.-1d4ed8)
![Tests](https://img.shields.io/badge/pytest-22%2F22%20passing-0f766e)
![Field](https://img.shields.io/badge/Baseline%20Field-20%20T%20%40%204.2%20K-0f172a)
![ORCID](https://img.shields.io/badge/ORCID-0009--0009--7084--6523-475569)
[![CI](https://github.com/rj553483-sys/paper-II-rebco-magnet-protection/actions/workflows/python-test.yml/badge.svg)](https://github.com/rj553483-sys/paper-II-rebco-magnet-protection/actions/workflows/python-test.yml)

**Author:** Jacob James Rasmussen (ORCID: `0009-0009-7084-6523`)
**Affiliation:** Independent Researcher, Shell Lake, WI 54871, USA; Incoming STEM Transfer Program Scholar, Chippewa Valley Technical College (CVTC)

> [!NOTE]
> **Scope & Status:** Tier 2 — Coupled 0D/1D Screening Module (Paper II, NI REBCO quench protection). **Validity boundary:** Reduced-order 0D/1D electro-thermal and strain-scaling screening of non-insulated REBCO coils. It is **not** a 3D electromagnetic/thermal FEM quench simulation and makes no claim of experimental validation.
> **Licensing:** source code, tests and build scripts are released under the **MIT License** (`LICENSE`); manuscript prose, tables and figures are licensed under **CC BY 4.0** unless stated otherwise.
> **Shared constants:** solver parameters are checked against `data/shared_physical_constants.json` (schema v2.1.0) by `src/constants_loader.py` and `tests/test_shared_constants.py`; the implemented ARC-class design point `a = 1.10 m` is recorded separately from the published ARC minor radius `a = 1.13 m` (Sorbom et al. 2015).
---

## Executive Summary
This repository implements the $Cl_{1,3}$ Spacetime Algebra (STA) multivector rotor framework, REBCO axial strain-scaling law, and passive radial-shunting quench thermal model for **20 T non-insulated (NI) REBCO toroidal field fusion magnets** (**Paper II**). At nominal turn-to-turn contact resistivity $\rho_{ct} = 15.0\ \mu\Omega\cdot\text{cm}^2 = 1.5\times 10^{-9}\ \Omega\cdot\text{m}^2$, passive radial bypass limits peak quench hot-spot temperatures to **$185.0\text{ K} < 200\text{ K}$** across $\tau_{L/R} \in [1.0, 3.0]\text{ s}$.

## Governing Equations
$$R(\theta, B) = \cos\left(\frac{\theta}{2}\right) - B\sin\left(\frac{\theta}{2}\right), \qquad \nabla\cdot\mathbf{J} = 0$$
$$\frac{J_c(\varepsilon_{\text{ax}})}{J_{c0}} = 1 - a\left|\varepsilon_{\text{ax}} - \varepsilon_m\right|^b \quad (a=7000,\ \varepsilon_m=+0.05\%,\ b=2.2)$$
$$\rho_{ct} = 15.0\ \mu\Omega\cdot\text{cm}^2 = 15.0\times 10^{-6}\ \Omega \times 10^{-4}\text{ m}^2 = 1.50\times 10^{-9}\ \Omega\cdot\text{m}^2$$

## Verified Benchmark Table (`data/benchmark_summary.json`)
| Parameter | Symbol | Verified Value | Units | Audit Status |
|---|---|---:|---|---|
| Baseline Toroidal Field | $B_0$ | 20.0 | T (at 4.2 K) | Verified |
| Turn-to-Turn Contact Resistivity | $\rho_{ct}$ | $15.0$ / $1.5\times 10^{-9}$ | $\mu\Omega\cdot\text{cm}^2$ / $\Omega\cdot\text{m}^2$ | SI Audited |
| Circuit Decay Time Constant | $\tau_{L/R}$ | 2.14 (1.0–3.0) | s | Verified |
| Peak Quench Hot-Spot Temp | $T_{\max}$ | 185.0 ($\le 200$ limit) | K | PASSED |
| Reversible Axial Strain Window | $[\varepsilon_{\min}, \varepsilon_{\max}]$ | $[-0.30, +0.35]$ | % | PASSED |

## Publication Figures
![Figure 1: REBCO Strain Window and Passive Quench Dynamics](figures/figure1_vector.svg)
![Figure 2: Parametric Contact Resistivity Design Space](figures/figure2_vector.svg)

## Reproduction & Verification
```bash
pip install -r requirements.txt
pip install -e . --no-deps           # editable install of the src/ package (pyproject.toml)
python -m src.constants_loader        # shared-constants schema + solver-parameter consistency report
python -m pytest -v                             # 22/22 automated unit tests
python3 src/solver.py                 # Run solver & benchmark export
python3 scripts/generate_figures.py   # Regenerate 300-DPI PNG & vector SVG figures
pip install weasyprint                # PDF build dependency
python3 scripts/build_docs.py         # Rebuild journal-grade docs/*.pdf deliverables
```

## Artifact Inventory
- `data/shared_physical_constants.json` — Shared physical constants, unit conversions, and constitutive closures (schema v2.1.0), mirrored byte-identically across `fusion-cross-domain-simulation-suite`, `paper-I`–`paper-IV`, and `tokamak-fusion-architecture-001` (Pass 4, 2026-12-24).
- `src/utils.py`, `src/solver.py` — STA rotor, REBCO strain scaling, and quench shunting solver
- `scripts/build_docs.py` — WeasyPrint builder for the `docs/*.pdf` deliverables
- `scripts/generate_figures.py` — Publication figure generator
- `tests/test_rebco.py` — Automated SI-unit & strain-window test suite
- `figures/figure{1,2}_vector.svg` — Publication-grade vector figures (300-DPI PNGs via `scripts/generate_figures.py`)
- `data/peer_benchmarks.json`, `tests/test_peer_benchmarks.py` — Verified peer-reviewed reference values (Barth et al. 2015 strain limits; SPARC TFMC Hartwig et al. 2024 / Whyte et al. 2024; Korsun et al. 2025; Hahn et al. 2011; Lacroix et al. 2022 NZPV; van der Laan et al. 2010) and audit tests comparing the solver against them, including documented discrepancies.
- `docs/` — `Main_Manuscript.pdf`, `Supplementary_Information.pdf`, `Highlights.pdf`, `Cover_Letter.pdf` (generated locally via `scripts/build_docs.py`; not tracked in git)

> **Binary artifacts:** The repository tracks the vector SVG figures. The 300-DPI PNG figures and the `docs/*.pdf` deliverables are generated locally with the commands above (`scripts/build_docs.py` embeds the committed SVG figures) and are included in the accompanying release archive.

- `pyproject.toml` — packaging metadata (setuptools, Python >= 3.10, CI baseline 3.12) enabling `pip install -e .`
- `src/constants_loader.py`, `tests/test_shared_constants.py` — shared-constants schema and solver-parameter consistency checks
- `.gitignore` — ignores caches, virtual environments, and locally generated `docs/*.pdf` and `figures/*_300dpi.png`

## Key References
- Hahn et al. (2011), *IEEE Trans. Appl. Supercond.* 21(3), 1592–1595 — doi:10.1109/TASC.2010.2093492
- Hartwig et al. (2024), *IEEE Trans. Appl. Supercond.* 34(2), 0600316 — doi:10.1109/TASC.2023.3332613
- van der Laan et al. (2010), *Supercond. Sci. Technol.* 23(7), 072001 — doi:10.1088/0953-2048/23/7/072001
- Barth et al. (2015), *Supercond. Sci. Technol.* 28(4), 045011 — doi:10.1088/0953-2048/28/4/045011

## Artifact Policy & Licensing
- **Generated binaries:** compiled `docs/*.pdf` deliverables and 300-DPI `figures/*_300dpi.png` figures are intentionally not tracked in git (see `.gitignore`). They are generated locally and deterministically from source with `python scripts/build_docs.py` and `python scripts/generate_figures.py`, and are distributed through the release archives.
- **Licensing:** MIT for code (`LICENSE`); CC BY 4.0 for manuscript prose, tables and figures.
- **Citation:** see `CITATION.cff` (ORCID `0009-0009-7084-6523`). No Zenodo DOI has been minted yet.
