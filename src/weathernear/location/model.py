"""Where the forecast is for, and how sure we are about it."""
from dataclasses import asdict, dataclass
from typing import Optional

# Accuracy radius thresholds (metres) → quality shown to the user
PRECISE, GOOD, APPROX = 150, 1000, 5000
LOW_ACCURACY = APPROX          # above this the app suggests choosing the place by hand


@dataclass
class Location:
    lat: float
    lon: float
    source: str                        # "geoclue" | "last" (last fix, from settings) | "place" | "auto-place"
    accuracy: Optional[float] = None   # metres (radius); None for places picked by hand
    description: str = ""              # what GeoClue says about the fix, or the place name
    timestamp: Optional[int] = None    # unix seconds of the fix
    name: str = ""                     # display name (place name or reverse geocoded), may be empty
    nearby: str = ""                   # nearest town from the offline GeoNames list (display only)
    fix_accuracy: Optional[float] = None   # "auto-place": accuracy of the GeoClue fix that chose it

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: d.get(k) for k in ("lat", "lon", "source", "accuracy", "description", "timestamp", "name",
                                             "nearby", "fix_accuracy") if k in d})


def quality(accuracy):
    """'exact' (picked by hand), 'precise', 'good', 'approx', 'poor'."""
    if accuracy is None:
        return "exact"
    if accuracy <= PRECISE:
        return "precise"
    if accuracy <= GOOD:
        return "good"
    if accuracy <= APPROX:
        return "approx"
    return "poor"
