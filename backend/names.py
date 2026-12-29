"""Corrections to names from the data sources."""

import unicodedata

# ESPN's team code: the NBA's own three-letter code.
TEAM_CODES = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}


def without_accents(name):
    """"Luka Dončić" as "Luka Doncic", the way the season's own data writes it."""
    return "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))


CODES = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN", "Charlotte Hornets": "CHA",
    "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE", "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN",
    "Detroit Pistons": "DET", "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP",
    "New York Knicks": "NYK", "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS",
}
# Names teams no longer use. Today's logo does not suit them, so the app shows the code instead.
FORMER_CODES = {
    "Baltimore Bullets": "BAL", "Buffalo Braves": "BUF", "Capital Bullets": "CAP", "Charlotte Bobcats": "CHA",
    "Chicago Packers": "CHP", "Chicago Stags": "CHS", "Chicago Zephyrs": "CHZ", "Cincinnati Royals": "CIN",
    "Fort Wayne Pistons": "FTW", "Indianapolis Jets": "INJ", "Indianapolis Olympians": "INO",
    "Kansas City Kings": "KCK", "Kansas City-Omaha Kings": "KCO", "Kansas City–Omaha Kings": "KCO",
    "Milwaukee Hawks": "MLH", "Minneapolis Lakers": "MNL", "New Jersey Nets": "NJN", "New Orleans Hornets": "NOH",
    "New Orleans Jazz": "NOJ", "New Orleans/Oklahoma City Hornets": "NOK", "New York Knickerbockers": "NYK",
    "New York Nets": "NYN", "Philadelphia Warriors": "PHW", "Providence Steamrollers": "PRO", "Rochester Royals": "ROC",
    "San Diego Clippers": "SDC", "San Diego Rockets": "SDR", "San Francisco Warriors": "SFW", "Seattle SuperSonics": "SEA",
    "St. Louis Bombers": "STB", "St. Louis Hawks": "STL", "Syracuse Nationals": "SYR", "Tri-Cities Blackhawks": "TRI",
    "Vancouver Grizzlies": "VAN", "Washington Bullets": "WSB", "Washington Capitols": "WSC",
}


def code(team):
    """The three letters for a team by any name it has used."""
    return CODES.get(team) or FORMER_CODES[team]


def badge(team):
    """The code to show in place of a logo, or None for a team that still has this name.

    A player traded mid-season has several teams, "A / B", and the last one counts.
    """
    return FORMER_CODES.get(team.split(" / ")[-1])


def initials(team):
    """A short badge for a college without a logo here: "CCNY" stays, "Holy Cross" is "HC"."""
    words = [w for w in team.replace("(", " ").replace(")", " ").split() if w[0].isupper()]
    return team if team.isupper() and len(team) <= 4 else "".join(w[0] for w in words)[:3] if len(words) > 1 else team[:3].upper()
