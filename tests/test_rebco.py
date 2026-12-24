"""Unit tests for Paper II REBCO magnet protection utilities and solver."""

import pytest
from src.utils import RHO_CT_NOMINAL, RHO_CT_SI, rebco_strain_scaling, is_within_reversible_window
from src.solver import QuenchProtectionSolver


def test_rho_ct_si_conversion():
    # 15 uOhm*cm^2 = 15e-6 Ohm * 1e-4 m^2 = 1.5e-9 Ohm*m^2 (NOT 1.5e-11)
    assert RHO_CT_NOMINAL == pytest.approx(15.0)
    assert RHO_CT_SI == pytest.approx(1.5e-9, rel=1e-12)


def test_rebco_strain_scaling_and_window():
    assert float(rebco_strain_scaling(0.0005)) == pytest.approx(1.0)
    assert bool(is_within_reversible_window(0.0)) is True
    assert bool(is_within_reversible_window(-0.0030)) is True
    assert bool(is_within_reversible_window(0.0035)) is True
    assert bool(is_within_reversible_window(0.0050)) is False


def test_quench_transient_bounded_below_200K():
    solver = QuenchProtectionSolver()
    t, frac, T_hot = solver.simulate_quench_transient()
    assert len(t) == 500
    assert float(T_hot.max()) <= 200.0
    assert 0.0 <= float(frac.min()) and float(frac.max()) <= 1.0
