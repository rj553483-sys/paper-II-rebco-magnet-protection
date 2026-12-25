# Reproducibility Map — paper-II-rebco-magnet-protection v2.1.1

Author: Jacob J. Rasmussen — Independent Researcher, Wisconsin, USA (ORCID 0009-0009-7084-6523)

## Environment

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

## Artifact map

| Artifact | Generator | Inputs | Command |
|---|---|---|---|
| `figures/figure1_vector.svg` (+ `_300dpi.png`) — Figure 1 | `scripts/generate_figures.py` | `src/solver.py` coupled quench ODE | `python scripts/generate_figures.py` |
| `figures/figure2_vector.svg` (+ `_300dpi.png`) — Figure 2 | `scripts/generate_figures.py` | `src/solver.py` contact-resistivity sweep | `python scripts/generate_figures.py` |
| Manuscript Section 3 results table | `scripts/build_docs.py` | `data/benchmark_summary.json`, `src/solver.py` | `python scripts/build_docs.py` |
| `docs/Main_Manuscript.pdf` and companion PDFs | `scripts/build_docs.py` | `figures/*_vector.svg` | `python scripts/build_docs.py` |

v2.1.1 re-renders Figures 1–2 at 300 dpi. Visual inspection found the legends and callouts readable and not clipped; no plotted values changed.
