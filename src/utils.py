"""
Core physical utilities and NIST cryogenic material property models for Paper II:
- REBCO axial strain-scaling law J_c(e_ax) and reversible strain window
- Turn-to-turn contact resistivity rho_ct (SI conversion audited against shared constants)
- NIST cryogenic OFHC copper electrical resistivity rho_Cu(T, B) with Kohler magnetoresistance
- NIST cryogenic composite volumetric heat capacity C_eff(T) (Cu / Hastelloy C-276 / REBCO-Ag)
- Pancake coil self-inductance L (Wheeler/Brooks) and radial contact resistance R_c(rho_ct)
- Adiabatic normal-zone propagation velocity (NZPV) and MIITs quench integral
"""

from __future__ import annotations

import numpy as np

# Audited turn-to-turn contact resistivity and engineering bounds
RHO_CT_NOMINAL = 15.0  # uOhm*cm^2
RHO_CT_SI = 15.0 * 1e-6 * 1e-4  # 1.5e-9 Ohm*m^2 (exact SI conversion)
T_MAX_BOUND = 200.0  # K, engineering delamination/thermal safety ceiling
STRAIN_MIN_REVERSIBLE = -0.0030  # -0.30%
STRAIN_MAX_REVERSIBLE = 0.0035   # +0.35%

# Fundamental constants
MU_0 = 4.0 * np.pi * 1e-7  # H/m
LORENZ_NUMBER = 2.44e-8  # W*Ohm/K^2 (Wiedemann-Franz)

# ---------------------------------------------------------------------------
# NIST Cryogenic Material Property Tables
# Sources:
#   - Matula (1979), J. Phys. Chem. Ref. Data 8, 1147 (Cu electrical resistivity)
#   - Simon, Drexler & Reed (1992), NIST Monograph 177 (Cu RRR=100 & Kohler MR)
#   - Marquardt, Le & Radebaugh (2000), NIST Cryogenic Material Properties Database
#     (Cu, Hastelloy C-276, and YBCO/Ag specific heat)
# ---------------------------------------------------------------------------
_T_CU_RHO = np.array([
    4.0, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 77.0,
    100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0, 600.0, 800.0, 1000.0,
], dtype=float)

# Zero-field electrical resistivity of OFHC copper (RRR = 100) [Ohm*m]
_RHO_CU_RRR100 = np.array([
    1.70e-10, 1.71e-10, 1.78e-10, 2.25e-10, 4.00e-10, 7.60e-10, 1.25e-9, 2.13e-9,
    3.55e-9, 7.00e-9, 1.05e-8, 1.39e-8, 1.72e-8, 2.40e-8, 3.09e-8, 3.79e-8, 5.25e-8, 6.80e-8,
], dtype=float)

_LOG_T_CU_RHO = np.log(_T_CU_RHO)
_LOG_RHO_CU_RRR100 = np.log(_RHO_CU_RRR100)

_T_CP = np.array([
    4.0, 6.0, 10.0, 15.0, 20.0, 30.0, 40.0, 50.0, 60.0, 77.0,
    100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0, 600.0, 800.0, 1000.0,
], dtype=float)

# Volumetric heat capacity rho * c_p [J / (m^3 * K)]
_CV_CU = np.array([
    0.091, 0.23, 0.86, 2.8, 7.7, 27.0, 59.0, 99.0, 137.0, 195.0,
    254.0, 323.0, 356.0, 374.0, 385.0, 397.0, 408.0, 417.0, 435.0, 455.0,
], dtype=float) * 8960.0

_CV_HAST = np.array([
    0.45, 0.72, 1.4, 2.8, 5.2, 17.0, 41.0, 75.0, 114.0, 170.0,
    235.0, 318.0, 365.0, 400.0, 427.0, 455.0, 478.0, 500.0, 540.0, 580.0,
], dtype=float) * 8890.0

_CV_REBCO = np.array([
    0.28, 0.65, 2.0, 5.0, 10.0, 28.0, 56.0, 88.0, 120.0, 165.0,
    215.0, 285.0, 330.0, 368.0, 400.0, 440.0, 470.0, 495.0, 530.0, 560.0,
], dtype=float) * 6400.0

_LOG_T_CP = np.log(_T_CP)
_LOG_CV_CU = np.log(_CV_CU)
_LOG_CV_HAST = np.log(_CV_HAST)
_LOG_CV_REBCO = np.log(_CV_REBCO)


def rebco_strain_scaling(e_ax, Jc0=1.0, a=7000.0, eps_m=0.0005, b=2.2):
    """
    Phenomenological power-law screening fit for normalized REBCO critical
    current density under axial strain e_ax:
        J_c(e_ax) / J_c0 = clip(1 - a * |e_ax - eps_m|^b, 0, 1)

    The tensile edge of the reversible window (+0.35%) is conservatively below
    the lowest published irreversible tensile strain limit at 4.2 K, 19 T
    (0.45% for SuperOx; Barth et al., Supercond. Sci. Technol. 28, 045011, 2015).
    """
    e_ax = np.asarray(e_ax, dtype=float)
    scaling = 1.0 - a * np.power(np.abs(e_ax - eps_m), b)
    return np.clip(scaling, 0.0, 1.0) * Jc0


def is_within_reversible_window(e_ax):
    """Return boolean mask indicating whether axial strain lies in [-0.30%, +0.35%]."""
    return (e_ax >= STRAIN_MIN_REVERSIBLE) & (e_ax <= STRAIN_MAX_REVERSIBLE)


def copper_resistivity(T, B=20.0, rrr=100.0):
    """
    Electrical resistivity rho_Cu(T, B) [Ohm*m] of OFHC copper stabilizer
    using NIST Monograph 177 zero-field table (Matthiessen-scaled for RRR)
    and the NIST Kohler magnetoresistance correlation.
    """
    T_arr = np.clip(np.asarray(T, dtype=float), 4.0, 1000.0)
    rho_ref100 = np.exp(np.interp(np.log(T_arr), _LOG_T_CU_RHO, _LOG_RHO_CU_RRR100))
    # Adjust residual resistivity via Matthiessen's rule if rrr != 100
    rho_res_100 = 1.70e-10
    rho_ph = np.maximum(rho_ref100 - rho_res_100, 0.0)
    rho_0 = (1.70e-8 / float(rrr)) + rho_ph

    if B <= 0.0:
        return float(rho_0) if np.ndim(T) == 0 else rho_0

    # NIST Monograph 177 Kohler magnetoresistance polynomial for OFHC Cu
    x = float(B) * (1.55e-8 / rho_0)
    u = np.log10(np.maximum(x, 1e-6))
    log10_dr = -2.662 + 0.3168 * u + 0.6229 * u**2 - 0.1839 * u**3 + 0.01827 * u**4
    dr_ratio = np.where(x > 1e-2, np.power(10.0, np.clip(log10_dr, -6.0, 2.0)), 0.0)
    rho = rho_0 * (1.0 + dr_ratio)
    return float(rho) if np.ndim(T) == 0 else rho


def composite_heat_capacity(T, f_cu=0.40, f_hast=0.50, f_rebco=0.10):
    """
    Effective volumetric heat capacity C_eff(T) [J/(m^3*K)] of a copper-stabilized
    Hastelloy-substrate REBCO coated conductor using NIST cryogenic data.
    """
    T_arr = np.clip(np.asarray(T, dtype=float), 4.0, 1000.0)
    logT = np.log(T_arr)
    cv = (
        f_cu * np.exp(np.interp(logT, _LOG_T_CP, _LOG_CV_CU))
        + f_hast * np.exp(np.interp(logT, _LOG_T_CP, _LOG_CV_HAST))
        + f_rebco * np.exp(np.interp(logT, _LOG_T_CP, _LOG_CV_REBCO))
    )
    return float(cv) if np.ndim(T) == 0 else cv


def pancake_inductance(N_turns=250, r_i=0.05, w_t=4.0e-3, delta_t=100.0e-6):
    """
    Self-inductance L [H] of a single pancake winding (N_turns, inner radius r_i,
    tape width w_t, turn thickness delta_t) via the Brooks/Wheeler thick-coil formula:
        L = mu_0 * N^2 * a_mean * [ln(8 * a_mean / R_gmd) - 2]
    where R_gmd = 0.2235 * (radial_build + w_t).
    """
    b = float(N_turns) * float(delta_t)
    a_mean = float(r_i) + 0.5 * b
    r_gmd = 0.2235 * (b + float(w_t))
    return float(MU_0 * (float(N_turns) ** 2) * a_mean * (np.log(8.0 * a_mean / r_gmd) - 2.0))


def pancake_radial_resistance(rho_ct_uOhm_cm2, N_turns=250, r_i=0.05, w_t=4.0e-3, delta_t=100.0e-6):
    """
    Characteristic turn-to-turn radial resistance R_c [Ohm] of a non-insulated
    pancake coil summed across all (N_turns - 1) turn-to-turn interfaces:
        R_c = sum_{k=1}^{N-1} rho_ct / (2 * pi * r_k * w_t)
    where rho_ct [Ohm*m^2] = rho_ct_uOhm_cm2 * 1e-10.
    """
    rho_ct_si = float(rho_ct_uOhm_cm2) * 1e-10
    r_k = float(r_i) + (np.arange(int(N_turns) - 1, dtype=float) + 0.5) * float(delta_t)
    return float(np.sum(rho_ct_si / (2.0 * np.pi * r_k * float(w_t))))


def adiabatic_nzpv(J_op, T_0=4.2, T_s=45.0, f_cu=0.40, f_hast=0.50, f_rebco=0.10):
    """
    Classical adiabatic normal-zone propagation velocity (Wilson 1983 / Iwasa 2009):
        v_NZ = (J_op / C_eff(T_s)) * sqrt(L_0 * T_s / (T_s - T_0))
    using the Wiedemann-Franz Lorenz number L_0 = 2.44e-8 W*Ohm/K^2, where T_s
    is the current-sharing / transition midpoint temperature [K] and J_op [A/m^2]
    is the engineering operating current density.
    """
    if T_s <= T_0:
        raise ValueError("Transition midpoint temperature T_s must exceed T_0.")
    c_s = composite_heat_capacity(T_s, f_cu=f_cu, f_hast=f_hast, f_rebco=f_rebco)
    return float((float(J_op) / c_s) * np.sqrt(LORENZ_NUMBER * float(T_s) / (float(T_s) - float(T_0))))


def adiabatic_miits_limit(
    T_0=4.2,
    T_target=T_MAX_BOUND,
    A_tape=4.0e-7,
    B=20.0,
    f_cu=0.40,
    f_hast=0.50,
    f_rebco=0.10,
    rrr=100.0,
):
    """
    Adiabatic quench integral (MIITs, in MA^2*s = 10^6 A^2*s) required to heat
    a conductor of cross-section A_tape [m^2] from T_0 to T_target:
        MIITs = 1e-6 * int_{T_0}^{T_target} [A^2 * f_Cu * C_eff(T) / rho_Cu(T, B)] dT
    """
    T_grid = np.linspace(float(T_0), float(T_target), 2000)
    integrand = (
        (float(A_tape) ** 2)
        * float(f_cu)
        * composite_heat_capacity(T_grid, f_cu=f_cu, f_hast=f_hast, f_rebco=f_rebco)
        / copper_resistivity(T_grid, B=B, rrr=rrr)
    ) * 1e-6
    return float(np.trapezoid(integrand, T_grid))
