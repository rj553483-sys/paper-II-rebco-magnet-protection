"""Peer-reviewed benchmark fixture checks for Paper II.

Loads `data/peer_benchmarks.json` (verified published reference values with DOIs)
and compares the Paper II solver and reported claims against them.

Design rule: these tests assert ground truth, including documented discrepancies.
A test that records a discrepancy is asserting the discrepancy still exists as
audited; it is NOT a claim that the solver agrees with the published result.
"""

import json
from pathlib import Path

import numpy as np
import pytest

from src.solver import QuenchProtectionSolver
from src.utils import STRAIN_MAX_REVERSIBLE, STRAIN_MIN_REVERSIBLE, T_MAX_BOUND

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "peer_benchmarks.json"


@pytest.fixture(scope="module")
def peer():
    with open(FIXTURE) as f:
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


def test_solver_hotspot_is_independent_of_contact_resistivity(peer):
    """Audit finding: rho_ct is stored but never used in simulate_quench_transient."""
    curves = []
    for rho in (5.0, 15.0, 45.0):
        _, _, T = QuenchProtectionSolver(rho_ct=rho).simulate_quench_transient()
        curves.append(T)
    assert np.array_equal(curves[0], curves[1])
    assert np.array_equal(curves[1], curves[2])


def test_solver_hotspot_asymptotically_approaches_200K_limit():
    """Audit finding: T(t) = 4.2 + (200 - 4.2) * (1 - exp(-t / (0.6 tau))) rises monotonically toward 200 K."""
    t, _, T = QuenchProtectionSolver().simulate_quench_transient(t_max=10.0, num_points=500)
    assert np.all(np.diff(T) > 0)
    assert T.max() == pytest.approx(T[-1])
    assert 199.0 < T.max() < T_MAX_BOUND
    # The reported 185.0 K is the solver value near t = 3.85 s, not the trajectory maximum.
    assert np.interp(3.85, t, T) == pytest.approx(185.0, abs=0.1)
    assert T.max() > 185.0 + 10.0


def test_reported_185K_is_not_a_solver_peak():
    csv = ROOT / "data" / "raw_simulation_data.csv"
    import pandas as pd
    d = pd.read_csv(csv)
    assert d["hotspot_temperature_K"].max() > 199.0
    assert d["hotspot_temperature_K"].is_monotonic_increasing


def test_sparc_tfmc_published_outcome_is_localized_damage(peer):
    """Experimental counterpoint: fusion-scale NI TFMC was not passively self-protecting."""
    h = peer["references"]["hartwig2024_sparc_tfmc"]
    assert h["peak_field_on_conductor_T"] == pytest.approx(20.1)
    assert h["operating_temperature_K"] == 20
    assert h["magnetic_stored_energy_MJ"] == 110
    assert h["intentional_open_circuit_quench_terminal_current_kA"] == pytest.approx(31.5)
    assert "localized thermal damage" in h["quench_outcome_text"]
    assert "not universal" in peer["references"]["korsun2025"]["finding_text"]


def test_paper_ii_operating_temperature_differs_from_sparc_tfmc(peer):
    """Paper II screens 20 T at 4.2 K; SPARC TFMC operated at 20 K. Documented, not a failure."""
    claims = peer["paper_II_claims_under_comparison"]
    assert claims["operating_temperature_K"] == pytest.approx(4.2)
    assert peer["references"]["hartwig2024_sparc_tfmc"]["operating_temperature_K"] == 20
    assert claims["baseline_field_T"] == pytest.approx(20.0)


def test_paper_ii_has_no_nzpv_output(peer):
    """NZPV is a standard quench metric in the literature; the solver does not compute it."""
    assert peer["references"]["lacroix2022_nzpv"]["max_nzpv_sample_Ag2_m_per_s"] == pytest.approx(6.0)
    solver = QuenchProtectionSolver()
    assert not hasattr(solver, "nzpv")
    cols = (ROOT / "data" / "raw_simulation_data.csv").read_text().splitlines()[0].lower()
    assert "nzpv" not in cols
