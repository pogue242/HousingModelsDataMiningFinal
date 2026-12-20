"""Small helpers shared by the EDA notebooks in each dataset folder."""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 60)
pd.set_option("display.max_rows", 120)
pd.set_option("display.float_format", "{:,.3f}".format)


def missing_report(df, zero_as_missing=()):
    """Missing share per column. Columns in zero_as_missing also count 0 as missing."""
    out = pd.DataFrame({
        "dtype": df.dtypes.astype(str),
        "missing_pct": df.isna().mean() * 100,
        "n_unique": df.nunique(),
    })
    for c in zero_as_missing:
        out.loc[c, "missing_pct"] = (df[c].isna() | (df[c] == 0)).mean() * 100
    return out.sort_values("missing_pct", ascending=False)


def redundant_columns(df, corr_threshold=0.95, sample=200_000):
    """Constant columns, near-constant columns, duplicate columns and highly correlated numeric pairs."""
    df = df.sample(min(len(df), sample), random_state=0)
    top_share = df.apply(lambda s: s.value_counts(normalize=True, dropna=False).iloc[0])
    constant = top_share[top_share == 1].index.tolist()
    near_constant = top_share[(top_share >= 0.99) & (top_share < 1)].index.tolist()
    dupes = df.T.duplicated()
    duplicate = dupes[dupes].index.tolist()
    corr = df.select_dtypes("number").corr().abs()
    upper = corr.where(np.triu(np.ones(corr.shape, dtype=bool), k=1)).stack()
    high_corr = upper[upper >= corr_threshold].sort_values(ascending=False)
    print("constant:", constant)
    print("near-constant (>=99% one value):", near_constant)
    print("duplicate columns:", duplicate)
    print(f"numeric pairs with |pearson| >= {corr_threshold}:")
    print(high_corr.to_string() if len(high_corr) else "  none")


def summary_stats(df, cols):
    """Mean, median, mode, std, skew and range for the given columns."""
    rows = {}
    for c in cols:
        s = df[c].dropna()
        rows[c] = {"count": len(s), "mean": s.mean(), "median": s.median(),
                   "mode": s.mode().iloc[0] if len(s) else np.nan, "std": s.std(),
                   "skew": s.skew(), "min": s.min(), "max": s.max()}
    return pd.DataFrame(rows).T


def outlier_report(df, cols):
    """IQR fences on each column: share of rows outside 1.5*IQR and 3*IQR, plus tails."""
    rows = {}
    for c in cols:
        s = df[c].dropna()
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        rows[c] = {"p1": s.quantile(0.01), "q1": q1, "q3": q3, "p99": s.quantile(0.99), "max": s.max(),
                   "pct_out_1.5iqr": ((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).mean() * 100,
                   "pct_out_3iqr": ((s < q1 - 3 * iqr) | (s > q3 + 3 * iqr)).mean() * 100,
                   "max_over_p99": s.max() / s.quantile(0.99) if s.quantile(0.99) else np.nan}
    return pd.DataFrame(rows).T.sort_values("max_over_p99", ascending=False)


def target_correlations(df, target, sample=300_000):
    """Pearson and Spearman of every numeric column against the raw and the log target."""
    df = df.select_dtypes("number").sample(min(len(df), sample), random_state=0)
    y = df.pop(target)
    log_y = np.log(y)
    out = pd.DataFrame({
        "pearson_price": df.corrwith(y),
        "pearson_logprice": df.corrwith(log_y),
        "spearman_price": df.corrwith(y, method="spearman"),
    })
    return out.reindex(out.spearman_price.abs().sort_values(ascending=False).index)


def compare_target_transforms(y):
    """Skew and kurtosis of the target under common transforms, with histograms.

    Box-Cox is fitted, so its lambda shows which power the data wants (0 = log, 0.5 = sqrt).
    """
    y = y[y > 0].dropna()
    y_bc, lam = stats.boxcox(y)
    y_yj, lam_yj = stats.yeojohnson(y)
    variants = {"raw": y, "sqrt": np.sqrt(y), "log (ln)": np.log(y), "log10": np.log10(y),
                "log1p": np.log1p(y), f"boxcox (lambda={lam:.3f})": y_bc,
                f"yeo-johnson (lambda={lam_yj:.3f})": y_yj}
    table = pd.DataFrame({k: {"skew": stats.skew(v), "excess_kurtosis": stats.kurtosis(v)}
                          for k, v in variants.items()}).T
    fig, axes = plt.subplots(1, len(variants), figsize=(4 * len(variants), 3))
    for ax, (k, v) in zip(axes, variants.items()):
        ax.hist(v, bins=100)
        ax.set_title(k, fontsize=9)
    plt.tight_layout()
    plt.show()
    return table


def corr_heatmap(df, method, title, sample=200_000):
    """Correlation matrix heatmap of the numeric columns."""
    df = df.select_dtypes("number").sample(min(len(df), sample), random_state=0)
    corr = df.corr(method=method)
    fig, ax = plt.subplots(figsize=(0.45 * len(corr) + 3, 0.45 * len(corr) + 2))
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)), corr.columns, rotation=90, fontsize=8)
    ax.set_yticks(range(len(corr)), corr.columns, fontsize=8)
    fig.colorbar(im, ax=ax, shrink=0.7)
    ax.set_title(title)
    plt.tight_layout()
    plt.show()


def eta_squared(df, target, cols):
    """Share of target variance explained by each categorical column's group means (missing is its own group)."""
    y = df[target]
    return pd.Series({c: 1 - (y - y.groupby(df[c].astype(str)).transform("mean")).var() / y.var() for c in cols},
                     name="eta_squared").sort_values(ascending=False)
