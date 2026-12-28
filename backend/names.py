"""Corrections to names from the data sources."""

import unicodedata

# ESPN's team code: the NBA's own three-letter code.
TEAM_CODES = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}


def without_accents(name):
    """"Luka Dončić" as "Luka Doncic", the way the season's own data writes it."""
    return "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
