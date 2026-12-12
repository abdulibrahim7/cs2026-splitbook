"""Two boundaries for exchanging a debrief without exposing the database."""
import csv
from abc import ABC, abstractmethod
from io import StringIO

from domain import Entry


class TimingCSV:
    """Adapter for sector, reference, driver rows from a timing sheet."""

    @staticmethod
    def parse(track, mode, text):
        try:
            rows = list(csv.reader(StringIO(text.strip()), skipinitialspace=True, strict=True))
        except csv.Error as exc:
            raise ValueError("Malformed CSV.") from exc
        if (len(rows) != 4 or rows[0] != ["sector", "reference", "driver"]
                or any(len(r) != 3 for r in rows)
                or [r[0] for r in rows[1:]] != ["1", "2", "3"]):
            raise ValueError("Use sector,reference,driver and one row each for 1, 2 and 3.")
        return Entry(track=track, mode=mode, reference=[r[1] for r in rows[1:]],
                     driver=[r[2] for r in rows[1:]])


class Report(ABC):
    # Template Method. A single order and common arithmetic for either file type.
    def render(self, item):
        heading = f"{item['track']} / {item['status'].upper()} / {item['mode']}"
        lines = [self.title(heading), ""]
        for s in item["sectors"]:
            lines.append(self.line(f"S{s['number']}   {s['reference_ms']/1000:.3f} s to "
                                   f"{s['driver_ms']/1000:.3f} s   "
                                   f"({s['delta_ms']/1000:+.3f} s, {s['percent']:+.2f}%)"))
        target = f"Sector {item['focus']}" if item["focus"] else "No time lost"
        lines.extend(["", f"Net difference {item['total_ms']/1000:+.3f} s",
                      "", f"Review focus: {target}"])
        return "\n".join(lines) + "\n"

    @abstractmethod
    def title(self, text): ...

    @abstractmethod
    def line(self, text): ...


class TextReport(Report):
    def title(self, text):
        return text + "\n" + "=" * len(text)

    def line(self, text):
        return text


class MarkdownReport(Report):
    def title(self, text):
        from html import escape
        return "# " + escape(text)

    def line(self, text):
        return "- " + text
