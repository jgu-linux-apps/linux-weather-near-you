"""Forecast sources. Only Open-Meteo is active; a second source (MET Norway) plugs in here once
its terms of service are accepted by the user. Sources are never mixed: each gives its own Forecast."""
from .openmeteo import OpenMeteo

PROVIDERS = {OpenMeteo.id: OpenMeteo}
PRIMARY = OpenMeteo.id
