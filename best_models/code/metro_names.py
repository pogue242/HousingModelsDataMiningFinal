import pandas as pd


def _split(name):
    city, _, states = str(name).rpartition(", ")
    return city, states.split("-")[0]


def cbsa_to_short(full_names, short_names):
    by_state = {}
    for s in pd.unique(pd.Series(list(short_names)).dropna()):
        c, st = _split(s)
        by_state.setdefault(st, []).append((c, s))
    out = {}
    for f in pd.unique(pd.Series(list(full_names)).dropna()):
        city, st = _split(f)
        best = None
        for c, s in by_state.get(st, []):
            if city == c or city.startswith(c + "-") or city.startswith(c + "/"):
                if best is None or len(c) > len(best[0]):
                    best = (c, s)
        if best:
            out[f] = best[1]
    return out
