"""Country-name harmonisation between the Findex report and the IMF FAS file."""
import re
import unicodedata
from collections import defaultdict


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[\u2019'`]", "", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _first(n):
    return norm(str(n).split(",")[0])


# Findex names (normalised) that cannot be matched by rule -> exact FAS name
ALIASES = {
    "congo dem rep": "Congo, Democratic Republic of the",
    "congo rep": "Congo, Republic of",
    "hong kong sar china": "Hong Kong Special Administrative Region, People's Republic of China",
    "lao pdr": "Lao People's Democratic Republic",
    "viet nam": "Vietnam",
    "czechia": "Czech Republic",
}


def match_to_fas(findex_names, fas_names):
    """Return {findex_name: fas_name or None}. Rule: alias, exact, else unique match on text before the first comma."""
    fas_names = list(fas_names)
    full = {norm(n): n for n in fas_names}
    first = defaultdict(list)
    for n in fas_names:
        first[_first(n)].append(n)
    out = {}
    for e in findex_names:
        k = norm(e)
        if k in ALIASES and ALIASES[k] in fas_names:
            out[e] = ALIASES[k]
        elif k in full:
            out[e] = full[k]
        else:
            c = first.get(_first(e), [])
            out[e] = c[0] if len(c) == 1 else None
    return out
