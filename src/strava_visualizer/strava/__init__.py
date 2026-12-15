"""Strava API authentication and activity synchronization."""

from .auth import StravaAuthError, StravaCredentials, get_authenticated_client
from .sync import SyncResult, sync_strava

__all__ = [
    "StravaAuthError",
    "StravaCredentials",
    "SyncResult",
    "get_authenticated_client",
    "sync_strava",
]
