"""Split a pickup group's rows into ordered sections by signalling header rows."""

from csa.read import GRONSAKER, MEJERI, NOTKOTT, PLANTOR

SECTION_HEADERS = (
    ("veggies", "Grönsaker", GRONSAKER),
    ("dairy", "Mejeri", MEJERI),
    ("meat", "Kött", NOTKOTT),
    ("plants", "Små Plantor", PLANTOR),
)

_HEADER_LOOKUP = {header.lower(): (key, label) for key, label, header in SECTION_HEADERS}


def is_empty_row_data(item):
    """True when a row has no total, no formula, and no family amounts or notes."""
    if item.has_total_formula:
        return False
    if item.total not in (None, ""):
        return False
    if any(a not in (None, "") for a in item.amounts):
        return False
    if any(n not in (None, "") for n in item.notes):
        return False
    return True


def header_band(item):
    """If item is a signalling header row, return (band_key, band_label), else None."""
    if not item.name or not is_empty_row_data(item):
        return None
    return _HEADER_LOOKUP.get(item.name.strip().lower())


def split_sections(items):
    """Split a group's items into ordered sections by signalling header rows.

    Returns a list of dicts:
        {"key": str, "label": str, "items": list[Item], "notices": list[str]}
    Rows before the first signalling header default to ("veggies", "Grönsaker").
    Empty-data rows inside a section (not themselves a known signalling header)
    are collected as section notices rather than orderable items.
    """
    sections = []
    by_key = {}
    current = None

    def _ensure(key, label):
        if key not in by_key:
            sec = {"key": key, "label": label, "items": [], "notices": []}
            by_key[key] = sec
            sections.append(sec)
        return by_key[key]

    for item in items:
        if not item.name:
            continue
        matched = header_band(item)
        if matched is not None:
            current = _ensure(*matched)
            continue
        if current is None:
            current = _ensure("veggies", "Grönsaker")
        if is_empty_row_data(item):
            current["notices"].append(item.name)
        else:
            current["items"].append(item)
    return sections
