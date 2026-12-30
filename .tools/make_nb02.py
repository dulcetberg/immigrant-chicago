import json
from pathlib import Path

cells = []
def md(s): cells.append({"cell_type": "markdown", "id": f"c{len(cells):02d}", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "id": f"c{len(cells):02d}", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# 02 · A century of immigrant Chicago: who led each neighborhood, and how sure we are

Notebook 01 built foreign-born counts by country of birth for each community area and census. This one turns them into the story's numbers:

1. **The citywide curve:** what share of Chicagoans were born abroad, census by census.
2. **Who came:** each group's share of the city's immigrants over the century.
3. **Each neighborhood's largest group**, with two guards:
   - A community area with **fewer than 500 immigrants** is marked "few immigrants" and doesn't get a leader. A handful of people shouldn't decide a neighborhood's label.
   - A leader that beats the runner-up by **less than 20%** is marked "close". In the survey years (1970 to 2020-24) those counts are estimates, and a close race could go either way.
4. **Does any neighborhood keep its largest group** through all seven censuses?
5. **Neighborhood close-ups:** the top three groups, census by census, for neighborhoods known for a handover.
6. **How clustered each group was:** the share of a group living in its five most-favored community areas.

**Reminder:** 1920, 1930 and 1950 count only *white* immigrants, and 1930 leaves out Mexican immigrants entirely (the census counted "Mexican" as a race that year).

**To run:** Run All after notebook 01. It only reads `results/` and takes a few seconds.
""")

code(r"""
import os
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

pd.set_option("display.width", 200)
pd.set_option("display.max_rows", 200)
pd.set_option("display.max_columns", 30)

ROOT = Path(os.environ.get("IMM_ROOT", Path.home() / "immigrant-chicago"))
RES = ROOT / "results"

# ---- settings ----
YEARS = ["1920", "1930", "1950", "1970", "1990", "2000", "2020-24"]
WHITE_ONLY = {"1920", "1930", "1950"}
MIN_FB = 500          # fewer immigrants than this: no leader named
CLOSE = 1.20          # leader must beat the runner-up by 20% or it's "close"
MIN_COVER = 0.80      # community areas less covered than this by that year's tracts: no data
CLOSEUPS = ["Lower West Side", "South Lawndale", "Albany Park", "Uptown", "West Ridge", "Armour Square",
            "Humboldt Park", "Rogers Park", "Edgewater", "Bridgeport"]
# ------------------

fb = pd.read_csv(RES / "ca_foreign_born_by_group.csv", dtype={"year": str})
# Leftovers are never a neighborhood's "largest group": "Other & not reported", and places the Census
# didn't break into countries ("Africa: country not listed" and so on).
fb["leftover"] = (fb.group == "Other & not reported") | fb.group.str.endswith("country not listed")
pop = pd.read_csv(RES / "ca_population.csv", dtype={"year": str})
areas = gpd.read_file(RES / "community_areas.gpkg")
print(fb.shape, pop.shape, len(areas))
""")

md(r"""
## 1 · The citywide curve
""")

code(r"""
city = pop.groupby("year")[["pop", "foreign_born"]].sum().reindex(YEARS)
city["share"] = city.foreign_born / city["pop"]
city["counts"] = ["white foreign-born" if y in WHITE_ONLY else "all foreign-born" for y in city.index]
print(city.assign(pop=city["pop"].round(-3), foreign_born=city.foreign_born.round(-3),
                  share=(city.share * 100).round(1)).to_string())
""")

md(r"""
## 2 · Who came: each group's share of the city's immigrants
""")

code(r"""
g = fb.groupby(["year", "group"]).n.sum().unstack(0).reindex(columns=YEARS).fillna(0)
shares = g / g.sum()
order = shares.max(axis=1).sort_values(ascending=False).index
print((shares.loc[order] * 100).round(1).to_string())
""")

md(r"""
## 3 · Each neighborhood's largest group

For every community area and census: the largest group, its count, the runner-up, and a status. The status is one of these:
- **leader:** at least 500 immigrants, and the top group beats the runner-up by 20% or more.
- **close:** at least 500 immigrants, but the top two groups are within 20% of each other.
- **few immigrants:** fewer than 500.
- **no data:** the year's tracts cover less than 80% of the community area.

Leftovers never count as a leader: "Other & not reported", and the places the Census didn't break into countries ("Africa: country not listed" and so on). They aren't one group.
""")

code(r"""
f = fb[~fb.leftover].sort_values("n", ascending=False)
top2 = f.groupby(["year", "ca"]).head(2).copy()
top2["rank"] = top2.groupby(["year", "ca"]).cumcount() + 1
w = top2.pivot_table(index=["year", "ca"], columns="rank", values=["group", "n"], aggfunc="first")
w.columns = [f"{a}{b}" for a, b in w.columns]
lead = w.reset_index().rename(columns={"group1": "leader", "n1": "leader_n", "group2": "runner_up", "n2": "runner_up_n"})
lead = lead.merge(pop[["year", "ca", "ca_num", "pop", "foreign_born", "coverage"]], on=["year", "ca"], how="right")

def status(r):
    if r.coverage < MIN_COVER:
        return "no data"
    if not (r.foreign_born >= MIN_FB):
        return "few immigrants"
    if r.leader_n < CLOSE * r.runner_up_n:
        return "close"
    return "leader"
lead["status"] = lead.apply(status, axis=1)
lead["margin"] = lead.leader_n / lead.runner_up_n

print(lead.pivot_table(index="status", columns="year", values="ca", aggfunc="count").reindex(columns=YEARS).fillna(0).astype(int).to_string())
named = lead[lead.status == "leader"]
counts = named.pivot_table(index="leader", columns="year", values="ca", aggfunc="count").reindex(columns=YEARS).fillna(0).astype(int)
print("\nCommunity areas each country leads (clear leaders only):")
print(counts.loc[counts.max(axis=1).sort_values(ascending=False).index].to_string())
""")

md(r"""
### Check: every 2020-24 leader and close race

Every community area in 2020-24 with a clear leader or a close race, with counts and the runner-up, so each claim in the story can be checked before it's written.
""")

code(r"""
cols = ["ca", "foreign_born", "leader", "leader_n", "runner_up", "runner_up_n", "margin", "status"]
a = lead[(lead.year == "2020-24") & lead.status.isin(["leader", "close"])].sort_values(["leader", "leader_n"], ascending=[True, False])
print(a[cols].round(2).to_string(index=False))
""")

md(r"""
## 4 · Does any neighborhood keep its largest group?

Only censuses where the community area has a clear leader count. A neighborhood "kept" its group if the same group leads in every census where it has one.
""")

code(r"""
seq = named.pivot(index="ca", columns="year", values="leader").reindex(columns=YEARS)
seq["censuses with a leader"] = seq[YEARS].notna().sum(axis=1)
seq["different leaders"] = seq[YEARS].nunique(axis=1)
print(seq["different leaders"].value_counts().sort_index().rename("community areas").to_string())
kept = seq[(seq["different leaders"] == 1) & (seq["censuses with a leader"] >= 4)]
print(f"\nkept one leader across 4+ censuses: {len(kept)}")
print(kept.to_string())
print("\nmost changes:")
print(seq.sort_values(["different leaders", "censuses with a leader"], ascending=False).head(10).to_string())
""")

md(r"""
## 5 · Neighborhood close-ups

The top three groups in each census, with counts and the share of the whole neighborhood born in that country group.
""")

code(r"""
fx = fb[~fb.leftover].merge(pop[["year", "ca", "pop"]], on=["year", "ca"])
fx["pct_of_people"] = fx.n / fx["pop"] * 100
for ca in CLOSEUPS:
    t = fx[fx.ca == ca].sort_values("n", ascending=False).groupby("year").head(3)
    t = t.assign(txt=t.group + " " + t.n.round(-1).astype(int).map("{:,}".format) + " (" + t.pct_of_people.round(1).astype(str) + "%)")
    rows = t.groupby("year").txt.apply(" | ".join).reindex(YEARS)
    p = pop[pop.ca == ca].set_index("year").reindex(YEARS)
    print(f"\n=== {ca} ===")
    for y in YEARS:
        print(f"  {y:8} pop {p.loc[y, 'pop']:>9,.0f}  foreign-born {p.loc[y, 'foreign_born']:>7,.0f}   {rows[y] if isinstance(rows[y], str) else ''}")
""")

md(r"""
## 6 · How clustered was each group?

The share of each group's Chicago residents who lived in its five most-favored community areas, for groups with at least 5,000 people in the city that year. High means a few strong enclaves; low means spread across the city.
""")

code(r"""
def top5(d):
    return d.nlargest(5).sum() / d.sum()
big = g.where(g >= 5000)
clu = fb[~fb.leftover].groupby(["group", "year"]).n.apply(top5).unstack().reindex(columns=YEARS)
clu = clu.where(big.reindex(clu.index).notna())
print((clu.dropna(how="all") * 100).round(0).to_string())
""")

md(r"""
## 7 · Map check: largest group by census
""")

code(r"""
groups_shown = counts.index.tolist()
cmap = plt.get_cmap("tab20")
colors = {gname: cmap(i % 20) for i, gname in enumerate(groups_shown)}
fig, axes = plt.subplots(1, len(YEARS), figsize=(3.1 * len(YEARS), 5))
for ax, y in zip(axes, YEARS):
    d = areas.merge(lead[lead.year == y], on="ca")
    for st, col in (("few immigrants", "#dddddd"), ("no data", "#aaaaaa"), ("close", "#f2f2f2")):
        if (d.status == st).any():
            d[d.status == st].plot(ax=ax, color=col, edgecolor="white", linewidth=0.3)
    dl = d[d.status == "leader"]
    dl.plot(ax=ax, color=[colors[x] for x in dl.leader], edgecolor="white", linewidth=0.3)
    ax.set_title(y, fontsize=10); ax.set_axis_off()
handles = [plt.Rectangle((0, 0), 1, 1, color=colors[k]) for k in groups_shown]
fig.legend(handles, groups_shown, loc="lower center", ncol=7, fontsize=7, frameon=False)
plt.tight_layout(rect=(0, 0.12, 1, 1)); plt.show()
""")

md(r"""
## 8 · Save results
""")

code(r"""
lead.to_csv(RES / "ca_leaders.csv", index=False)
city.to_csv(RES / "city_share_by_year.csv")
shares.loc[order].to_csv(RES / "group_shares_by_year.csv")
clu.to_csv(RES / "group_clustering.csv")
print("saved:", *sorted(p.name for p in RES.iterdir()))
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3 (ipykernel)", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
root = Path(__file__).resolve().parents[1]
(root / "notebooks" / "02-leaders-and-closeups.ipynb").write_text(json.dumps(nb, indent=1))
print("wrote notebooks/02-leaders-and-closeups.ipynb with", len(cells), "cells")
