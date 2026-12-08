"""Which rows belong to vegetables, dairy and meat, and plants."""

import re

from csa.read import GRONSAKER, MEJERI, NOTKOTT, PLANTOR

# A row whose whole text is this means the band is over for the season.
# A product description that merely contains the words does not.
_SEASON_ENDED = re.compile(
    r"^(slut för säsong(en)?|säsong(en)?( är)? slut)\.?$",
    re.IGNORECASE,
)

# Legacy 3-band layout kept for generate.py / test_structure.py compatibility.
BANDS = (
    ("Veggies", "before", MEJERI),
    ("Dairy & Meat", MEJERI, PLANTOR),
    ("Plants", PLANTOR, None),
)

# Prototype 4-band layout driven by signalling header rows in column A.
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


def items_in_band(items, start, end):
    """Rows in one band, or None when the band is over for the season."""
    sliced = _slice(items, start, end)
    if any(_is_season_ended(item.name) for item in sliced):
        return None
    return sliced


def _slice(items, start, end):
    start_at = 0
    end_at = len(items)
    if start != "before":
        found = _find(items, start)
        start_at = found if found is not None else len(items)
    if end is not None:
        found = _find(items, end)
        end_at = found if found is not None else len(items)
    return items[start_at:end_at]


def _find(items, name):
    for index, item in enumerate(items):
        if item.name == name:
            return index
    return None


def _is_season_ended(name):
    collapsed = re.sub(r"\s+", " ", name.strip()).lower()
    return _SEASON_ENDED.match(collapsed) is not None
