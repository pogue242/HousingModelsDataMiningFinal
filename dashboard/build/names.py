import re

MODEL_TYPES = [
    ("main", "p_ar+ens_xs", "Main model (national trend + local average of 3 models)", "Main model",
     "A national trend shared by every area, plus each area's own adjustment: the average of three local views (two LightGBM, one ridge)."),
    ("lgbm_rel", "p_ar+lgbm_rel", "National trend + one LightGBM", "Trend + LightGBM",
     "The national trend plus one LightGBM model trained on each area's gap from the national average."),
    ("ar_ridge", "p_ar+ridge_xs", "National trend + ridge regression", "Trend + ridge",
     "The national trend plus a ridge regression's view of how the area differs from the average."),
    ("ar", "p_ar", "National trend only", "National trend",
     "A regression on recent 1, 3 and 12-month changes; its average over all areas is the same for every area at a date."),
    ("lgbm", "p_lgbm", "LightGBM alone (one model, no national part)", "LightGBM alone",
     "One gradient-boosted tree model on every feature, with no separate national trend."),
    ("natcombo", "p_nat_combo", "Averaged national + main model", "Local + AR/economy national",
     "The main model's local part with a national part that averages the AR and an economy model."),
    ("nosplit", "p_ridge+lgbm", "No split: ridge + LightGBM", "No split",
     "Ridge and LightGBM on the full change, averaged, with no separate national part."),
    ("arima", "p_arima110", "ARIMA per zip", "ARIMA", "An ARIMA(1,1,0) fitted to each zip's own monthly history."),
    ("sarima", "p_sarima", "Seasonal ARIMA per zip", "Seasonal ARIMA", "A seasonal ARIMA(1,1,0)(1,0,0)12 on each zip's unsmoothed history."),
    ("sarimax", "p_sarimax", "SARIMAX per zip", "SARIMAX",
     "Seasonal ARIMA plus mortgage rate, unemployment and county jobs; it carries the 2020 unemployment jump forward and forecasts a crash."),
    ("mom", "p_momentum", "Momentum: repeat the last 12 months", "Momentum",
     "The simplest forecast: next year's change equals last year's. Any useful model has to beat it."),
    ("mean", "p_mean", "Training average (the same change for every area)", "Training average",
     "The average 12-month change in the training data, used for every area."),
    ("zero", "p_zero", "Always 0% (no change)", "Always 0%", "Forecasts no change at all."),
]
MODEL_COL = {k: c for k, c, *_ in MODEL_TYPES}
COL_MODEL = {c: k for k, c, *_ in MODEL_TYPES}

FAMILIES = [
    ("Averaged national part", ["natcombo"]),
    ("Main model and its parts", ["main", "lgbm_rel", "ar_ridge", "ar"]),
    ("One model, no national / local split", ["nosplit", "lgbm"]),
    ("Time-series models per zip", ["sarima", "arima", "sarimax"]),
    ("Simple baselines", ["mom", "mean", "zero"]),
]
FAMILY = {k: f for f, ks in FAMILIES for k in ks}


def model_name(col):
    for k, c, n, s, d in MODEL_TYPES:
        if c == col:
            return k, n, s, d
    return None


_SERIES = {"all": "home value", "sfr": "single-family value", "condo": "condo value", "rent": "rent"}
_WHO = {"": "Own", "met": "Metro", "cty": "County", "us": "US"}
_FEAT = {
    "State": "State", "lst_inventory_yoy": "Listings: inventory change over a year",
    "lst_dom": "Listings: days on market", "lst_price_cut": "Listings: share with a price cut",
    "mac_cpi_yoy": "Inflation (CPI, 12 months)", "mac_mort30": "30-year mortgage rate",
    "mac_mort30_chg12": "Mortgage rate change over 12 months", "mac_ppi_lumber_yoy": "Lumber prices, 12-month change",
    "mac_term_spread": "Term spread (10-year minus 3-month rate)", "mac_unrate": "Unemployment rate",
    "mac_unrate_chg12": "Unemployment rate change over 12 months", "mac_us_permits_yoy": "US building permits, 12-month change",
    "msup_permits_3y_pc": "Metro permits per person, last 3 years", "sup_log_pop": "Population (log)",
    "sup_permits_1u_pc": "Single-unit permits per person", "sup_permits_3y_pc": "Permits per person, last 3 years",
    "sup_pop_growth": "Population growth", "rel_all_vs_us": "Home value vs the US level",
    "rel_sfr_vs_metro": "Single-family value vs its metro", "rel_sfr_vs_us": "Single-family value vs the US level",
    "rel_all_vs_metro": "Home value vs its metro", "x_rent_yield": "Rent yield (rent ÷ price)",
}
_STAT = {"vol12": "volatility over 12 months", "acc3": "acceleration over 3 months", "dd36": "distance from 3-year peak"}


def feature_name(f):
    if f in _FEAT:
        return _FEAT[f]
    m = re.fullmatch(r"(?:(met|cty|us)_)?(all|sfr|condo|rent)_r(\d+)", f)
    if m:
        who, ser, n = m.group(1) or "", m.group(2), m.group(3)
        return f"{_WHO[who]} {_SERIES[ser]}: {n}-month change"
    m = re.fullmatch(r"(?:(met|cty|us)_)?(all|sfr|condo|rent)_(\w+)", f)
    if m and m.group(3) in _STAT:
        return f"{_WHO[m.group(1) or '']} {_SERIES[m.group(2)]}: {_STAT[m.group(3)]}"
    for p, w in (("acs_", "Census: "), ("hh_", "Households: "), ("sch_", "Schools: "), ("seda_", "Schools: "),
                 ("lst_", "Listings: "), ("mac_", "Economy: "), ("sup_", "Supply: "), ("msup_", "Metro supply: ")):
        if f.startswith(p):
            return w + f[len(p):].replace("_", " ")
    return f.replace("_", " ")
