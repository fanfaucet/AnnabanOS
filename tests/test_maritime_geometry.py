import math

import pytest

from maritime_advisory.geometry import (
    haversine_distance_km,
    haversine_distance_nm,
)


def test_same_coordinate_has_zero_distance():
    assert haversine_distance_km(0, 0, 0, 0) == pytest.approx(0.0)
    assert haversine_distance_nm(0, 0, 0, 0) == pytest.approx(0.0)


def test_one_degree_longitude_at_equator_has_expected_spherical_distance():
    # With the documented mean Earth radius, this is approximately 111.195 km.
    assert haversine_distance_km(0, 0, 0, 1) == pytest.approx(111.195, abs=0.01)
    assert haversine_distance_nm(0, 0, 0, 1) == pytest.approx(60.04, abs=0.02)


def test_distance_is_symmetric():
    forward = haversine_distance_km(51.5074, -0.1278, 1.3521, 103.8198)
    reverse = haversine_distance_km(1.3521, 103.8198, 51.5074, -0.1278)
    assert forward == pytest.approx(reverse, rel=1e-12)


@pytest.mark.parametrize(
    "coordinates",
    [
        (91, 0, 0, 0),
        (-91, 0, 0, 0),
        (0, 181, 0, 0),
        (0, -181, 0, 0),
        (0, 0, 91, 0),
        (0, 0, 0, 181),
    ],
)
def test_invalid_coordinate_bounds_are_rejected(coordinates):
    with pytest.raises(ValueError):
        haversine_distance_km(*coordinates)


@pytest.mark.parametrize(
    "coordinates",
    [
        (math.nan, 0, 0, 0),
        (0, math.inf, 0, 0),
        (0, 0, -math.inf, 0),
    ],
)
def test_non_finite_coordinates_are_rejected(coordinates):
    with pytest.raises(ValueError):
        haversine_distance_km(*coordinates)
