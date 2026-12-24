"""Peer-reviewed benchmark verification tests for Paper II.

Loads `data/peer_benchmarks.json` (verified published reference values with DOIs)
and verifies that the remediated coupled electro-thermal NI quench solver satisfies
physical constraints, reproduces scale-dependent peer outcomes (Hahn 2011 compact
NI vs. Hartwig 2024 / Whyte 2024 / Korsun 2025 fusion-scale SPARC TFMC), and
maintains consistency between solver outputs and committed data artifacts.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.solver import QuenchProtectionSolver
from src.utils import STRAIN_MAX_REVERSIBLE, STRAIN_MIN_REVERSIBLE, T_MAX_BOUND

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "peer_benchmarks.json"
SUMMARY = ROOT / "data" / "benchmark_summary.json"
RAW_CSV = ROOT / "data" / "raw_simulation_data.csv"


@pytest.fixture(scope="module")
def peer():
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def summary():
    with open(SUMMARY, encoding="utf-8") as f:
        return json.load(f)


def test_fixture_every_reference_has_citation_and_identifier(peer):
    refs = peer["references"]
    assert len(refs) >= 6
    for key, ref in refs.items():
        assert ref.get("citation"), key
        assert ref.get("doi") or ref.get("url"), key
        assert ref.get("value_source_location") or ref.get("finding_text") or ref.get("small_coils_text"), key


def test_fixture_dois_are_well_formed(peer):
    for key, ref in peer["references"].items():
        doi = ref.get("doi")
        if doi is not None:
            assert doi.startswith("10."), (key, doi)
            assert "/" in doi, (key, doi)


def test_tensile_strain_window_is_inside_published_irreversible_limits(peer):
    """Barth et al. 2015 (4.2 K, 19 T): lowest irreversible tensile strain limit is 0.45 % (SuperOx)."""
    limits = peer["references"]["barth2015"]["irreversible_tensile_axial_strain_limit_percent_4p2K_19T"]
    lowest_lower_bound = min(v[0] for v in limits.values())
    assert lowest_lower_bound == pytest.approx(0.45)
    window_max_percent = STRAIN_MAX_REVERSIBLE * 100.0
    assert window_max_percent == pytest.approx(0.35)
    assert window_max_percent < lowest_lower_bound


def test_compressive_strain_bound_is_not_covered_by_barth_fixture(peer):
    """Barth et al. tabulate tensile limits only; the -0.30 % compressive edge is not benchmarked here."""
    assert "notes" in peer["references"]["barth2015"]
    assert "compressive" in peer["references"]["barth2015"]["notes"].lower()
    assert STRAIN_MIN_REVERSIBLE < 0


def test_solver_hotspot_and_tau_depend_physically_on_contact_resistivity():
    """rho_ct must actively govern R_radial, tau_L/R, radial shunting, and T_max."""
    res_5 = QuenchProtectionSolver(rho_ct=5.0).solve_quench_details(t_max=100.0)
    res_15 = QuenchProtectionSolver(rho_ct=15.0).solve_quench_details(t_max=100.0)
    res_45 = QuenchProtectionSolver(rho_ct=45.0).solve_quench_details(t_max=100.0)

    # Higher rho_ct -> higher R_radial -> shorter tau_L/R
    assert res_5["R_radial_Ohm"] < res_15["R_radial_Ohm"] < res_45["R_radial_Ohm"]
    assert res_5["tau_L_R_s"] > res_15["tau_L_R_s"] > res_45["tau_L_R_s"]

    # Higher rho_ct -> higher local bypass resistance -> less shunting -> higher T_max
    assert res_5["max_shunting_fraction"] > res_15["max_shunting_fraction"] > res_45["max_shunting_fraction"]
    assert res_5["T_max_K"] < res_15["T_max_K"] < res_45["T_max_K"]


def test_200K_ceiling_is_not_a_hardcoded_asymptote():
    """Nominal compact NI coil stays below 200 K, while high rho_ct genuinely exceeds 200 K."""
    res_15 = QuenchProtectionSolver(rho_ct=15.0).solve_quench_details(t_max=100.0)
    res_45 = QuenchProtectionSolver(rho_ct=45.0).solve_quench_details(t_max=100.0)
    assert res_15["T_max_K"] < T_MAX_BOUND
    assert res_15["safety_margin_K"] > 10.0
    assert res_45["T_max_K"] > T_MAX_BOUND


def test_committed_csv_and_summary_match_live_solver(summary):
    """Committed raw_simulation_data.csv and benchmark_summary.json match live ODE output."""
    solver = QuenchProtectionSolver()
    live = solver.solve_quench_details(t_max=100.0, num_points=500)
    df = pd.read_csv(RAW_CSV)

    assert float(df["hotspot_temperature_K"].max()) == pytest.approx(live["T_max_K"], rel=1e-4)
    assert summary["computed_nominal_quench_metrics"]["T_max_K"] == pytest.approx(live["T_max_K"], abs=0.05)
    assert summary["computed_nominal_quench_metrics"]["tau_L_R_s"] == pytest.approx(live["tau_L_R_s"], rel=1e-3)
    assert summary["computed_nominal_quench_metrics"]["MIITs_total_MA2_s"] == pytest.approx(
        live["MIITs_total_MA2_s"], rel=1e-3
    )


def test_sparc_tfmc_published_outcome_and_solver_reproduction(peer, summary):
    """Experimental counterpoint: fusion-scale 110 MJ NI TFMC is NOT passively self-protecting."""
    h = peer["references"]["hartwig2024_sparc_tfmc"]
    assert h["peak_field_on_conductor_T"] == pytest.approx(20.1)
    assert h["operating_temperature_K"] == 20
    assert h["magnetic_stored_energy_MJ"] == 110
    assert h["intentional_open_circuit_quench_terminal_current_kA"] == pytest.approx(31.5)
    assert "localized thermal damage" in h["quench_outcome_text"].lower()

    # Verify our same ODE solver reproduces failure (> 200 K) at SPARC TFMC scale
    tfmc_res = QuenchProtectionSolver.sparc_tfmc_benchmark().solve_quench_details(t_max=30.0)
    assert tfmc_res["T_max_K"] > T_MAX_BOUND
    assert summary["sparc_tfmc_fusion_scale_benchmark"]["within_200K_limit"] is False


def test_lacroix_nzpv_context_and_solver_nzpv_output(peer, summary):
    """Solver computes adiabatic NZPV (slow at 4.2 K/20 T vs. Lacroix 2022 77 K high-R_int tapes)."""
    l = peer["references"]["lacroix2022_nzpv"]
    assert l["max_nzpv_sample_Ag2_m_per_s"] == 6
    assert l["max_nzpv_sample_Ag2_current_A"] == 650

    nzpv = summary["computed_nominal_quench_metrics"]["adiabatic_nzpv_m_s"]
    assert 0.05 < nzpv < 1.0
    assert nzpv < l["max_nzpv_sample_Ag2_m_per_s"]
