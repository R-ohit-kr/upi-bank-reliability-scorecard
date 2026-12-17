# %% [markdown]
# # UPI Bank Reliability Scorecard: analysis
# Run from the project root:  python scripts/04_analysis.py
# In VS Code each "# %%" block runs as a notebook cell (Run Cell), so you can go step by step.
#
# Inputs : data/clean/upi_top50_remitter_monthly.csv  (made by 02_clean.py)
# Outputs: outputs/charts/*.png, outputs/scorecard.csv, outputs/tiers.csv,
#          outputs/forecast.csv, outputs/spikes.csv, outputs/findings.md

# %% 1. Setup
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # save charts to files, no window needed
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.holtwinters import ExponentialSmoothing

OUT = Path("outputs")
CHARTS = OUT / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)

df = pd.read_csv("data/clean/upi_top50_remitter_monthly.csv", parse_dates=["month_date"])
df = df.sort_values(["bank_name", "month_date"])
LATEST = df["month_date"].max()
print(f"{len(df)} rows, {df['bank_name'].nunique()} banks, {df['month_date'].min():%b %Y} to {LATEST:%b %Y}")

# Wallets and card issuers (Tri O Tech, MobiKwik, HDFC Credit Card) are not banks and
# report almost no technical declines, so we leave them out of the bank comparisons.
banks = df[df["bank_type"] != "Non-bank (PPI / card)"].copy()

plt.rcParams.update({"figure.dpi": 120, "axes.spines.top": False, "axes.spines.right": False})
findings = []                              # plain-English lines for outputs/findings.md


# %% 2. EDA: how fast is UPI growing, and how reliable is it overall?
monthly = banks.groupby("month_date").agg(volume_mn=("total_volume_mn", "sum"),
                                          failed_mn=("failed_txn_mn", "sum"))
monthly["weighted_td_pct"] = 100 * monthly["failed_mn"] / monthly["volume_mn"]

fig, ax1 = plt.subplots(figsize=(10, 4.5))
ax1.plot(monthly.index, monthly["volume_mn"] / 1000, color="#2a6fdb", lw=2)
ax1.set_ylabel("Payments sent by top 50 banks (billions)")
ax2 = ax1.twinx()
ax2.plot(monthly.index, monthly["weighted_td_pct"], color="#d9534f", lw=1.5)
ax2.set_ylabel("Technical decline % (volume weighted)", color="#d9534f")
ax1.set_title("UPI volume keeps climbing while technical failures fall")
fig.tight_layout(); fig.savefig(CHARTS / "01_volume_and_td_trend.png"); plt.close(fig)

first, last = monthly.iloc[0], monthly.iloc[-1]
findings.append(f"Monthly UPI payments from the top 50 banks grew from {first.volume_mn/1000:.1f} bn "
                f"({monthly.index[0]:%b %Y}) to {last.volume_mn/1000:.1f} bn ({LATEST:%b %Y}), "
                f"about {last.volume_mn/first.volume_mn:.1f} times.")
findings.append(f"The volume-weighted technical decline rate went from {first.weighted_td_pct:.2f}% "
                f"to {last.weighted_td_pct:.2f}%.")


# %% 3. EDA: market share of the biggest banks (top 5 in the latest month + "Others")
latest = banks[banks["month_date"] == LATEST]
top5 = latest.nlargest(5, "total_volume_mn")["bank_name"].tolist()
share = (banks.assign(group=np.where(banks["bank_name"].isin(top5), banks["bank_name"], "Others"))
              .pivot_table(index="month_date", columns="group", values="total_volume_mn", aggfunc="sum"))
share = share.div(share.sum(axis=1), axis=0) * 100
share = share[top5 + ["Others"]]

fig, ax = plt.subplots(figsize=(10, 4.5))
ax.stackplot(share.index, share.T.values, labels=share.columns, alpha=0.9)
ax.set_ylabel("% of top 50 volume"); ax.set_ylim(0, 100)
ax.set_title("Share of UPI payments sent: top 5 banks vs the rest")
ax.legend(loc="upper left", bbox_to_anchor=(1, 1), frameon=False)
fig.tight_layout(); fig.savefig(CHARTS / "02_market_share_top5.png"); plt.close(fig)

findings.append(f"In {LATEST:%b %Y} the top 5 senders ({', '.join(top5)}) handled "
                f"{100 - share['Others'].iloc[-1]:.0f}% of top 50 volume.")


# %% 4. EDA: heatmap of technical decline % for the 20 biggest banks
big20 = latest.nlargest(20, "total_volume_mn")["bank_name"].tolist()
heat = (banks[banks["bank_name"].isin(big20)]
        .pivot_table(index="bank_name", columns="month_date", values="td_pct")
        .reindex(big20))
fig, ax = plt.subplots(figsize=(12, 6))
im = ax.imshow(heat.values, aspect="auto", cmap="Reds", vmin=0, vmax=np.nanpercentile(heat.values, 97))
ax.set_yticks(range(len(heat.index)), heat.index, fontsize=8)
xt = range(0, heat.shape[1], 6)
ax.set_xticks(list(xt), [heat.columns[i].strftime("%b %y") for i in xt], fontsize=8)
fig.colorbar(im, ax=ax, label="TD %")
ax.set_title("Technical decline % by month, 20 biggest banks (darker = more failures)")
fig.tight_layout(); fig.savefig(CHARTS / "03_td_heatmap_top20.png"); plt.close(fig)


# %% 5. EDA: technical decline % by bank type (last 12 months)
last12 = banks[banks["month_date"] > LATEST - pd.DateOffset(months=12)]
order = last12.groupby("bank_type")["td_pct"].median().sort_values().index
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.boxplot([last12.loc[last12["bank_type"] == t, "td_pct"] for t in order],
           tick_labels=order, showfliers=False)
ax.set_ylabel("TD % (bank-months)"); ax.tick_params(axis="x", rotation=20)
ax.set_title("Technical decline % by bank type, last 12 months")
fig.tight_layout(); fig.savefig(CHARTS / "04_td_by_bank_type.png"); plt.close(fig)

type_td = (last12.groupby("bank_type")[["failed_txn_mn", "total_volume_mn"]].sum()
                 .assign(weighted_td=lambda t: 100 * t.failed_txn_mn / t.total_volume_mn)
                 .sort_values("weighted_td"))
findings.append("Last 12 months, volume-weighted TD % by type: " +
                ", ".join(f"{t} {v:.2f}%" for t, v in type_td["weighted_td"].items()) + ".")


# %% 6. Reliability score (0 to 100), last 6 months
# Same idea as the SQL view v_scorecard, written in pandas:
#   60% TD level (lower is better), 25% debit reversal success (higher is better),
#   15% TD trend vs the 6 months before (falling is better).
# Each part becomes a percentile rank (0 to 1) so different scales can be added.
last6 = banks[banks["month_date"] > LATEST - pd.DateOffset(months=6)]
prev6 = banks[(banks["month_date"] > LATEST - pd.DateOffset(months=12)) &
              (banks["month_date"] <= LATEST - pd.DateOffset(months=6))]

def weighted_td(g):
    return 100 * g["failed_txn_mn"].sum() / g["total_volume_mn"].sum()

score = last6.groupby(["bank_name", "bank_type"]).apply(
    lambda g: pd.Series({
        "months": len(g),
        "volume_6m_mn": g["total_volume_mn"].sum(),
        "td_6m_pct": weighted_td(g),
        # skip reversal values flagged as suspect in cleaning
        "dr_success_6m_pct": g.loc[~g["dr_success_suspect"], "debit_reversal_success_pct"].mean(),
    }), include_groups=False).reset_index()
prev_td = prev6.groupby("bank_name").apply(weighted_td, include_groups=False).rename("td_prev_6m_pct")
score = score.merge(prev_td, on="bank_name", how="left")
score["td_change"] = (score["td_6m_pct"] - score["td_prev_6m_pct"]).fillna(0)

# only banks present all 6 months with reversal data
score = score[(score["months"] == 6) & score["dr_success_6m_pct"].notna()].copy()

score["p_td"] = score["td_6m_pct"].rank(pct=True, ascending=False)
score["p_dr"] = score["dr_success_6m_pct"].rank(pct=True)
score["p_trend"] = score["td_change"].rank(pct=True, ascending=False)
score["reliability_score"] = (100 * (0.60 * score["p_td"] + 0.25 * score["p_dr"]
                                     + 0.15 * score["p_trend"])).round(1)
score = score.sort_values("reliability_score", ascending=False).reset_index(drop=True)
score.insert(0, "rank", score.index + 1)
score.drop(columns=["p_td", "p_dr", "p_trend"]).round(3).to_csv(OUT / "scorecard.csv", index=False)
print(score[["rank", "bank_name", "td_6m_pct", "dr_success_6m_pct", "reliability_score"]].head(10)
      .to_string(index=False))

top3 = ", ".join(score["bank_name"].head(3))
bottom3 = ", ".join(score["bank_name"].tail(3))
findings.append(f"Reliability score ({len(score)} banks, {(LATEST - pd.DateOffset(months=5)):%b}–{LATEST:%b %Y}): "
                f"top 3 are {top3}; bottom 3 are {bottom3}.")

# Bar chart of the score
fig, ax = plt.subplots(figsize=(8, 10))
colors = np.where(score["reliability_score"] >= 70, "#2e9e5b",
                  np.where(score["reliability_score"] >= 40, "#f0ad4e", "#d9534f"))
ax.barh(score["bank_name"][::-1], score["reliability_score"][::-1], color=colors[::-1])
ax.set_xlabel("Reliability score (0 to 100)"); ax.tick_params(axis="y", labelsize=7)
ax.set_title(f"UPI reliability scorecard, last 6 months to {LATEST:%b %Y}")
fig.tight_layout(); fig.savefig(CHARTS / "05_reliability_scorecard.png"); plt.close(fig)


# %% 7. Does fast growth hurt reliability? (growth vs TD scatter + correlation)
vol_now = last6.groupby("bank_name")["total_volume_mn"].sum()
vol_year_ago = banks[(banks["month_date"] > LATEST - pd.DateOffset(months=18)) &
                     (banks["month_date"] <= LATEST - pd.DateOffset(months=12))] \
               .groupby("bank_name")["total_volume_mn"].sum()
score["yoy_growth_pct"] = score["bank_name"].map(100 * (vol_now / vol_year_ago - 1))
g = score.dropna(subset=["yoy_growth_pct"])
corr = g["yoy_growth_pct"].corr(g["td_6m_pct"], method="spearman")

fig, ax = plt.subplots(figsize=(8, 5))
ax.scatter(g["yoy_growth_pct"], g["td_6m_pct"], s=np.sqrt(g["volume_6m_mn"]) * 2, alpha=0.6)
for _, r in g.nlargest(6, "volume_6m_mn").iterrows():
    ax.annotate(r["bank_name"], (r["yoy_growth_pct"], r["td_6m_pct"]), fontsize=7)
ax.set_xlabel("Volume growth vs same 6 months last year (%)"); ax.set_ylabel("TD % last 6 months")
ax.set_title(f"Growth vs failures (Spearman correlation {corr:.2f}; bubble = volume)")
fig.tight_layout(); fig.savefig(CHARTS / "06_growth_vs_td.png"); plt.close(fig)
findings.append(f"Growth vs technical declines: Spearman correlation {corr:.2f} across {len(g)} banks, "
                f"so faster growth goes with {'no clear change in' if abs(corr) < 0.2 else ('slightly more' if corr < 0.4 else 'more')} failures.")


# %% 8. ML 1: K-means tiers
# Features per bank over the last 12 months: average TD, how much TD jumps around (std),
# and debit reversal success. Scaled first because K-means uses distances.
# Reversal values flagged as suspect in cleaning are left out, same as in the score.
# Growth is NOT a feature: tiers are about reliability, and growth vs failures is its own
# question (section 7). With growth in, the Gold/Silver split depended on how growth was
# capped (one fast grower, slice +445%, could take a cluster to itself); the Watch tier
# was the same either way. yoy_growth_pct is kept in tiers.csv for reference only.
feat = (last12.assign(dr_clean=last12["debit_reversal_success_pct"].where(~last12["dr_success_suspect"]))
              .groupby("bank_name").agg(
                  avg_td=("td_pct", "mean"), td_std=("td_pct", "std"),
                  dr_success=("dr_clean", "mean"), months=("td_pct", "size")))
# banks in the top 50 all 12 months and in the score (so tiers and score cover the same banks)
feat = feat[feat["months"] >= 12].join(score.set_index("bank_name")["yoy_growth_pct"]).dropna()
X = StandardScaler().fit_transform(feat[["avg_td", "td_std", "dr_success"]])

# Elbow method: inertia (within-cluster spread) for k = 1..8; pick where the drop flattens
inertia = [KMeans(n_clusters=k, n_init=10, random_state=42).fit(X).inertia_ for k in range(1, 9)]
fig, ax = plt.subplots(figsize=(6, 4))
ax.plot(range(1, 9), inertia, marker="o")
ax.set_xlabel("k (number of tiers)"); ax.set_ylabel("Inertia"); ax.set_title("Elbow method")
fig.tight_layout(); fig.savefig(CHARTS / "07_kmeans_elbow.png"); plt.close(fig)

# The sharpest bend is at k=2, which splits off exactly the Watch banks from the rest.
# k=3 keeps that split and divides the rest into Gold / Silver, which is more useful to report.
K = 3
km = KMeans(n_clusters=K, n_init=10, random_state=42).fit(X)
feat["cluster"] = km.labels_
# Name clusters by their average TD: lowest TD = Gold
names = feat.groupby("cluster")["avg_td"].mean().rank().map({1: "Gold", 2: "Silver", 3: "Watch"})
feat["tier"] = feat["cluster"].map(names)
feat.round(3).to_csv(OUT / "tiers.csv")
tier_counts = feat["tier"].value_counts()
findings.append("K-means (k=3) tiers: " + ", ".join(f"{t} {tier_counts.get(t, 0)} banks"
                                                   for t in ["Gold", "Silver", "Watch"]) +
                f". Watch tier: {', '.join(feat[feat.tier == 'Watch'].index[:8])}.")


# %% 9. ML 2: Holt-Winters volume forecast for the 10 biggest banks
# Hold back the last 6 months, train on the rest, measure error (MAPE), then refit on
# everything and forecast the next 3 months.
def mape(actual, pred):
    return float(np.mean(np.abs((actual - pred) / actual)) * 100)

rows, errors = [], []
for bank in latest.nlargest(10, "total_volume_mn")["bank_name"]:
    s = (banks[banks["bank_name"] == bank].set_index("month_date")["total_volume_mn"]
         .asfreq("MS").interpolate())       # monthly series, fill any gap
    if len(s) < 30:
        continue
    model = lambda y: ExponentialSmoothing(y, trend="add", damped_trend=True,
                                           seasonal="mul", seasonal_periods=12).fit()
    # (statsmodels may print a ConvergenceWarning for some banks; the hold-out MAPE tells us if the fit is still good)
    train, test = s[:-6], s[-6:]
    err = mape(test.values, model(train).forecast(6).values)
    errors.append(err)
    fc = model(s).forecast(3)
    for d, v in fc.items():
        rows.append({"bank_name": bank, "month_date": d.date(), "forecast_volume_mn": round(v, 1),
                     "holdout_mape_pct": round(err, 2)})

forecast = pd.DataFrame(rows)
forecast.to_csv(OUT / "forecast.csv", index=False)
findings.append(f"Holt-Winters 3-month volume forecast for the top 10 banks: average hold-out error "
                f"(MAPE) {np.mean(errors):.1f}%, range {min(errors):.1f}% to {max(errors):.1f}%.")

# Chart for the biggest bank
big = forecast["bank_name"].iloc[0]
hist = banks[banks["bank_name"] == big].set_index("month_date")["total_volume_mn"]
fc = forecast[forecast["bank_name"] == big].set_index(pd.to_datetime(forecast.loc[forecast.bank_name == big, "month_date"]))
fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(hist.index, hist / 1000, label="Actual")
ax.plot(fc.index, fc["forecast_volume_mn"] / 1000, "--o", label="Forecast")
ax.set_ylabel("Payments sent (billions)"); ax.legend(frameon=False)
ax.set_title(f"{big}: next 3 months forecast (Holt-Winters)")
fig.tight_layout(); fig.savefig(CHARTS / "08_forecast_top_bank.png"); plt.close(fig)


# %% 10. Failure spikes: TD more than 2x the bank's median TD of the 12 months before
banks["td_median_prev_12"] = (banks.groupby("bank_name")["td_pct"]
                              .transform(lambda s: s.shift(1).rolling(12, min_periods=6).median()))
spikes = banks[(banks["td_pct"] > 2 * banks["td_median_prev_12"]) & (banks["td_pct"] >= 0.5)]
spikes = spikes.assign(times_normal=(spikes["td_pct"] / spikes["td_median_prev_12"]).round(1))
spikes = spikes.sort_values("failed_txn_mn", ascending=False)
spikes[["month_date", "bank_name", "bank_type", "td_pct", "td_median_prev_12", "times_normal",
        "failed_txn_mn"]].round({"td_median_prev_12": 3, "failed_txn_mn": 3}).to_csv(OUT / "spikes.csv", index=False)

worst = spikes.iloc[0]
findings.append(f"{len(spikes)} spike bank-months found. Biggest by failed payments: {worst.bank_name} in "
                f"{worst.month_date:%b %Y}, TD {worst.td_pct:.2f}% ({worst.times_normal}x normal), "
                f"about {worst.failed_txn_mn:.0f} million failed payments.")
per_month = spikes.groupby("month_date").size().sort_values(ascending=False).head(3)
findings.append("Months with the most banks spiking at once: " +
                ", ".join(f"{d:%b %Y} ({n})" for d, n in per_month.items()) +
                " (many banks at once usually means a network-wide or NPCI-side issue).")


# %% 11. Save findings
text = "# Key findings (auto-generated by scripts/04_analysis.py)\n\n" + \
       "\n".join(f"- {f}" for f in findings) + "\n"
(OUT / "findings.md").write_text(text, encoding="utf-8")
print("\n" + text)
