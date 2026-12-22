"""Validated spherical distance calculations for advisory use only.

This module calculates great-circle distance on a spherical Earth. It does not
calculate a navigable route or account for currents, weather, restricted waters,
or vessel-specific operating constraints.
"""
from __future__ import annotations

import math

MEAN_EARTH_RADIUS_KM = 6371.0088
KILOMETRES_PER_NAUTICAL_MILE = 1.852


def _validate_coordinate(latitude: float, longitude: float, *, label: str) -> None:
    """Raise ValueError unless a coordinate is finite and within legal bounds."""
    if not math.isfinite(latitude) or not math.isfinite(longitude):
        raise ValueError(f"{label} latitude and longitude must be finite")
    if not -90.0 <= latitude <= 90.0:
        raise ValueError(f"{label} latitude must be between -90 and 90 degrees")
    if not -180.0 <= longitude <= 180.0:
        raise ValueError(f"{label} longitude must be between -180 and 180 degrees")


def haversine_distance_km(
    latitude1: float,
    longitude1: float,
    latitude2: float,
    longitude2: float,
) -> float:
    """Return great-circle distance in kilometres between two coordinates.

    Inputs are decimal degrees. This is a spherical distance estimate, not a
    navigable sea-route distance.
    """
    _validate_coordinate(latitude1, longitude1, label="Origin")
    _validate_coordinate(latitude2, longitude2, label="Destination")

    lat1, lon1, lat2, lon2 = map(
        math.radians, (latitude1, longitude1, latitude2, longitude2)
    )
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    a = (
        math.sin(delta_lat / 2.0) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2.0) ** 2
    )
    # Floating-point rounding can move a infinitesimally outside [0, 1].
    a = min(1.0, max(0.0, a))
    central_angle = 2.0 * math.asin(math.sqrt(a))
    return MEAN_EARTH_RADIUS_KM * central_angle


def haversine_distance_nm(
    latitude1: float,
    longitude1: float,
    latitude2: float,
    longitude2: float,
) -> float:
    """Return great-circle distance in nautical miles (1 nmi = 1.852 km)."""
    return haversine_distance_km(
        latitude1, longitude1, latitude2, longitude2
    ) / KILOMETRES_PER_NAUTICAL_MILE
