"""Turn free-text job locations into ISO country codes and a remote flag."""

from __future__ import annotations

import re

COUNTRIES = {
    "US": ["united states", "united states of america", "usa", "u.s.", "u.s.a.", "us"],
    "CA": ["canada"], "GB": ["united kingdom", "uk", "u.k.", "england", "scotland", "wales", "great britain", "northern ireland"],
    "IE": ["ireland"], "DE": ["germany", "deutschland"], "FR": ["france"], "NL": ["netherlands", "the netherlands", "holland"],
    "BE": ["belgium"], "LU": ["luxembourg"], "CH": ["switzerland"], "AT": ["austria"], "ES": ["spain"], "PT": ["portugal"],
    "IT": ["italy"], "SE": ["sweden"], "NO": ["norway"], "DK": ["denmark"], "FI": ["finland"], "IS": ["iceland"],
    "PL": ["poland"], "CZ": ["czech republic", "czechia"], "SK": ["slovakia"], "HU": ["hungary"], "RO": ["romania"],
    "BG": ["bulgaria"], "GR": ["greece"], "HR": ["croatia"], "RS": ["serbia"], "SI": ["slovenia"], "UA": ["ukraine"],
    "LT": ["lithuania"], "LV": ["latvia"], "EE": ["estonia"], "TR": ["turkey", "türkiye", "turkiye"], "CY": ["cyprus"],
    "MT": ["malta"], "IL": ["israel"], "AE": ["united arab emirates", "uae"], "SA": ["saudi arabia"], "QA": ["qatar"],
    "EG": ["egypt"], "MA": ["morocco"], "NG": ["nigeria"], "KE": ["kenya"], "ZA": ["south africa"], "GH": ["ghana"],
    "IN": ["india"], "PK": ["pakistan"], "BD": ["bangladesh"], "LK": ["sri lanka"], "NP": ["nepal"],
    "CN": ["china", "mainland china", "prc"], "HK": ["hong kong", "hong kong sar"], "TW": ["taiwan"], "JP": ["japan"],
    "KR": ["south korea", "korea", "republic of korea"], "SG": ["singapore"], "MY": ["malaysia"], "TH": ["thailand"],
    "VN": ["vietnam", "viet nam"], "PH": ["philippines"], "ID": ["indonesia"], "AU": ["australia"], "NZ": ["new zealand"],
    "KW": ["kuwait"], "BH": ["bahrain"], "OM": ["oman"], "JO": ["jordan"],
    "MX": ["mexico", "méxico"], "BR": ["brazil", "brasil"], "AR": ["argentina"], "CL": ["chile"], "CO": ["colombia"],
    "PE": ["peru"], "UY": ["uruguay"], "CR": ["costa rica"], "PR": ["puerto rico"],
}

US_STATES = {
    "AL": "alabama", "AK": "alaska", "AZ": "arizona", "AR": "arkansas", "CA": "california", "CO": "colorado",
    "CT": "connecticut", "DE": "delaware", "DC": "district of columbia", "FL": "florida", "GA": "georgia",
    "HI": "hawaii", "ID": "idaho", "IL": "illinois", "IN": "indiana", "IA": "iowa", "KS": "kansas",
    "KY": "kentucky", "LA": "louisiana", "ME": "maine", "MD": "maryland", "MA": "massachusetts", "MI": "michigan",
    "MN": "minnesota", "MS": "mississippi", "MO": "missouri", "MT": "montana", "NE": "nebraska", "NV": "nevada",
    "NH": "new hampshire", "NJ": "new jersey", "NM": "new mexico", "NY": "new york", "NC": "north carolina",
    "ND": "north dakota", "OH": "ohio", "OK": "oklahoma", "OR": "oregon", "PA": "pennsylvania", "RI": "rhode island",
    "SC": "south carolina", "SD": "south dakota", "TN": "tennessee", "TX": "texas", "UT": "utah", "VT": "vermont",
    "VA": "virginia", "WA": "washington", "WV": "west virginia", "WI": "wisconsin", "WY": "wyoming",
}
AU_STATES = ["new south wales", "victoria", "queensland", "western australia", "south australia",
             "tasmania", "australian capital territory", "northern territory"]
CA_PROVINCES = {"ON": "ontario", "QC": "quebec", "BC": "british columbia", "AB": "alberta", "MB": "manitoba",
                "NS": "nova scotia", "SK": "saskatchewan", "NB": "new brunswick"}

CITIES = {
    "US": ["washington dc", "washington d.c.", "tysons", "reston", "mclean", "san francisco", "sf", "bay area", "sf bay area", "new york", "nyc", "new york city", "seattle", "los angeles",
           "palo alto", "mountain view", "menlo park", "sunnyvale", "san jose", "santa clara", "redwood city",
           "san mateo", "cupertino", "boston", "cambridge, ma", "austin", "chicago", "denver", "boulder", "atlanta",
           "washington, dc", "arlington", "pittsburgh", "san diego", "irvine", "miami", "philadelphia", "portland",
           "salt lake city", "raleigh", "durham", "nashville", "dallas", "houston", "phoenix", "bellevue", "redmond",
           "kirkland", "detroit", "ann arbor", "minneapolis", "columbus", "st. louis", "brooklyn", "hoboken"],
    "CA": ["toronto", "vancouver", "montreal", "montréal", "ottawa", "waterloo", "calgary", "edmonton"],
    "GB": ["london", "manchester", "edinburgh", "cambridge, uk", "oxford", "bristol", "belfast", "glasgow"],
    "IE": ["dublin", "cork"], "DE": ["berlin", "munich", "münchen", "hamburg", "frankfurt", "cologne", "stuttgart"],
    "FR": ["paris", "lyon", "grenoble", "nice"], "NL": ["amsterdam", "rotterdam", "eindhoven", "utrecht", "the hague"],
    "CH": ["zurich", "zürich", "geneva", "lausanne", "basel"], "ES": ["madrid", "barcelona", "valencia"],
    "PT": ["lisbon", "porto"], "IT": ["milan", "rome", "turin"], "SE": ["stockholm", "gothenburg"], "DK": ["copenhagen"],
    "NO": ["oslo"], "FI": ["helsinki"], "PL": ["warsaw", "krakow", "kraków", "wroclaw"], "CZ": ["prague", "brno"],
    "AT": ["vienna"], "BE": ["brussels"], "IL": ["tel aviv", "haifa", "jerusalem", "herzliya"],
    "AE": ["dubai", "abu dhabi"], "IN": ["bangalore", "bengaluru", "hyderabad", "pune", "chennai", "mumbai", "delhi",
           "new delhi", "gurgaon", "gurugram", "noida", "kolkata", "ahmedabad"],
    "SG": [], "JP": ["tokyo", "osaka", "kyoto"], "KR": ["seoul"], "CN": ["beijing", "shanghai", "shenzhen", "hangzhou"],
    "TW": ["taipei", "hsinchu"], "AU": ["sydney", "melbourne", "brisbane", "perth", "canberra"],
    "NZ": ["auckland", "wellington"], "BR": ["são paulo", "sao paulo", "rio de janeiro"], "MX": ["mexico city", "guadalajara"],
    "AR": ["buenos aires"], "KW": ["kuwait city"], "IS": ["reykjavik", "reykjavík"],
    "SA": ["riyadh", "jeddah", "ksa"], "CO": ["bogota", "bogotá", "medellin", "medellín"],
}

_NAME_TO_CC: dict[str, str] = {}
for cc, names in COUNTRIES.items():
    for n in names:
        _NAME_TO_CC[n] = cc
for cc, names in CITIES.items():
    for n in names:
        _NAME_TO_CC.setdefault(n, cc)
for name in US_STATES.values():
    _NAME_TO_CC.setdefault(name, "US")
for name in CA_PROVINCES.values():
    _NAME_TO_CC.setdefault(name, "CA")
for name in AU_STATES:
    _NAME_TO_CC.setdefault(name, "AU")

_REMOTE = re.compile(r"(?i)\b(remote|anywhere|distributed|work from home|wfh)\b")
_SPLIT = re.compile(r"\s*(?:;|\||/| or |\n|•)\s*")


def parse(locations: list[str]) -> tuple[list[str], bool]:
    """Return (sorted ISO country codes, remote flag) for a job's location strings."""
    found: set[str] = set()
    remote = False
    for loc in locations:
        if not loc:
            continue
        if _REMOTE.search(loc):
            remote = True
        for part in _SPLIT.split(loc):
            cc = _country_of(part)
            if cc:
                found.add(cc)
    return sorted(found), remote


def _country_of(part: str) -> str | None:
    p = re.sub(r"(?i)\b(remote|hybrid|on-?site|office|hq)\b", " ", part)
    p = re.sub(r"[()\[\]]", " ", p).strip(" -–,.")
    if not p:
        return None
    low = p.lower()
    if low in _NAME_TO_CC:
        return _NAME_TO_CC[low]
    # Workday-style "US CA Santa Clara" / "US, CA, Santa Clara" / "USA - Remote".
    first_word = re.split(r"[\s,\-–]+", low, maxsplit=1)[0]
    if first_word in ("us", "usa"):
        return "US"
    pieces = [x.strip() for x in re.split(r"[,\-–]", p) if x.strip()]
    if not pieces:
        return None
    # A known city decides first ("Berlin, DE" is Germany, not Delaware).
    first = pieces[0].lower()
    joined2 = ", ".join(pieces[:2]).lower()
    for key in (joined2, first):
        if key in _NAME_TO_CC and key not in US_STATES.values():
            return _NAME_TO_CC[key]
    # Then the last component: country name, US state or province code.
    for piece in reversed(pieces):
        low = piece.lower()
        if low in _NAME_TO_CC:
            return _NAME_TO_CC[low]
        up = piece.upper()
        if up in US_STATES:
            return "US"
        if up in CA_PROVINCES:
            return "CA"
        if len(up) == 2 and up in COUNTRIES:
            return up
    # Last resort: a country name anywhere in the string.
    for name, cc in _NAME_TO_CC.items():
        if len(name) > 3 and name in COUNTRIES.get(cc, []) and re.search(rf"\b{re.escape(name)}\b", low):
            return cc
    return None
