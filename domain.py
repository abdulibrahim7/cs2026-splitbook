"""Pure comparison rules. Only the input boundary knows about decimal seconds."""
from decimal import Decimal
from fractions import Fraction
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Seconds = Annotated[Decimal, Field(gt=0, le=3600, decimal_places=3, allow_inf_nan=False)]
Lap = tuple[Seconds, Seconds, Seconds]
Track = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=65,
                                       pattern=r"^[^\r\n\t]+$")]
Mode = Literal["seconds", "percent"]


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    track: Track
    reference: Lap
    driver: Lap
    mode: Mode = "seconds"


# Strategy. Use exact values when comparing very close sectors.
def by_seconds(loss_ms, reference_ms):
    return loss_ms


def by_percent(loss_ms, reference_ms):
    return Fraction(loss_ms, reference_ms)


RANKINGS = {"seconds": by_seconds, "percent": by_percent}


def compare(entry: Entry) -> dict:
    rank = RANKINGS[entry.mode]
    sectors = []
    best, focus = 0, None
    for number, (ref, driver) in enumerate(zip(entry.reference, entry.driver), 1):
        ref_ms, driver_ms = int(ref * 1000), int(driver * 1000)
        loss = driver_ms - ref_ms
        score = rank(loss, ref_ms)
        if score > best:  # A tie keeps the first sector. Gains never become targets.
            best, focus = score, number
        sectors.append(dict(number=number, reference_ms=ref_ms, driver_ms=driver_ms,
                            delta_ms=loss, percent=round(100 * loss / ref_ms, 3)))
    return dict(track=entry.track, mode=entry.mode, sectors=sectors, focus=focus,
                total_ms=sum(row["delta_ms"] for row in sectors))


class Conflict(Exception):
    pass


# State. Each current state decides which action it permits.
class Open:
    name = "open"

    def apply(self, action):
        if action == "review":
            return Reviewed()
        raise Conflict("An open debrief must be reviewed before it can be reopened.")


class Reviewed:
    name = "reviewed"

    def apply(self, action):
        if action == "reopen":
            return Open()
        raise Conflict("This debrief is already reviewed.")


STATES = {"open": Open(), "reviewed": Reviewed()}
