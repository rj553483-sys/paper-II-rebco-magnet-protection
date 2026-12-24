"""Unit and physics verification tests for Paper II REBCO magnet protection utilities and solver."""

import numpy as np
import pytest

import src.utils as utils
from src.solver import QuenchProtectionSolver
from src.utils import (
    RHO_CT_NOMINAL,
    RHO_CT_SI,
    T_MAX_BOUND,
    adiabatic_miits_limit,
    adiabatic_nzpv,
    composite_heat_capacity,
    copper_resistivity,
    is_within_reversible_window,
    pancake_inductance,
    pancake_radial_resistance,
    rebco_strain_scaling,
)


def test_rho_ct_si_conversion():
    # 15 uOhm*cm^2 = 15e-6 Ohm * 1e-4 m^2 = 1.5e-9 Ohm*m^2 (NOT 1.5e-11)
    assert RHO_CT_NOMINAL == pytest.approx(15.0)
    assert RHO_CT_SI == pytest.approx(1.5e-9, rel=1e-12)


def test_unused_sta_rotor_removed():
    assert not hasattr(utils, "sta_multivector_rotor")


def test_rebco_strain_scaling_and_window():
    assert float(rebco_strain_scaling(0.0005)) == pytest.approx(1.0)
    assert bool(is_within_reversible_window(0.0)) is True
    assert bool(is_within_reversible_window(-0.0030)) is True
    assert bool(is_within_reversible_window(0.0035)) is True
    assert bool(is_within_reversible_window(0.0050)) is False


def test_nist_copper_resistivity_and_magnetoresistance():
    r_4k_0t = copper_resistivity(4.2, B=0.0)
    r_4k_20t = copper_resistivity(4.2, B=20.0)
    r_77k_20t = copper_resistivity(77.0, B=20.0)
    r_300k_0t = copper_resistivity(300.0, B=0.0)

    # NIST OFHC Cu RRR=100 benchmarks
    assert r_4k_0t == pytest.approx(1.70e-10, rel=0.05)
    assert r_300k_0t == pytest.approx(1.72e-8, rel=0.05)
    # Positive Kohler magnetoresistance at 20 T, 4.2 K
    assert r_4k_20t > 3.0 * r_4k_0t
    # Strictly increasing with temperature
    assert r_4k_20t < r_77k_20t < copper_resistivity(200.0, B=20.0) < copper_resistivity(300.0, B=20.0)


def test_nist_composite_heat_capacity_monotonic():
    temps = np.array([4.2, 20.0, 50.0, 77.0, 150.0, 200.0, 300.0])
    cv = composite_heat_capacity(temps)
    assert np.all(np.diff(cv) > 0)
    # Cryogenic C_eff spans ~3 orders of magnitude from 4.2 K to 300 K
    assert cv[-1] / cv[0] > 500.0


def test_pancake_geometry_inductance_and_radial_resistance():
    L = pancake_inductance(N_turns=250, r_i=0.05, w_t=4.0e-3, delta_t=100e-6)
    R_15 = pancake_radial_resistance(15.0, N_turns=250, r_i=0.05, w_t=4.0e-3, delta_t=100e-6)
    R_45 = pancake_radial_resistance(45.0, N_turns=250, r_i=0.05, w_t=4.0e-3, delta_t=100e-6)
    assert 0.005 < L < 0.025  # ~11.5 mH compact pancake
    assert R_45 == pytest.approx(3.0 * R_15, rel=1e-12)


def test_hahn2011_sudden_discharge_matches_analytical_rl_decay():
    solver = QuenchProtectionSolver(rho_ct=15.0)
    t, I_th, I_r, V_coil = solver.simulate_sudden_discharge(t_max=100.0, num_points=500)
    expected_I = solver.I_op * np.exp(-t / solver.tau_L_R)
    assert np.allclose(I_th, expected_I, rtol=1e-4)
    assert np.allclose(I_r, -I_th, rtol=1e-12)
    assert float(V_coil[0]) == pytest.approx(solver.R_radial * solver.I_op, rel=1e-6)


def test_quench_ode_adiabatic_miits_energy_consistency():
    """Verify ODE hot-spot T_max matches the analytical adiabatic MIITs integral."""
    solver = QuenchProtectionSolver(rho_ct=15.0, h_cool=0.0)
    res = solver.solve_quench_details(t_max=100.0, num_points=500)
    miits_from_Tmax = adiabatic_miits_limit(
        T_0=solver.T_0,
        T_target=res["T_max_K"],
        A_tape=solver.A_tape,
        B=solver.B_0,
        f_cu=solver.f_cu,
        f_hast=solver.f_hast,
        f_rebco=solver.f_rebco,
        rrr=solver.rrr,
    )
    assert res["MIITs_total_MA2_s"] == pytest.approx(miits_from_Tmax, rel=2e-3)


def test_nominal_ni_quench_transient_bounded_and_physical():
    solver = QuenchProtectionSolver(rho_ct=15.0)
    t, frac, T_hot = solver.simulate_quench_transient(t_max=100.0, num_points=500)
    assert len(t) == 500
    assert 100.0 < float(T_hot.max()) < T_MAX_BOUND
    assert 0.0 <= float(frac.min()) and float(frac.max()) <= 1.0
    assert float(frac.max()) > 0.5  # strong radial bypass around normal zone


def test_insulated_coil_exceeds_200K_without_radial_shunting():
    ni_res = QuenchProtectionSolver(rho_ct=15.0, I_op=250.0).solve_quench_details(t_max=100.0)
    ins_res = QuenchProtectionSolver(I_op=250.0, R_dump=0.05, insulated=True).solve_quench_details(t_max=5.0)
    assert ni_res["T_max_K"] < T_MAX_BOUND
    assert ins_res["T_max_K"] > T_MAX_BOUND
    assert ins_res["T_max_K"] > ni_res["T_max_K"] + 100.0


def test_adiabatic_nzpv_physical_range():
    v_nz = adiabatic_nzpv(J_op=250.0 / 4.0e-7, T_0=4.2, T_s=45.0)
    # Typical HTS REBCO slow NZPV at 4.2 K is ~0.05 - 1.0 m/s
    assert 0.05 < v_nz < 1.0
