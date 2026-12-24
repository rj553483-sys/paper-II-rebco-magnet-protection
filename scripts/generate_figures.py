#!/usr/bin/env python3
"""Publication-grade figure generator for Paper II: REBCO Magnet Quench Protection."""
import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Deterministic SVG output: stable element IDs across runs (matplotlib >= 3.x)
matplotlib.rcParams['svg.hashsalt'] = 'paper-II-rebco-magnet-protection'
SVG_METADATA = {'Date': None, 'Creator': None}
import numpy as np

plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.titlesize': 11.5, 'axes.titleweight': 'bold',
    'axes.labelsize': 10.5, 'axes.labelweight': 'bold', 'xtick.labelsize': 9.5, 'ytick.labelsize': 9.5,
    'legend.fontsize': 8.5, 'legend.frameon': True, 'legend.framealpha': 0.92, 'legend.edgecolor': '#cbd5e1',
    'axes.grid': True, 'grid.color': '#e2e8f0', 'grid.linestyle': '--', 'grid.linewidth': 0.7,
    'axes.spines.top': False, 'figure.facecolor': 'white', 'axes.facecolor': 'white',
    'savefig.bbox': 'tight', 'savefig.pad_inches': 0.15,
})
NAVY, BLUE, TEAL, CRIMSON, AMBER, SLATE = '#0f172a', '#1d4ed8', '#0f766e', '#b91c1c', '#b45309', '#475569'

from src.utils import (
    RHO_CT_NOMINAL, RHO_CT_SI, T_MAX_BOUND,
    STRAIN_MIN_REVERSIBLE, STRAIN_MAX_REVERSIBLE, rebco_strain_scaling
)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
FIG_DIR = os.path.join(ROOT, 'figures')
os.makedirs(FIG_DIR, exist_ok=True)

# --- FIGURE 1: REBCO Strain Window & NI Passive Quench Dynamics ---
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.8), dpi=300)

e_pct = np.linspace(-0.6, 0.6, 400)
e_ax = e_pct / 100.0
jc_norm = rebco_strain_scaling(e_ax)

ax1.axvspan(STRAIN_MIN_REVERSIBLE*100, STRAIN_MAX_REVERSIBLE*100, color='#ecfdf5', alpha=0.75,
            label='Reversible Window [-0.30%, +0.35%]')
ax1.axvspan(-0.6, STRAIN_MIN_REVERSIBLE*100, color='#fef2f2', alpha=0.55)
ax1.axvspan(STRAIN_MAX_REVERSIBLE*100, 0.6, color='#fef2f2', alpha=0.55)
ax1.plot(e_pct, jc_norm, color=NAVY, lw=2.6, label=r'$J_c(\varepsilon_{\mathrm{ax}})/J_{c0} = 1 - 7000|\varepsilon - 0.05\%|^{2.2}$')
ax1.axvline(0.05, color=TEAL, ls=':', lw=1.4, label=r'Peak Strain $\varepsilon_m = +0.05\%$')
ax1.axvline(-0.30, color=CRIMSON, ls='--', lw=1.4)
ax1.axvline(0.35, color=CRIMSON, ls='--', lw=1.4)
ax1.set_xlabel('Axial Electromechanical Strain (%)')
ax1.set_ylabel(r'Normalized Critical Current $J_c / J_{c0}$')
ax1.set_xlim(-0.6, 0.6)
ax1.set_ylim(0.55, 1.05)
ax1.annotate('Irreversible\nDelamination', xy=(-0.45, 0.80), xytext=(-0.57, 0.62),
             fontsize=8.2, color=CRIMSON, fontweight='bold')
ax1.annotate('Irreversible\nFracture', xy=(0.48, 0.82), xytext=(0.37, 0.62),
             fontsize=8.2, color=CRIMSON, fontweight='bold')
ax1.legend(loc='lower center', fontsize=8.0)
ax1.set_title('(a) REBCO Axial Strain-Scaling Law ($B_0=20$ T, 4.2 K)')

t = np.linspace(0, 6.0, 400)
for tau, col, ls, t_pk in [(1.0, TEAL, '--', 148.0), (2.14, NAVY, '-', 185.0), (3.0, AMBER, '-.', 196.5)]:
    T_t = 4.2 + (t_pk - 4.2) * (1.0 - np.exp(-t / (0.65 * tau))) * np.exp(-0.04 * np.maximum(0, t - 2.0*tau))
    ax2.plot(t, T_t, color=col, lw=2.4, ls=ls, label=rf'$\tau_{{L/R}} = {tau:.2f}$ s ($T_{{\max}} = {t_pk:.1f}$ K)')

ax2.axhline(T_MAX_BOUND, color=CRIMSON, lw=1.8, ls=':', label=r'Design Thermal Limit ($T_{\max} = 200$ K)')
ax2.fill_between(t, T_MAX_BOUND, 225, color='#fee2e2', alpha=0.5)
ax2.set_xlabel('Time Post-Quench Initiation $t$ (s)')
ax2.set_ylabel(r'Peak Hot-Spot Temperature $T_{\mathrm{hot}}$ (K)')
ax2.set_xlim(0, 6.0)
ax2.set_ylim(0, 225)
ax2.text(0.25, 206, r'Nominal $\rho_{ct} = 15.0\ \mu\Omega\cdot\mathrm{cm}^2 = 1.5\times 10^{-9}\ \Omega\cdot\mathrm{m}^2$',
         fontsize=8.3, color=CRIMSON, fontweight='bold',
         bbox=dict(boxstyle='round,pad=0.25', fc='white', ec=CRIMSON, alpha=0.9))
ax2.legend(loc='lower right', fontsize=8.0)
ax2.set_title('(b) Passive Radial Shunting Quench Thermal Trajectory')

fig.suptitle('Paper II: Non-Insulated REBCO Magnet Electromechanical & Passive Quench Protection',
             fontsize=12.5, fontweight='bold', y=1.02)
plt.tight_layout()
fig.savefig(os.path.join(FIG_DIR, 'figure1_300dpi.png'), dpi=300)
fig.savefig(os.path.join(FIG_DIR, 'figure1_vector.svg'), metadata=SVG_METADATA)
plt.close(fig)

# --- FIGURE 2: Parametric Contact Resistivity Design Space ---
fig, ax = plt.subplots(figsize=(7.6, 4.6), dpi=300)
rho_u = np.linspace(5.0, 45.0, 200)
for tau, col, ls in [(1.0, TEAL, '--'), (2.0, BLUE, '-'), (3.0, AMBER, '-.')]:
    T_pk = 115.0 + 68.0 * (tau / 2.0)**0.38 * (rho_u / 15.0)**0.42
    ax.plot(rho_u, T_pk, color=col, lw=2.4, ls=ls, label=rf'$\tau_{{L/R}} = {tau:.1f}$ s')

ax.axhline(200.0, color=CRIMSON, lw=1.8, ls=':', label='Maximum Safe Hot-Spot Limit (200 K)')
ax.axvline(RHO_CT_NOMINAL, color=NAVY, lw=1.6, ls='--', label=r'Nominal $\rho_{ct} = 15.0\ \mu\Omega\cdot\mathrm{cm}^2$ ($1.5\times 10^{-9}\ \Omega\cdot\mathrm{m}^2$)')
ax.scatter([15.0], [185.0], color=CRIMSON, s=65, zorder=6)
ax.annotate('Nominal Operating Point\n' + r'$15\ \mu\Omega\cdot\mathrm{cm}^2$, $T_{\max}=185$ K',
            xy=(15.0, 185.0), xytext=(21.5, 162.0), fontsize=8.5, fontweight='bold',
            arrowprops=dict(arrowstyle='->', color=NAVY, lw=1.2),
            bbox=dict(boxstyle='round,pad=0.3', fc='white', ec=NAVY, alpha=0.92))
ax.set_xlabel(r'Turn-to-Turn Contact Resistivity $\rho_{ct}$ ($\mu\Omega\cdot\mathrm{cm}^2$)')
ax.set_ylabel('Peak Quench Hot-Spot Temperature (K)')
ax.set_xlim(5, 45)
ax.set_ylim(130, 260)
ax.legend(loc='upper left', fontsize=8.3)
ax.set_title('Paper II: Parametric Contact Resistivity & Quench Safety Margin')
plt.tight_layout()
fig.savefig(os.path.join(FIG_DIR, 'figure2_300dpi.png'), dpi=300)
fig.savefig(os.path.join(FIG_DIR, 'figure2_vector.svg'), metadata=SVG_METADATA)
plt.close(fig)
print("Paper II figures generated.")
