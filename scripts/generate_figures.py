#!/usr/bin/env python3
"""Publication-grade deterministic figure generator for Paper II: REBCO Magnet Quench Protection.

Every thermal trajectory and parametric curve is computed directly from the coupled
electro-thermal NI quench ODE solver (src.solver.QuenchProtectionSolver). No curves
or peak temperatures are hard-coded.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Deterministic SVG output: stable element IDs across runs (matplotlib >= 3.x)
matplotlib.rcParams["svg.hashsalt"] = "paper-II-rebco-magnet-protection"
SVG_METADATA = {"Date": None, "Creator": None}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.2,
    "axes.labelweight": "bold",
    "xtick.labelsize": 9.2,
    "ytick.labelsize": 9.2,
    "legend.fontsize": 8.2,
    "legend.frameon": True,
    "legend.framealpha": 0.92,
    "legend.edgecolor": "#cbd5e1",
    "axes.grid": True,
    "grid.color": "#e2e8f0",
    "grid.linestyle": "--",
    "grid.linewidth": 0.7,
    "axes.spines.top": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.15,
})

NAVY, BLUE, TEAL, CRIMSON, AMBER, SLATE = "#0f172a", "#1d4ed8", "#0f766e", "#b91c1c", "#b45309", "#475569"

from src.solver import QuenchProtectionSolver
from src.utils import (
    RHO_CT_NOMINAL,
    STRAIN_MAX_REVERSIBLE,
    STRAIN_MIN_REVERSIBLE,
    T_MAX_BOUND,
    rebco_strain_scaling,
)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FIG_DIR = os.path.join(ROOT, "figures")
os.makedirs(FIG_DIR, exist_ok=True)

# --- FIGURE 1: REBCO Strain Window & Coupled NI Quench ODE Trajectories ---
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 4.9), dpi=300)

e_pct = np.linspace(-0.6, 0.8, 400)
e_ax = e_pct / 100.0
jc_norm = rebco_strain_scaling(e_ax)

ax1.axvspan(
    STRAIN_MIN_REVERSIBLE * 100,
    STRAIN_MAX_REVERSIBLE * 100,
    color="#ecfdf5",
    alpha=0.75,
    label="Reversible Window [-0.30%, +0.35%]",
)
ax1.axvspan(0.45, 0.72, color="#fef3c7", alpha=0.65, label="Barth (2015) Irrev. Tensile Limits (0.45–0.72%)")
ax1.plot(
    e_pct,
    jc_norm,
    color=NAVY,
    lw=2.5,
    label=r"$J_c(\varepsilon_{\mathrm{ax}})/J_{c0} = 1 - 7000|\varepsilon - 0.05\%|^{2.2}$",
)
ax1.axvline(0.05, color=TEAL, ls=":", lw=1.3, label=r"Peak Strain $\varepsilon_m = +0.05\%$")
ax1.axvline(-0.30, color=CRIMSON, ls="--", lw=1.3)
ax1.axvline(0.35, color=CRIMSON, ls="--", lw=1.3)
ax1.set_xlabel("Axial Electromechanical Strain (%)")
ax1.set_ylabel(r"Normalized Critical Current $J_c / J_{c0}$")
ax1.set_xlim(-0.6, 0.8)
ax1.set_ylim(0.50, 1.06)
ax1.legend(loc="lower center", fontsize=7.6)
ax1.set_title("(a) REBCO Axial Strain Scaling vs. Barth et al. (2015)")

# Real coupled ODE trajectories for rho_ct = 5, 15, 45 uOhm*cm^2
for rho_val, col, ls in [(5.0, TEAL, "--"), (15.0, NAVY, "-"), (45.0, AMBER, "-.")]:
    s = QuenchProtectionSolver(rho_ct=rho_val)
    res = s.solve_quench_details(t_max=100.0, num_points=500)
    ax2.plot(
        res["t"],
        res["T_hotspot_K"],
        color=col,
        lw=2.3,
        ls=ls,
        label=rf"$\rho_{{ct}}={rho_val:.0f}\ \mu\Omega\cdot\mathrm{{cm}}^2$ ($\tau={res['tau_L_R_s']:.1f}$ s, $T_{{\max}}={res['T_max_K']:.1f}$ K)",
    )

ax2.axhline(T_MAX_BOUND, color=CRIMSON, lw=1.8, ls=":", label=r"Thermal Delamination Ceiling ($T_{\max} = 200$ K)")
ax2.fill_between([0.0, 100.0], T_MAX_BOUND, 280.0, color="#fee2e2", alpha=0.45)
ax2.set_xlabel("Time Post-Quench Initiation $t$ (s)")
ax2.set_ylabel(r"Hot-Spot Temperature $T_{\mathrm{hot}}$ (K)")
ax2.set_xlim(0.0, 100.0)
ax2.set_ylim(0.0, 280.0)
ax2.legend(loc="lower right", fontsize=7.6)
ax2.set_title(r"(b) Coupled NI Quench ODE ($I_{\mathrm{op}}=250$ A, $B_0=20$ T, 4.2 K)")

fig.suptitle(
    "Paper II: Non-Insulated REBCO Electromechanical Window & Coupled Quench ODE",
    fontsize=12.2,
    fontweight="bold",
    y=1.02,
)
plt.tight_layout()
fig.savefig(os.path.join(FIG_DIR, "figure1_300dpi.png"), dpi=300)
fig.savefig(os.path.join(FIG_DIR, "figure1_vector.svg"), metadata=SVG_METADATA)
plt.close(fig)

# --- FIGURE 2: Parametric Contact Resistivity Design Space (ODE-computed) ---
fig, ax = plt.subplots(figsize=(8.0, 4.8), dpi=300)
rho_grid = np.linspace(5.0, 45.0, 41)

for i_op, col, ls in [(220.0, TEAL, "--"), (250.0, NAVY, "-"), (280.0, AMBER, "-.")]:
    t_peaks = [
        QuenchProtectionSolver(rho_ct=float(r), I_op=i_op).solve_quench_details(t_max=100.0, num_points=250)["T_max_K"]
        for r in rho_grid
    ]
    ax.plot(rho_grid, t_peaks, color=col, lw=2.3, ls=ls, label=rf"$I_{{\mathrm{{op}}}} = {i_op:.0f}$ A ($J_{{\mathrm{{eng}}}} = {i_op/0.4:.0f}$ A/mm$^2$)")

nom_res = QuenchProtectionSolver(rho_ct=RHO_CT_NOMINAL, I_op=250.0).solve_quench_details(t_max=100.0, num_points=500)
t_nom = nom_res["T_max_K"]

ax.axhline(T_MAX_BOUND, color=CRIMSON, lw=1.8, ls=":", label="Maximum Safe Hot-Spot Limit (200 K)")
ax.axhspan(T_MAX_BOUND, 320.0, color="#fee2e2", alpha=0.35)
ax.axvline(
    RHO_CT_NOMINAL,
    color=SLATE,
    lw=1.4,
    ls="--",
    label=r"Nominal $\rho_{ct} = 15.0\ \mu\Omega\cdot\mathrm{cm}^2$ ($1.5\times 10^{-9}\ \Omega\cdot\mathrm{m}^2$)",
)
ax.scatter([RHO_CT_NOMINAL], [t_nom], color=CRIMSON, s=65, zorder=6)
ax.annotate(
    f"Nominal Operating Point\n"
    + rf"$15\ \mu\Omega\cdot\mathrm{{cm}}^2$, $T_{{\max}} = {t_nom:.1f}$ K",
    xy=(RHO_CT_NOMINAL, t_nom),
    xytext=(21.5, 132.0),
    fontsize=8.3,
    fontweight="bold",
    arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.2),
    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=NAVY, alpha=0.92),
)
ax.set_xlabel(r"Turn-to-Turn Contact Resistivity $\rho_{ct}$ ($\mu\Omega\cdot\mathrm{cm}^2$)")
ax.set_ylabel(r"Computed Peak Hot-Spot Temperature $T_{\max}$ (K)")
ax.set_xlim(5.0, 45.0)
ax.set_ylim(80.0, 310.0)
ax.legend(loc="upper left", fontsize=8.0)
ax.set_title("Paper II: Coupled-ODE Contact Resistivity Design Space ($L=11.5$ mH, $B_0=20$ T)")
plt.tight_layout()
fig.savefig(os.path.join(FIG_DIR, "figure2_300dpi.png"), dpi=300)
fig.savefig(os.path.join(FIG_DIR, "figure2_vector.svg"), metadata=SVG_METADATA)
plt.close(fig)

print("Paper II figures generated from coupled ODE solver.")
