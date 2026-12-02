"""Exercise tests (module 01, step 6). Delete the `pytestmark` line to start the exercise."""

from __future__ import annotations

import pytest

from acme_crm.health import risk_band

pytestmark = pytest.mark.skip(reason="exercise: delete this line, then implement risk_band()")


@pytest.mark.parametrize(
    ("score", "band"),
    [(0, "high"), (39, "high"), (40, "medium"), (69, "medium"), (70, "low"), (100, "low")],
)
def test_risk_band_boundaries(score, band):
    assert risk_band(score) == band


def test_risk_band_rejects_out_of_range():
    with pytest.raises(ValueError):
        risk_band(101)
