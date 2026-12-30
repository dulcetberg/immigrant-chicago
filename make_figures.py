"""Dark figures for the bergstromgis.com page, built from notebooks 01 and 02's saved results.

Run after notebook 02:   ~/miniconda3/envs/geo/bin/python make_figures.py
Writes figures/handover_map_dark.png, curve_dark.png, who_dark.png, closeups_dark.png
and hero_dark.png (1200x630 card). An optional argument sends the output to another folder.

One color system everywhere, by world region of birth (validated all-pairs on the dark background):
blue = Europe & Canada, orange = Mexico & Latin America, aqua = Asia, aqua with hatching = Africa.
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "figures"
OUT.mkdir(parents=True, exist_ok=True)
UTM = 26916
CREDIT = "Brian Bergstrom  ·  December 2026  ·  bergstromgis.com"
SOURCE = "Data: IPUMS NHGIS, University of Minnesota (census tract tables and boundaries); U.S. Census Bureau; City of Chicago"

# bergstromgis.com brand tokens
BG, TEXT, SUB, MUTED, LAND = "#120D0B", "#F1E7D6", "#D8CAB4", "#B4A28C", "#2A201B"
NOLEAD = "#4a3d35"                     # community area with no clear leader
BLUE, ORANGE, AQUA = "#338ced", "#e76624", "#00a888"
REGION_COLOR = {"Europe & Canada": BLUE, "Latin America": ORANGE, "Asia": AQUA, "Africa": AQUA}
HALO = [pe.withStroke(linewidth=3, foreground=BG)]
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TEXT, "axes.edgecolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.labelcolor": MUTED,
                     "hatch.color": BG, "hatch.linewidth": 1.6})

YEARS = ["1920", "1930", "1950", "1970", "1990", "2000", "2020-24"]
XPOS = {"1920": 1920, "1930": 1930, "1950": 1950, "1970": 1970, "1990": 1990, "2000": 2000, "2020-24": 2022}
WHITE_ONLY = {"1920", "1930", "1950"}
# Every country is its own group (notebook 01); region is only the map color family.
_REG = pd.read_csv(RES / "group_regions.csv").set_index("group").region.to_dict()


def region(group):
    r = _REG.get(group, "Europe & Canada")
    return r if r in ("Latin America", "Asia", "Africa") else "Europe & Canada"


def footer(fig, y=0.015, what="Map"):
    fig.text(0.04, y, SOURCE + f"\n{what} by " + CREDIT, fontsize=9.5, color=MUTED, va="bottom", linespacing=1.5)


def clean_axes(ax):
    ax.set_facecolor(BG)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(LAND)
    ax.tick_params(length=0)
    ax.grid(axis="y", color=LAND, linewidth=0.8)
    ax.set_axisbelow(True)


# ---- shared data -------------------------------------------------------------------------------
areas = gpd.read_file(RES / "community_areas.gpkg").to_crs(UTM)
lead = pd.read_csv(RES / "ca_leaders.csv", dtype={"year": str})
fb = pd.read_csv(RES / "ca_foreign_born_by_group.csv", dtype={"year": str})
pop = pd.read_csv(RES / "ca_population.csv", dtype={"year": str})
city = pd.read_csv(RES / "city_share_by_year.csv", dtype={"year": str}).set_index("year").reindex(YEARS)
lead["region"] = lead.leader.map(region)


def leader_map(ax, year, labels=False):
    d = areas.merge(lead[lead.year == year], on="ca")
    nodata = d[d.status == "no data"]
    if len(nodata):
        nodata.plot(ax=ax, facecolor=BG, edgecolor=LAND, linewidth=0.6)
    d[d.status.isin(["close", "few immigrants"])].plot(ax=ax, color=NOLEAD, edgecolor=BG, linewidth=0.5)
    for reg, col in REGION_COLOR.items():
        part = d[(d.status == "leader") & (d.region == reg)]
        if len(part):
            part.plot(ax=ax, facecolor=col, edgecolor=BG, linewidth=0.5, hatch="////" if reg == "Africa" else None)
    if labels:
        for name, txt, dx, dy in (("Armour Square", "Chinatown", 2600, 0), ("Lower West Side", "Pilsen", -2400, 1300),
                                  ("Albany Park", "Albany Park", -4200, -1800), ("Uptown", "Uptown", 4200, 900)):
            p = areas[areas.ca == name].geometry.iloc[0].representative_point()
            ax.annotate(txt, (p.x, p.y), (p.x + dx, p.y + dy), fontsize=7.5, color=TEXT, ha="center",
                        path_effects=HALO, arrowprops=dict(arrowstyle="-", color=TEXT, lw=0.6))
    x0, y0, x1, y1 = areas.total_bounds
    ax.set_xlim(x0 - 500, x1 + 500)
    ax.set_ylim(y0 - 500, y1 + 500)
    ax.set_axis_off()
    ax.set_aspect("equal")


def legend_handles(include_nodata=True):
    h = [mpatches.Patch(facecolor=BLUE, label="Europe or Canada"),
         mpatches.Patch(facecolor=ORANGE, label="Latin America"),
         mpatches.Patch(facecolor=AQUA, label="Asia"),
         mpatches.Patch(facecolor=AQUA, hatch="////", edgecolor=BG, label="Africa"),
         mpatches.Patch(facecolor=NOLEAD, label="No clear leader, or\nfewer than 500\nimmigrants")]
    if include_nodata:
        h.append(mpatches.Patch(facecolor=BG, edgecolor=LAND, label="Not yet covered by\ncensus tracts"))
    return h


# ---- 1. hero map: largest group by census ------------------------------------------------------
fig = plt.figure(figsize=(9, 9.3), facecolor=BG)
fig.text(0.04, 0.975, "Chicago's neighborhoods, handed down", fontsize=19, fontweight="bold", va="top")
fig.text(0.04, 0.943, "The country where each community area's largest immigrant group was born, colored by world region",
         fontsize=11.5, color=SUB, va="top")
w, h = 0.225, 0.31
for i, y in enumerate(YEARS):
    r, c = divmod(i, 4)
    ax = fig.add_axes([0.03 + c * 0.24, 0.555 - r * 0.395, w, h])
    leader_map(ax, y, labels=(y == "2020-24"))
    ax.set_title(y + ("\nwhite immigrants only" if y in WHITE_ONLY else "\n "), fontsize=11, color=TEXT,
                 fontweight="bold", linespacing=1.3)
    if y == "1930":
        ax.text(0.5, -0.02, "Mexican-born not counted", transform=ax.transAxes, fontsize=8, color=MUTED, ha="center")
lax = fig.add_axes([0.75, 0.16, 0.24, 0.31]); lax.set_axis_off()
lax.legend(handles=legend_handles(), loc="center left", frameon=False, fontsize=9.5, labelcolor=TEXT,
           handlelength=1.6, handleheight=1.4, labelspacing=1.0, title="Largest group's\ncountry of birth is in",
           title_fontproperties={"size": 10, "weight": "bold"}).get_title().set_color(TEXT)
fig.text(0.04, 0.12, "Each census was moved from its own tract lines onto today's 77 community areas. 1910, 1940, 1960 and 1980 have no\n"
         "comparable tract counts by country. Puerto Ricans are US citizens by birth and aren't counted as immigrants.",
         fontsize=9, color=MUTED, va="top", linespacing=1.45)
footer(fig)
fig.savefig(OUT / "handover_map_dark.png", dpi=150, facecolor=BG)
plt.close(fig)
print("wrote", OUT / "handover_map_dark.png")


# ---- 2. the curve -------------------------------------------------------------------------------
fig = plt.figure(figsize=(9, 5.6), facecolor=BG)
fig.text(0.04, 0.95, "Share of Chicagoans born abroad", fontsize=17, fontweight="bold", va="top")
fig.text(0.04, 0.885, "1920 to 1950 count only white immigrants, so the true share was somewhat higher",
         fontsize=11, color=SUB, va="top")
ax = fig.add_axes([0.08, 0.2, 0.88, 0.6]); clean_axes(ax)
x = [XPOS[y] for y in YEARS]
v = city.share.values * 100
for xi, vi, y in zip(x, v, YEARS):
    ax.bar(xi, vi, width=6.5, color=BLUE, edgecolor=BG, linewidth=0,
           hatch="////" if y in WHITE_ONLY else None)
for y in ("1920", "1970", "2020-24"):
    i = YEARS.index(y)
    ax.text(x[i], v[i] + 0.8, f"{v[i]:.0f}%", ha="center", fontsize=12, fontweight="bold", color=TEXT)
ax.set_xticks(x, YEARS, fontsize=10)
ax.set_yticks([0, 10, 20, 30], ["0%", "10%", "20%", "30%"], fontsize=10)
ax.set_ylim(0, 34)
ax.annotate("1924: Congress\nsharply limits\nimmigration", (1924, 31.5), fontsize=9, color=MUTED, ha="left", va="top")
ax.annotate("1965: country\nquotas end", (1966, 17), fontsize=9, color=MUTED, ha="right", va="top")
ax.legend(handles=[mpatches.Patch(facecolor=BLUE, hatch="////", edgecolor=BG, label="white immigrants only"),
                   mpatches.Patch(facecolor=BLUE, label="all immigrants")],
          loc="upper right", frameon=False, fontsize=9.5, labelcolor=TEXT)
fig.text(0.04, 0.085, "No comparable count for 1940, 1960 or 1980. 2020-24 is a five-year survey estimate.",
         fontsize=9, color=MUTED)
footer(fig, y=0.012, what="Chart")
fig.savefig(OUT / "curve_dark.png", dpi=150, facecolor=BG)
plt.close(fig)
print("wrote", OUT / "curve_dark.png")


# ---- 3. who came: small multiples ---------------------------------------------------------------
PANELS = [("Poland", "Poland"), ("Germany", "Germany"), ("Italy", "Italy"), ("Sweden", "Sweden"),
          ("Mexico", "Mexico"), ("China", "China"), ("India", "India"), ("Philippines", "Philippines")]
tot = fb.groupby(["group", "year"]).n.sum().unstack().reindex(columns=YEARS).fillna(0) / 1000
tot = tot.reindex([p for p, _ in PANELS]).fillna(0)
fig = plt.figure(figsize=(9, 8.6), facecolor=BG)
fig.text(0.04, 0.965, "Who came: Chicagoans born in each place", fontsize=17, fontweight="bold", va="top")
fig.text(0.04, 0.925, "Thousands of people, by census. Same scale in every panel.", fontsize=11, color=SUB, va="top")
ymax = tot.loc[[p for p, _ in PANELS]].values.max() * 1.15
for i, (g, title) in enumerate(PANELS):
    r, c = divmod(i, 2)
    ax = fig.add_axes([0.08 + c * 0.47, 0.725 - r * 0.18, 0.41, 0.125]); clean_axes(ax)
    col = REGION_COLOR[region(g)]
    vals = tot.loc[g]
    for y in YEARS:
        missing = (y == "1930" and g == "Mexico") or (y in WHITE_ONLY and region(g) in ("Asia", "Africa"))
        if missing:
            ax.text(XPOS[y], ymax * 0.04, "×", ha="center", va="bottom", fontsize=9, color=MUTED)
            continue
        ax.bar(XPOS[y], vals[y], width=6.5, color=col, edgecolor=BG, linewidth=0,
               hatch="////" if region(g) == "Africa" else None)
    k = vals.idxmax()
    ax.text(XPOS[k], vals[k] + ymax * 0.04, f"{vals[k]:,.0f}k", ha="center", fontsize=9.5, fontweight="bold", color=TEXT)
    if k != "2020-24":
        ax.text(XPOS["2020-24"], vals["2020-24"] + ymax * 0.04, f"{vals['2020-24']:,.0f}k", ha="center", fontsize=9.5, color=SUB)
    ax.set_ylim(0, ymax)
    ax.set_xlim(1913, 2029)
    ax.set_yticks([0, 100, 200, 300] if ymax > 300 else [0, 100, 200])
    ax.tick_params(axis="y", labelsize=8)
    ax.set_xticks([XPOS[y] for y in YEARS], [y if r == 3 else "" for y in YEARS], fontsize=8)
    ax.set_title(title, fontsize=11, color=TEXT, loc="left", fontweight="bold")
fig.text(0.04, 0.125, "× = not counted that year: 1920-1950 tables count white immigrants only, and 1930 leaves out Mexican-born\n"
         "residents. China excludes Hong Kong and Taiwan, which the census lists separately.",
         fontsize=9, color=MUTED, va="top", linespacing=1.45)
footer(fig, what="Chart")
fig.savefig(OUT / "who_dark.png", dpi=150, facecolor=BG)
plt.close(fig)
print("wrote", OUT / "who_dark.png")


# ---- 4. three neighborhoods --------------------------------------------------------------------
CLOSE = [("Chinatown (Armour Square)", ["Armour Square"],
          [("Italy", "Italy", "-"), ("China", "China", "-")]),
         ("Pilsen and Little Village", ["Lower West Side", "South Lawndale"],
          [("Czechoslovakia", "Czechoslovakia", "-"), ("Poland", "Poland", "--"), ("Mexico", "Mexico", "-")]),
         ("Albany Park", ["Albany Park"],
          [(("Russian Empire", "USSR"), "Russian Empire / USSR", "-"), ("Korea", "Korea", "-"), ("Mexico", "Mexico", "-")])]
fig = plt.figure(figsize=(9, 5.9), facecolor=BG)
fig.text(0.04, 0.955, "Three neighborhoods, a century each", fontsize=17, fontweight="bold", va="top")
fig.text(0.04, 0.895, "Share of all residents born in each country", fontsize=11, color=SUB, va="top")
for i, (title, cas, lines) in enumerate(CLOSE):
    ax = fig.add_axes([0.07 + i * 0.315, 0.25, 0.26, 0.53]); clean_axes(ax)
    ax.axvspan(1913, 1958, color=LAND, alpha=0.55, linewidth=0)
    p = pop[pop.ca.isin(cas)].groupby("year")["pop"].sum().reindex(YEARS)
    for g, lab, ls in lines:
        gs = g if isinstance(g, tuple) else (g,)
        g = gs[0]
        n = fb[fb.ca.isin(cas) & fb.group.isin(gs)].groupby("year").n.sum().reindex(YEARS).fillna(0)
        s = (n / p * 100)
        if g == "Mexico":
            s["1930"] = np.nan
        if region(g) in ("Asia", "Africa"):          # not counted in the white-only years
            s[list(WHITE_ONLY)] = np.nan
        col = REGION_COLOR[region(g)]
        xs = [XPOS[y] for y in YEARS]
        ax.plot(xs, s.values, color=col, linestyle=ls, linewidth=2, marker="o", markersize=4.5,
                markeredgecolor=BG, markeredgewidth=1)
        k = s.idxmax()
        if len(lab) > 14:      # long label: start it at the left edge so it stays inside the panel
            ax.text(1916, s[k] + 2.2, lab, color=TEXT, fontsize=9, ha="left", path_effects=HALO)
        else:
            ax.text(XPOS[k] + (3 if k != "2020-24" else -2), s[k] + 2.2, lab, color=TEXT, fontsize=9,
                    ha="left" if k != "2020-24" else "right", path_effects=HALO)
    ax.set_xlim(1913, 2029)
    ax.set_ylim(0, 52)
    ax.set_yticks([0, 10, 20, 30, 40, 50], [f"{t}%" for t in (0, 10, 20, 30, 40, 50)] if i == 0 else [], fontsize=9)
    ax.set_xticks([1920, 1950, 1970, 2000, 2022], ["1920", "1950", "1970", "2000", "'24"], fontsize=9)
    ax.set_title(title, fontsize=11, color=TEXT, loc="left", fontweight="bold")
    if i == 0:
        ax.text(1915, 49, "white\nimmigrants\nonly", fontsize=8, color=MUTED, va="top")
fig.text(0.04, 0.155, "Blue = born in Europe, orange = Mexico, aqua = Asia. Gaps: Asian-born residents weren't counted before 1970,\n"
         "and Mexican-born residents weren't counted in 1930. "
         "Pilsen is the Lower West Side community area, Little Village is South Lawndale.",
         fontsize=9, color=MUTED, va="top", linespacing=1.45)
footer(fig, y=0.012, what="Chart")
fig.savefig(OUT / "closeups_dark.png", dpi=150, facecolor=BG)
plt.close(fig)
print("wrote", OUT / "closeups_dark.png")


# ---- 5. social card ----------------------------------------------------------------------------
fig = plt.figure(figsize=(8, 4.2), dpi=150, facecolor=BG)
fig.text(0.04, 0.88, "A Century of\nImmigrant Chicago", fontsize=21, fontweight="bold", va="top", linespacing=1.15)
fig.text(0.04, 0.55, "Largest immigrant group in each\nneighborhood, 1920 and today", fontsize=10.5, color=SUB,
         va="top", linespacing=1.4)
fig.legend(handles=legend_handles(include_nodata=False)[:4], loc="lower left", bbox_to_anchor=(0.03, 0.12),
           frameon=False, fontsize=9, labelcolor=TEXT, handlelength=1.4)
fig.text(0.04, 0.05, "bergstromgis.com", fontsize=9, color=MUTED)
for j, y in enumerate(("1920", "2020-24")):
    ax = fig.add_axes([0.44 + j * 0.28, 0.04, 0.26, 0.86])
    leader_map(ax, y)
    ax.set_title(y if y == "1920" else "2020-24", fontsize=11, color=TEXT, fontweight="bold")
fig.savefig(OUT / "hero_dark.png", dpi=150, facecolor=BG)
plt.close(fig)
print("wrote", OUT / "hero_dark.png")
