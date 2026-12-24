"""Paper II REBCO quench-protection solver: coupled thermal-electromagnetic NI ODE model.

Solves the coupled Hahn (2011) non-insulated (NI) equivalent circuit and cryogenic
hot-spot heat balance using scipy.integrate.solve_ivp with NIST temperature- and
field-dependent copper resistivity and composite volumetric heat capacity.

Regenerates data/raw_simulation_data.csv and data/benchmark_summary.json.

Figure policy: this solver does NOT write figures by default. The committed
figures/*_vector.svg are produced solely by scripts/generate_figures.py (the single
deterministic figure builder). Legacy solver-side diagnostic plots are written only
with the explicit flag `--write-figures`, and then only to a scratch directory
(default `scratch/solver_figures/`, git-ignored), never to figures/.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp

try:
    from src.utils import (
        RHO_CT_NOMINAL,
        STRAIN_MAX_REVERSIBLE,
        STRAIN_MIN_REVERSIBLE,
        T_MAX_BOUND,
        adiabatic_miits_limit,
        adiabatic_nzpv,
        composite_heat_capacity,
        copper_resistivity,
        pancake_inductance,
        pancake_radial_resistance,
        rebco_strain_scaling,
    )
except ImportError:
    from utils import (
        RHO_CT_NOMINAL,
        STRAIN_MAX_REVERSIBLE,
        STRAIN_MIN_REVERSIBLE,
        T_MAX_BOUND,
        adiabatic_miits_limit,
        adiabatic_nzpv,
        composite_heat_capacity,
        copper_resistivity,
        pancake_inductance,
        pancake_radial_resistance,
        rebco_strain_scaling,
    )


class QuenchProtectionSolver:
    """
    Coupled electro-thermal quench solver for a non-insulated (NI) REBCO pancake coil.

    Governing ODE system for state y = [I_theta(t), T(t), MIITs(t)]:
      1. Global NI equivalent circuit (Hahn et al., IEEE TAS 2011):
             L * dI_theta/dt = -(R_ext_eff + R_nz_eff(T)) * I_theta
         where R_c(rho_ct) = sum_k rho_ct / (2*pi*r_k*w_t) is derived from coil
         geometry and turn-to-turn contact resistivity rho_ct.
      2. Local radial current sharing around a normal zone of length L_nz:
             R_nz(T) = rho_Cu(T, B) * L_nz / (f_Cu * A_tape)
             R_bypass(rho_ct) = 2 * rho_ct / (w_t * L_shunt)
             I_hs = I_theta * R_bypass / (R_bypass + R_nz)
             I_r_local = I_theta - I_hs
      3. Hot-spot cryogenic heat balance:
             C_eff(T) * dT/dt = (J_hs^2 * rho_Cu(T, B) / f_Cu) - Q_cool(T)
         with NIST temperature-dependent C_eff(T) and rho_Cu(T, B).
      4. Quench integral (MIITs):
             d(MIITs)/dt = 1e-6 * I_hs^2   [MA^2*s]
    """

    def __init__(
        self,
        rho_ct: float = RHO_CT_NOMINAL,
        N_turns: int = 250,
        r_i: float = 0.05,
        w_t: float = 4.0e-3,
        delta_t: float = 100.0e-6,
        I_op: float = 250.0,
        B_0: float = 20.0,
        T_0: float = 4.2,
        f_cu: float = 0.40,
        f_hast: float = 0.50,
        f_rebco: float = 0.10,
        rrr: float = 100.0,
        L_nz: float = 0.02,
        L_shunt: float = 0.02,
        R_dump: float = 0.0,
        h_cool: float = 0.0,
        insulated: bool = False,
        L_pancake: float | None = None,
        R_radial: float | None = None,
        A_tape: float | None = None,
    ):
        self.rho_ct = float(rho_ct)  # uOhm*cm^2
        self.rho_ct_si = self.rho_ct * 1e-10  # Ohm*m^2
        self.N_turns = int(N_turns)
        self.r_i = float(r_i)
        self.w_t = float(w_t)
        self.delta_t = float(delta_t)
        self.I_op = float(I_op)
        self.B_0 = float(B_0)
        self.T_0 = float(T_0)
        self.f_cu = float(f_cu)
        self.f_hast = float(f_hast)
        self.f_rebco = float(f_rebco)
        self.rrr = float(rrr)
        self.L_nz = float(L_nz)
        self.L_shunt = float(L_shunt)
        self.R_dump = float(R_dump)
        self.h_cool = float(h_cool)
        self.insulated = bool(insulated)

        self.A_tape = float(A_tape) if A_tape is not None else self.w_t * self.delta_t
        self.P_cool = 2.0 * self.w_t
        self.L_pancake = (
            float(L_pancake)
            if L_pancake is not None
            else pancake_inductance(self.N_turns, self.r_i, self.w_t, self.delta_t)
        )
        self.R_radial = (
            float(R_radial)
            if R_radial is not None
            else pancake_radial_resistance(self.rho_ct, self.N_turns, self.r_i, self.w_t, self.delta_t)
        )
        self.R_bypass = (
            np.inf if self.insulated else (2.0 * self.rho_ct_si / (self.w_t * self.L_shunt))
        )
        if self.insulated:
            if self.R_dump <= 0.0:
                raise ValueError("Insulated coil requires R_dump > 0 for circuit decay.")
            self.R_ext_eff = self.R_dump
        else:
            self.R_ext_eff = (
                (self.R_radial * self.R_dump) / (self.R_radial + self.R_dump)
                if self.R_dump > 0.0
                else self.R_radial
            )
        self.tau_L_R = self.L_pancake / self.R_ext_eff
        self.stored_energy_J = 0.5 * self.L_pancake * (self.I_op ** 2)

    @classmethod
    def sparc_tfmc_benchmark(cls) -> "QuenchProtectionSolver":
        """
        Fusion-scale SPARC TFMC open-circuit quench benchmark point
        (Hartwig et al. 2024, IEEE TAS 34(2), 0600316; LaBombard 2024 abstract):
          I_op = 31.5 kA, B_0 = 20.1 T, T_0 = 20 K, E = 110 MJ -> L = 0.2217 H,
          open-circuit L/R ~ 3 h (10,800 s).
        """
        L_tfmc = 2.0 * 110.0e6 / (31500.0 ** 2)  # 0.22172 H
        R_c_tfmc = L_tfmc / 10800.0  # ~3 h open-circuit decay
        return cls(
            rho_ct=RHO_CT_NOMINAL,
            I_op=31500.0,
            B_0=20.1,
            T_0=20.0,
            w_t=12.0e-3,
            f_cu=0.60,
            f_hast=0.30,
            f_rebco=0.10,
            L_nz=0.20,
            L_shunt=0.05,
            R_dump=0.0,
            h_cool=0.0,
            insulated=False,
            L_pancake=L_tfmc,
            R_radial=R_c_tfmc,
            A_tape=120.0e-6,  # 120 mm^2 stacked-tape copper-plate turn
        )

    def simulate_sudden_discharge(self, t_max: float | None = None, num_points: int = 500):
        """
        Hahn (2011) sudden open-circuit discharge without normal zone (R_nz = 0):
            L * dI_theta/dt + R_ext_eff * I_theta = 0
        Returns (t, I_theta, I_radial, V_coil).
        """
        if t_max is None:
            t_max = 5.0 * self.tau_L_R
        t_eval = np.linspace(0.0, float(t_max), int(num_points))

        def rhs(_t, y):
            return [-(self.R_ext_eff / self.L_pancake) * y[0]]

        sol = solve_ivp(rhs, [0.0, float(t_max)], [self.I_op], t_eval=t_eval, method="RK45", rtol=1e-9, atol=1e-11)
        I_th = sol.y[0]
        I_r = -I_th if not self.insulated else np.zeros_like(I_th)
        V_coil = self.R_ext_eff * I_th
        return t_eval, I_th, I_r, V_coil

    def solve_quench_details(self, t_max: float = 100.0, num_points: int = 500) -> dict:
        """
        Integrate the coupled electro-thermal quench ODE system on [0, t_max]
        and return full time-series arrays and scalar protection metrics.
        """
        t_eval = np.linspace(0.0, float(t_max), int(num_points))

        def rhs(_t, y):
            I_th, T, _miits = y
            T_safe = max(float(T), self.T_0)
            rcu = copper_resistivity(T_safe, B=self.B_0, rrr=self.rrr)
            R_nz = rcu * self.L_nz / (self.f_cu * self.A_tape)
            if self.insulated:
                I_hs = I_th
                R_nz_eff = R_nz
            else:
                I_hs = I_th * (self.R_bypass / (self.R_bypass + R_nz))
                R_nz_eff = (R_nz * self.R_bypass) / (R_nz + self.R_bypass)

            dI_dt = -((self.R_ext_eff + R_nz_eff) / self.L_pancake) * I_th

            J_hs = I_hs / self.A_tape
            q_joule = (J_hs ** 2) * rcu / self.f_cu
            q_cool = (self.h_cool * self.P_cool / self.A_tape) * (T_safe - self.T_0)
            c_eff = composite_heat_capacity(T_safe, self.f_cu, self.f_hast, self.f_rebco)
            dT_dt = (q_joule - q_cool) / c_eff
            dmiits_dt = (I_hs ** 2) * 1e-6
            return [dI_dt, dT_dt, dmiits_dt]

        sol = solve_ivp(
            rhs,
            [0.0, float(t_max)],
            [self.I_op, self.T_0, 0.0],
            t_eval=t_eval,
            method="Radau",
            rtol=1e-7,
            atol=1e-9,
        )
        if not sol.success:
            raise RuntimeError(f"Quench ODE integration failed: {sol.message}")

        I_th, T_hot, miits = sol.y
        rcu_arr = copper_resistivity(np.maximum(T_hot, self.T_0), B=self.B_0, rrr=self.rrr)
        R_nz_arr = rcu_arr * self.L_nz / (self.f_cu * self.A_tape)
        if self.insulated:
            I_hs = I_th.copy()
        else:
            I_hs = I_th * (self.R_bypass / (self.R_bypass + R_nz_arr))
        I_r_local = I_th - I_hs
        shunt_frac = np.where(I_th > 1e-12, I_r_local / np.maximum(I_th, 1e-12), 0.0)
        V_coil = self.R_ext_eff * I_th

        idx_pk = int(np.argmax(T_hot))
        T_max = float(T_hot[idx_pk])
        t_peak = float(t_eval[idx_pk])
        J_op = self.I_op / self.A_tape
        T_s = max(self.T_0 + 25.0, 45.0)
        nzpv = adiabatic_nzpv(J_op, T_0=self.T_0, T_s=T_s, f_cu=self.f_cu, f_hast=self.f_hast, f_rebco=self.f_rebco)
        miits_200K = adiabatic_miits_limit(
            T_0=self.T_0, T_target=T_MAX_BOUND, A_tape=self.A_tape,
            B=self.B_0, f_cu=self.f_cu, f_hast=self.f_hast, f_rebco=self.f_rebco, rrr=self.rrr
        )

        return {
            "t": t_eval,
            "I_azimuthal_A": I_th,
            "I_hotspot_A": I_hs,
            "I_radial_bypass_A": I_r_local,
            "radial_shunting_fraction": shunt_frac,
            "T_hotspot_K": T_hot,
            "V_coil_V": V_coil,
            "MIITs_MA2_s": miits,
            "T_max_K": T_max,
            "t_peak_s": t_peak,
            "V_peak_V": float(np.max(V_coil)),
            "MIITs_total_MA2_s": float(miits[-1]),
            "MIITs_limit_200K_MA2_s": miits_200K,
            "safety_margin_K": float(T_MAX_BOUND - T_max),
            "within_200K_limit": bool(T_max <= T_MAX_BOUND),
            "max_shunting_fraction": float(np.max(shunt_frac)),
            "nzpv_m_s": nzpv,
            "tau_L_R_s": float(self.tau_L_R),
            "L_pancake_H": float(self.L_pancake),
            "R_radial_Ohm": float(self.R_radial),
            "R_bypass_Ohm": float(self.R_bypass),
            "stored_energy_J": float(self.stored_energy_J),
        }

    def simulate_quench_transient(self, t_max: float = 100.0, num_points: int = 500):
        """Return (t, radial_shunting_fraction, T_hotspot_K) from the coupled ODE solver."""
        res = self.solve_quench_details(t_max=t_max, num_points=num_points)
        return res["t"], res["radial_shunting_fraction"], res["T_hotspot_K"]

    def generate_raw_simulation_matrix(self, num_points: int = 500, t_max: float = 100.0) -> pd.DataFrame:
        e_ax = np.linspace(-0.005, 0.005, num_points)
        Jc_norm = rebco_strain_scaling(e_ax)
        res = self.solve_quench_details(t_max=t_max, num_points=num_points)

        return pd.DataFrame({
            "axial_strain_e_ax": e_ax,
            "axial_strain_percent": e_ax * 100.0,
            "normalized_Jc": Jc_norm,
            "magnetic_field_T": self.B_0,
            "operating_temperature_K": self.T_0,
            "time_s": res["t"],
            "azimuthal_current_A": res["I_azimuthal_A"],
            "hotspot_current_A": res["I_hotspot_A"],
            "radial_bypass_current_A": res["I_radial_bypass_A"],
            "radial_shunting_fraction": res["radial_shunting_fraction"],
            "coil_voltage_V": res["V_coil_V"],
            "hotspot_temperature_K": res["T_hotspot_K"],
            "cumulative_MIITs_MA2_s": res["MIITs_MA2_s"],
            "within_reversible_window": (e_ax >= STRAIN_MIN_REVERSIBLE) & (e_ax <= STRAIN_MAX_REVERSIBLE),
        })

    def generate_figures(self, output_dir_png: str = "scratch/solver_figures", output_dir_svg: str = "scratch/solver_figures"):
        os.makedirs(output_dir_png, exist_ok=True)
        os.makedirs(output_dir_svg, exist_ok=True)

        e_ax = np.linspace(-0.005, 0.005, 500)
        Jc_norm = rebco_strain_scaling(e_ax)
        res = self.solve_quench_details(t_max=100.0, num_points=500)

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), dpi=300)

        ax1.plot(e_ax * 100.0, Jc_norm, "b-", lw=2.2, label=r"$J_c(e_{\mathrm{ax}})/J_{c0}$")
        ax1.axvspan(-0.30, 0.35, color="green", alpha=0.15, label="Reversible Window [-0.30%, +0.35%]")
        ax1.axvline(-0.30, color="darkgreen", linestyle="--", lw=1.2)
        ax1.axvline(0.35, color="darkgreen", linestyle="--", lw=1.2)
        ax1.set_xlabel(r"Axial Strain $e_{\mathrm{ax}}$ (%)", fontsize=11, fontweight="bold")
        ax1.set_ylabel(r"Normalized Critical Current $J_c / J_{c0}$", fontsize=11, fontweight="bold")
        ax1.set_title(r"REBCO Tape $J_c$ Strain Scaling ($B=20\ \mathrm{T}, T=4.2\ \mathrm{K}$)", fontsize=11.5, fontweight="bold")
        ax1.grid(True, linestyle=":", alpha=0.6)
        ax1.legend(loc="lower center", fontsize=9.0)
        ax1.set_ylim(-0.05, 1.08)

        ax2.plot(
            res["t"],
            res["T_hotspot_K"],
            "r-",
            lw=2.2,
            label=rf"Coupled ODE $T_{{\mathrm{{hot}}}}(t)$ ($T_{{\max}} = {res['T_max_K']:.1f}$ K)",
        )
        ax2.axhline(T_MAX_BOUND, color="black", linestyle="--", lw=1.4, label=r"Thermal Delamination Limit ($200$ K)")
        ax2.set_xlabel("Quench Elapsed Time $t$ (s)", fontsize=11, fontweight="bold")
        ax2.set_ylabel(r"Hot-Spot Temperature $T_{\mathrm{hot}}$ (K)", fontsize=11, fontweight="bold")
        ax2.set_title(
            rf"NI Quench ODE ($\rho_{{ct}} = {self.rho_ct:.1f}\ \mu\Omega\cdot\mathrm{{cm}}^2$, $\tau = {self.tau_L_R:.1f}$ s)",
            fontsize=11.5,
            fontweight="bold",
        )
        ax2.grid(True, linestyle=":", alpha=0.6)
        ax2.legend(loc="lower right", fontsize=9.0)

        plt.tight_layout()
        png_path = os.path.join(output_dir_png, "figure1_300dpi.png")
        svg_path = os.path.join(output_dir_svg, "figure1_vector.svg")
        plt.savefig(png_path, dpi=300)
        plt.savefig(svg_path, format="svg", metadata={"Date": None, "Creator": None})
        plt.close(fig)
        return png_path, svg_path


def _resolve_figure_dir(write_figures, figure_dir, root_dir, parser):
    if not write_figures:
        return None
    committed_figures = os.path.realpath(os.path.join(root_dir, "figures"))
    target = os.path.realpath(
        os.path.join(root_dir, figure_dir) if not os.path.isabs(figure_dir) else figure_dir
    )
    if target == committed_figures or target.startswith(committed_figures + os.sep):
        parser.error(
            f"refusing to write into committed figures/ ({target}); "
            "run scripts/generate_figures.py to rebuild committed vector figures, "
            "or pass a scratch directory to --figure-dir."
        )
    return target


def build_benchmark_summary(solver: QuenchProtectionSolver, t_max: float = 100.0) -> dict:
    """Compute the full verified benchmark summary JSON from live ODE runs."""
    nominal = solver.solve_quench_details(t_max=t_max, num_points=500)

    # Sensitivity across rho_ct = 5, 15, 45 uOhm*cm^2
    rho_sweep = {}
    for rho in (5.0, 15.0, 45.0):
        s_rho = QuenchProtectionSolver(rho_ct=rho, I_op=solver.I_op)
        r_rho = s_rho.solve_quench_details(t_max=t_max, num_points=500)
        rho_sweep[f"{rho:.1f}_uOhm_cm2"] = {
            "R_radial_Ohm": round(r_rho["R_radial_Ohm"], 8),
            "tau_L_R_s": round(r_rho["tau_L_R_s"], 4),
            "T_max_K": round(r_rho["T_max_K"], 3),
            "MIITs_MA2_s": round(r_rho["MIITs_total_MA2_s"], 6),
            "V_peak_V": round(r_rho["V_peak_V"], 5),
            "max_shunting_fraction": round(r_rho["max_shunting_fraction"], 5),
            "within_200K_limit": r_rho["within_200K_limit"],
        }

    # Insulated reference with fast external dump (R_dump = 50 mOhm, tau = 0.23 s)
    s_ins = QuenchProtectionSolver(I_op=solver.I_op, R_dump=0.05, insulated=True)
    r_ins = s_ins.solve_quench_details(t_max=5.0, num_points=500)

    # Fusion-scale SPARC TFMC open-circuit quench benchmark (Hartwig 2024 / Whyte 2024)
    s_tfmc = QuenchProtectionSolver.sparc_tfmc_benchmark()
    r_tfmc = s_tfmc.solve_quench_details(t_max=30.0, num_points=500)

    return {
        "manuscript_title": "Coupled Electro-Thermal Quench Protection and Radial Shunting in Non-Insulated REBCO High-Field Magnets",
        "target_journal": "Superconductor Science and Technology (SuST)",
        "author": "Jacob James Rasmussen",
        "orcid": "0009-0009-7084-6523",
        "mathematical_framework": "Coupled Hahn (2011) NI Equivalent-Circuit and Cryogenic Heat-Balance ODE (scipy.integrate.solve_ivp)",
        "turn_to_turn_contact_resistivity_uOhm_cm2": RHO_CT_NOMINAL,
        "turn_to_turn_contact_resistivity_Ohm_m2": solver.rho_ct_si,
        "peak_hotspot_temperature_limit_K": T_MAX_BOUND,
        "magnetic_field_baseline_T": solver.B_0,
        "operating_temperature_K": solver.T_0,
        "operating_current_A": solver.I_op,
        "coil_geometry": {
            "N_turns": solver.N_turns,
            "inner_radius_m": solver.r_i,
            "tape_width_m": solver.w_t,
            "tape_thickness_m": solver.delta_t,
            "L_pancake_H": round(nominal["L_pancake_H"], 6),
            "R_radial_Ohm": round(nominal["R_radial_Ohm"], 8),
            "stored_energy_J": round(nominal["stored_energy_J"], 3),
        },
        "computed_nominal_quench_metrics": {
            "tau_L_R_s": round(nominal["tau_L_R_s"], 4),
            "T_max_K": round(nominal["T_max_K"], 3),
            "safety_margin_K": round(nominal["safety_margin_K"], 3),
            "within_200K_limit": nominal["within_200K_limit"],
            "MIITs_total_MA2_s": round(nominal["MIITs_total_MA2_s"], 6),
            "MIITs_limit_200K_MA2_s": round(nominal["MIITs_limit_200K_MA2_s"], 6),
            "V_peak_V": round(nominal["V_peak_V"], 5),
            "max_shunting_fraction": round(nominal["max_shunting_fraction"], 5),
            "adiabatic_nzpv_m_s": round(nominal["nzpv_m_s"], 4),
        },
        "rho_ct_sensitivity": rho_sweep,
        "insulated_coil_comparison": {
            "R_dump_Ohm": 0.05,
            "V_peak_V": round(r_ins["V_peak_V"], 3),
            "tau_L_R_s": round(r_ins["tau_L_R_s"], 4),
            "T_max_K": round(r_ins["T_max_K"], 2),
            "MIITs_MA2_s": round(r_ins["MIITs_total_MA2_s"], 6),
            "within_200K_limit": r_ins["within_200K_limit"],
        },
        "sparc_tfmc_fusion_scale_benchmark": {
            "reference": "Hartwig et al. (2024), IEEE TAS 34(2), 0600316; Whyte et al. (2024), IEEE TAS 34(2)",
            "I_op_A": s_tfmc.I_op,
            "B_0_T": s_tfmc.B_0,
            "T_0_K": s_tfmc.T_0,
            "stored_energy_MJ": round(s_tfmc.stored_energy_J * 1e-6, 1),
            "T_max_at_30s_K": round(r_tfmc["T_max_K"], 2),
            "within_200K_limit": r_tfmc["within_200K_limit"],
            "physical_verdict": "Exceeds 200 K delamination ceiling in open-circuit quench; passive NI self-protection is scale-dependent and fails at 110 MJ fusion scale.",
        },
        "reversible_strain_window_percent": [
            round(STRAIN_MIN_REVERSIBLE * 100.0, 4),
            round(STRAIN_MAX_REVERSIBLE * 100.0, 4),
        ],
        "strain_scaling_fitted_parameters": {
            "a": 7000.0,
            "eps_m": 0.0005,
            "b": 2.2,
            "status": "phenomenological screening fit; tensile bound (+0.35%) verified below Barth et al. (2015) 0.45% minimum irreversible limit at 4.2 K, 19 T",
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the Paper II coupled NI REBCO quench ODE solver (writes data/ CSV and JSON only by default)."
    )
    parser.add_argument(
        "--write-figures",
        action="store_true",
        help="Also write solver diagnostic plots to --figure-dir (never figures/).",
    )
    parser.add_argument(
        "--figure-dir",
        default=os.path.join("scratch", "solver_figures"),
        help="Scratch directory for --write-figures output (default: scratch/solver_figures).",
    )
    args = parser.parse_args(argv)

    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fig_dir = _resolve_figure_dir(args.write_figures, args.figure_dir, root_dir, parser)

    solver = QuenchProtectionSolver()
    data_dir = os.path.join(root_dir, "data")
    os.makedirs(data_dir, exist_ok=True)

    if fig_dir is not None:
        os.makedirs(fig_dir, exist_ok=True)
        png_path, svg_path = solver.generate_figures(fig_dir, fig_dir)
        print(f"Solver diagnostic plots written:\n - {png_path}\n - {svg_path}")
        print("Committed figures/*_vector.svg are generated by scripts/generate_figures.py.")

    df = solver.generate_raw_simulation_matrix(num_points=500, t_max=100.0)
    csv_path = os.path.join(data_dir, "raw_simulation_data.csv")
    df.to_csv(csv_path, index=False)
    print(f"Dataset generated ({len(df)} points): {csv_path}")

    benchmark = build_benchmark_summary(solver, t_max=100.0)
    json_path = os.path.join(data_dir, "benchmark_summary.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(benchmark, f, indent=2)
    print(f"Benchmark summary generated: {json_path}")


if __name__ == "__main__":
    main()
