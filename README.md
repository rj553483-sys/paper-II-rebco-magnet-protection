# Paper II — Coupled Electro-Thermal Quench Protection and Radial Shunting in Non-Insulated REBCO High-Field Magnets

## Scope & Limitations

> **(a) Claim tested:** coupled 0D/1D electro-thermal screening of non-insulated REBCO quench protection, including hot-spot temperature versus turn-to-turn contact resistivity and the axial strain window.  
> **(b) Not proven:** this is lumped-circuit / ODE screening, not a 3D electromagnetic-thermal FEM quench simulation, and it is not experimental validation; passive protection is scale-dependent.  
> **(c) Would falsify it:** measured hot-spot temperatures or dump times on the modeled coil that fall outside the ODE trajectories, or strain tests that contradict the reversible-window bounds used.  


![Target Journal](https://img.shields.io/badge/Target%20Journal-Supercond.%20Sci.%20Technol.-1d4ed8)
![Tests](https://img.shields.io/badge/pytest-29%2F29%20passing-0f766e)
![Field](https://img.shields.io/badge/Baseline%20Field-20%20T%20%40%204.2%20K-0f172a)
![ORCID](https://img.shields.io/badge/ORCID-0009--0009--7084--6523-475569)
[![CI](https://github.com/rj553483-sys/paper-II-rebco-magnet-protection/actions/workflows/python-test.yml/badge.svg)](https://github.com/rj553483-sys/paper-II-rebco-magnet-protection/actions/workflows/python-test.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25610733.svg)](https://doi.org/10.5281/zenodo.25610733)

**Author:** Jacob J. Rasmussen (ORCID: `0009-0009-7084-6523`)
**Affiliation:** Jacob J. Rasmussen — Independent Researcher, Wisconsin, USA

> [!NOTE]
> **Scope & Status:** Tier 2 — Coupled 0D/1D Electro-Thermal Screening Module (Paper II, NI REBCO quench protection). **Validity boundary:** Lumped equivalent-circuit (Hahn et al. 2011) and adiabatic/cooled hot-spot ODE screening with NIST cryogenic material properties. It is **not** a 3D electromagnetic/thermal FEM quench simulation and makes no claim of experimental validation.
> **Scale dependence:** Passive NI self-protection is **scale-dependent**. While compact coils ($E < 4\text{ kJ}$, e.g. this baseline $359.8\text{ J}$ pancake) remain below $200\text{ K}$ via radial shunting at $\rho_{ct} = 15\ \mu\Omega\cdot\text{cm}^2$, fusion-scale NI coils such as the $110\text{ MJ}$ SPARC TFMC exceed the $200\text{ K}$ ceiling in open-circuit quench and are **not** passively self-protecting (Hartwig et al. 2024; Whyte et al. 2024; Korsun et al. 2025).
> **Licensing:** source code, tests and build scripts are released under the **MIT License** (`LICENSE`); manuscript prose, tables and figures are licensed under **CC BY 4.0** unless stated otherwise.
> **Shared constants:** solver parameters are checked against `data/shared_physical_constants.json` (schema v2.1.0) by `src/constants_loader.py` and `tests/test_shared_constants.py`; the implemented ARC-class design point `a = 1.10 m` is recorded separately from the published ARC minor radius `a = 1.13 m` (Sorbom et al. 2015).

---

## Executive Summary
This repository implements a **coupled thermal-electromagnetic ODE quench solver** (`scipy.integrate.solve_ivp`) for **20 T non-insulated (NI) REBCO pancake coils** (**Paper II**), combining:
1. **Hahn (2011) NI equivalent-circuit dynamics** with geometry-derived Brooks/Wheeler pancake inductance $L$ and turn-to-turn radial contact resistance $R_c(\rho_{ct}) = \sum_{k=1}^{N-1} \rho_{ct}/(2\pi r_k w_t)$, giving $\tau_{L/R} = L/R_c$.
2. **Local turn-to-turn radial current shunting** around a normal zone ($R_{\mathrm{bypass}}(\rho_{ct}) = 2\rho_{ct}/(w_t L_{\mathrm{shunt}})$), explicitly coupling $\rho_{ct}$ to hot-spot current $I_{\mathrm{hs}}(t)$ and radial bypass current $I_r(t)$.
3. **Cryogenic hot-spot heat balance** using NIST temperature- and field-dependent OFHC copper resistivity $\rho_{\mathrm{Cu}}(T, B)$ (Matula 1979; NIST Monograph 177 Kohler magnetoresistance) and composite volumetric heat capacity $C_{\mathrm{eff}}(T)$ (Cu / Hastelloy C-276 / REBCO-Ag, Marquardt et al. 2000).
4. **REBCO axial strain-scaling window** $[-0.30\%, +0.35\%]$, verified below the lowest published irreversible tensile strain limit at $4.2\text{ K}, 19\text{ T}$ ($0.45\%$, SuperOx; Barth et al. 2015).

## Governing Equations
$$L\frac{dI_\theta}{dt} + \bigl(R_{\mathrm{ext,eff}}(\rho_{ct}) + R_{\mathrm{nz,eff}}(T, \rho_{ct})\bigr) I_\theta = 0, \qquad I_{\mathrm{hs}} = I_\theta \frac{R_{\mathrm{bypass}}(\rho_{ct})}{R_{\mathrm{bypass}}(\rho_{ct}) + R_{\mathrm{nz}}(T)}$$
$$C_{\mathrm{eff}}(T)\frac{dT}{dt} = \frac{J_{\mathrm{hs}}(t)^2 \, \rho_{\mathrm{Cu}}(T, B)}{f_{\mathrm{Cu}}} - Q_{\mathrm{cool}}(T), \qquad \mathrm{MIITs} = 10^{-6}\int_0^t I_{\mathrm{hs}}(t')^2\,dt'$$
$$v_{\mathrm{NZ}} = \frac{J_{\mathrm{op}}}{C_{\mathrm{eff}}(T_s)}\sqrt{\frac{L_0 T_s}{T_s - T_0}}, \qquad \frac{J_c(\varepsilon_{\text{ax}})}{J_{c0}} = 1 - a\left|\varepsilon_{\text{ax}} - \varepsilon_m\right|^b$$
$$\rho_{ct} = 15.0\ \mu\Omega\cdot\text{cm}^2 = 15.0\times 10^{-6}\ \Omega \times 10^{-4}\text{ m}^2 = 1.50\times 10^{-9}\ \Omega\cdot\text{m}^2$$

## Computed Benchmark Table (`data/benchmark_summary.json`)
Compact NI pancake baseline: $N = 250$ turns, $r_i = 0.05\text{ m}$, $4\text{ mm} \times 100\ \mu\text{m}$ tape, $I_{\mathrm{op}} = 250\text{ A}$, $B_0 = 20.0\text{ T}$, $T_0 = 4.2\text{ K}$, $L = 11.514\text{ mH}$ ($E = 359.8\text{ J}$).

| Case / Parameter | Computed Value | Units | vs. 200 K Limit / Notes |
|---|---:|---|---|
| Nominal NI ($\rho_{ct} = 15.0\ \mu\Omega\cdot\text{cm}^2$) — $R_c$ / $\tau_{L/R}$ | $0.2412$ / $47.74$ | $\text{m}\Omega$ / s | Geometry-derived from $\rho_{ct}$ |
| Nominal NI — Peak Hot-Spot Temp $T_{\max}$ | **178.93** | K | **SAFE** ($+21.08\text{ K}$ margin) |
| Nominal NI — Quench Integral $\mathrm{MIITs}$ | $0.004284$ | $\text{MA}^2\cdot\text{s}$ | Below $0.004686\ \text{MA}^2\cdot\text{s}$ (200 K limit) |
| Nominal NI — Peak Coil Voltage $V_{\mathrm{peak}}$ | $0.0603$ | V | Peak radial shunting $96.93\%$ |
| Nominal NI — Adiabatic NZPV $v_{\mathrm{NZ}}$ | $0.1786$ | m/s | Slow HTS propagation at 4.2 K / 20 T |
| Low Contact Resistivity ($\rho_{ct} = 5.0\ \mu\Omega\cdot\text{cm}^2$) | $T_{\max} = 121.66$ | K | **SAFE** ($\tau = 143.21\text{ s}$) |
| High Contact Resistivity ($\rho_{ct} = 45.0\ \mu\Omega\cdot\text{cm}^2$) | $T_{\max} = 253.44$ | K | **EXCEEDS 200 K** ($\tau = 15.91\text{ s}$) |
| Insulated Coil ($R_{\mathrm{dump}} = 50\text{ m}\Omega$, $\tau = 0.23\text{ s}$) | $T_{\max} = 373.08$ | K | **EXCEEDS 200 K** ($V_{\mathrm{peak}} = 12.5\text{ V}$) |
| SPARC TFMC Benchmark ($31.5\text{ kA}, 20.1\text{ T}, 20\text{ K}, 110\text{ MJ}$) | $T_{\max}(30\text{ s}) = 316.91$ | K | **EXCEEDS 200 K** (matches Hartwig 2024) |
| Reversible Axial Strain Window | $[-0.30, +0.35]$ | % | Tensile edge $< 0.45\%$ (Barth 2015) |

## Publication Figures
![Figure 1: REBCO Strain Window and Coupled NI Quench ODE](figures/figure1_vector.svg)
![Figure 2: Parametric Contact Resistivity Design Space](figures/figure2_vector.svg)

## Reproduction & Verification
```bash
pip install -r requirements.txt
pip install -e . --no-deps           # editable install of the src/ package (pyproject.toml)
python -m src.constants_loader       # shared-constants schema + solver-parameter consistency report
python -m pytest -v                  # 29/29 automated unit & peer-benchmark tests
python -m src.solver                 # Run coupled ODE solver & export data/ CSV/JSON
python scripts/generate_figures.py   # Regenerate deterministic 300-DPI PNG & vector SVG figures
pip install weasyprint               # PDF build dependency
python scripts/build_docs.py         # Rebuild journal-grade docs/*.pdf deliverables
```

## Artifact Inventory
- `data/shared_physical_constants.json` — Shared physical constants, unit conversions, and constitutive closures (schema v2.1.0), mirrored byte-identically across all six fusion repositories.
- `src/utils.py`, `src/solver.py` — NIST cryogenic Cu/Hastelloy/REBCO properties, Wheeler pancake inductance, radial resistance $R_c(\rho_{ct})$, adiabatic NZPV/MIITs, and coupled Hahn (2011) NI quench ODE solver.
- `scripts/build_docs.py` — WeasyPrint builder for the `docs/*.pdf` deliverables.
- `scripts/generate_figures.py` — Single deterministic publication figure generator (all curves computed live from `QuenchProtectionSolver`).
- `tests/test_rebco.py` — Automated SI-unit, NIST property, Hahn sudden-discharge, MIITs energy-balance, and strain-window test suite.
- `tests/test_peer_benchmarks.py`, `data/peer_benchmarks.json` — Verified peer-reviewed reference values (Barth et al. 2015; Hartwig et al. 2024; Whyte et al. 2024; Korsun et al. 2025; Hahn et al. 2011; Lacroix et al. 2022; van der Laan et al. 2010; LaBombard 2024) and solver verification tests.
- `tests/test_solver_figure_decoupling.py` — Ensures `src/solver.py` never overwrites committed `figures/*.svg`.
- `figures/figure{1,2}_vector.svg` — Deterministic vector figures (300-DPI PNGs via `scripts/generate_figures.py`).
- `docs/` — `Main_Manuscript.pdf`, `Supplementary_Information.pdf`, `Highlights.pdf`, `Cover_Letter.pdf` (generated locally via `scripts/build_docs.py`; not tracked in git).

## Key References
- Hahn, S., Park, D. K., Bascunan, J., & Iwasa, Y. (2011), *IEEE Trans. Appl. Supercond.* 21(3), 1592–1595 — doi:10.1109/TASC.2010.2093492
- Hartwig, Z. S., et al. (2024), *IEEE Trans. Appl. Supercond.* 34(2), 0600316 — doi:10.1109/TASC.2023.3332613
- Whyte, D. G., et al. (2024), *IEEE Trans. Appl. Supercond.* 34(2) — doi:10.1109/TASC.2023.3332823
- Korsun, D., Riva, N., Hartwig, Z., & Golfinopoulos, T. (2025), *IEEE Trans. Appl. Supercond.* — doi:10.1109/TASC.2025.3540989
- Barth, C., Mondonico, G., & Senatore, C. (2015), *Supercond. Sci. Technol.* 28(4), 045011 — doi:10.1088/0953-2048/28/4/045011
- Lacroix, C., et al. (2022), *Supercond. Sci. Technol.* 35, 055009 — doi:10.1088/1361-6668/ac56ff
- van der Laan, D. C., et al. (2010), *Supercond. Sci. Technol.* 23(7), 072001 — doi:10.1088/0953-2048/23/7/072001
- Simon, N. J., Drexler, E. S., & Reed, R. P. (1992), *Properties of Copper and Copper Alloys at Cryogenic Temperatures*, NIST Monograph 177

## Artifact Policy & Licensing
- **Generated binaries:** compiled `docs/*.pdf` deliverables and 300-DPI `figures/*_300dpi.png` figures are intentionally not tracked in git (see `.gitignore`). They are generated locally and deterministically from source with `python scripts/build_docs.py` and `python scripts/generate_figures.py`, and are distributed through the release archives.
- **Licensing:** MIT for code (`LICENSE`); CC BY 4.0 for manuscript prose, tables and figures.
- **Citation:** see `CITATION.cff` (ORCID `0009-0009-7084-6523`). Zenodo concept DOI: [`10.5281/zenodo.25610733`](https://doi.org/10.5281/zenodo.25610733) (concept DOI [`10.5281/zenodo.25610733`](https://doi.org/10.5281/zenodo.25610733)).
