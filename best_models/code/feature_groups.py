GROUPS = {
    "own": ["sfr_", "condo_", "all_", "rent_", "x_"],
    "parent": ["us_", "met_", "cty_", "rel_"],
    "macro": ["mac_"],
    "supply": ["sup_", "msup_"],
    "listings": ["lst_"],
    "schools": ["sch_"],
    "acs": ["acs_"],
    "hh": ["hh_"],
}


def keep_to_drop(keep: list[str]) -> list[str]:
    bad = set(keep) - set(GROUPS)
    if bad:
        raise SystemExit(f"unknown feature groups {bad}; choose from {list(GROUPS)}")
    return [p for g, ps in GROUPS.items() if g not in keep for p in ps]
