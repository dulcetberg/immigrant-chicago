import json
from pathlib import Path

cells = []
def md(s): cells.append({"cell_type": "markdown", "id": f"c{len(cells):02d}", "metadata": {}, "source": s.strip("\n")})
def code(s): cells.append({"cell_type": "code", "id": f"c{len(cells):02d}", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})

md(r"""
# 01 · A century of immigrant Chicago: where the foreign-born lived, 1920 to today

Which countries did Chicago's immigrants come from, and where in the city did they live, census by census? This notebook builds one table: **foreign-born residents by country of birth, by community area, for every census year that has the numbers.**

**Data:** NHGIS (IPUMS, University of Minnesota) census tract tables and tract boundaries, plus Census TIGER tract boundaries for 2000 and 2020.

| Year | Table | Counts |
|---|---|---|
| 1920 | 1920_tPop_Chi NT14 | **white** foreign-born, 35 countries |
| 1930 | 1930_tPH_Chi NT10 | **white** foreign-born, 26 countries |
| 1950 | 1950_tPH_Major NT8 | **white** foreign-born, 28 countries |
| 1970 | 1970_Cnt4Pb NT22 | all foreign-born, 33 countries (sample) |
| 1990 | 1990_STF4a NPA23 | all foreign-born, 100 places (sample) |
| 2000 | 2000_SF3a NPCT019D | all foreign-born, 81 places (sample; leaves out the few born in Oceania and Middle Africa) |
| 2020-24 | ACS 5-year B05006 | all foreign-born, detailed (survey) |

**Gaps.** 1910 and 1940 have no tract counts by country for Chicago. 1960 counts only "foreign stock" (immigrants plus their US-born children), and 1980's country table comes in a form that doesn't join cleanly. All four years are left out.

**The big caveat.** From 1920 to 1950 the tables count only *white* immigrants. Black immigrants and most Asian immigrants are missing in those years. In 1930 the census made "Mexican" a separate race, so **Mexican immigrants are missing from 1930** even though they appear in 1920 and 1950.

**Comparing years.** Tract boundaries change every census, so each year is moved onto Chicago's 77 community areas. Each tract's counts are split by the share of its land in each community area, which assumes people were spread evenly within a tract.

**Countries, not regions.** Each census label is kept as its own country, named as the Census reports it. Borders moved: 1920 and 1930 "Russia" is the Russian Empire, 1950 to 1990 is the USSR, and from 2000 Russia, Ukraine, Belarus and the other successor countries are listed separately. "Czechoslovakia" and "Yugoslavia" stay as the Census labels them. Where the Census itself didn't break a region into countries (1970's single "Africa" line, 2000's "Other Central America", which holds Guatemala, Honduras and El Salvador that year), the label becomes "Africa: country not listed" and so on, and it is never named as a neighborhood's largest group. Section 3 prints every label and the country it went to, so you can check.

**To run:** Run All (Python 3 kernel, geo env). It reads your key from `~/.ipums_api_key`. The first run asks NHGIS for an extract, waits for it to be built (usually 5 to 15 minutes), then downloads it, about 550 MB (mostly the 1990 tract boundaries). Later runs use the saved files.
""")

code(r"""
import io, json, os, re, time, zipfile
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

pd.set_option("display.width", 170)
pd.set_option("display.max_rows", 200)
pd.set_option("display.max_columns", 30)

ROOT = Path(os.environ.get("IMM_ROOT", Path.home() / "immigrant-chicago"))
RAW, RES = ROOT / "data" / "raw", ROOT / "results"
NHG, META = RAW / "nhgis", RAW / "meta"
for p in (RAW, RES, NHG, META):
    p.mkdir(parents=True, exist_ok=True)

# ---- settings ----
# Per census: (dataset, table) for total population and for foreign-born by country,
# the NHGIS geographic level, and where the tract boundaries come from.
YEARS = {
    "1920":    dict(pop=("1920_tPop_Chi", "NT12"), fb=("1920_tPop_Chi", "NT14"), level="tract",
                    shp="us_tract_1920_tl2008", white_only=True),
    "1930":    dict(pop=("1930_tPH_Chi", "NT1"), fb=("1930_tPH_Chi", "NT10"), level="tract",
                    shp="us_tract_1930_tl2008", white_only=True),
    "1950":    dict(pop=("1950_tPH_Major", "NT1"), fb=("1950_tPH_Major", "NT8"), level="tract",
                    shp="us_tract_1950_tl2008", white_only=True),
    "1970":    dict(pop=("1970_Cnt4Pa", "NT126"), fb=("1970_Cnt4Pb", "NT22"), level="tract",
                    shp="us_tract_1970_tl2008", white_only=False),
    "1990":    dict(pop=("1990_STF4a", "NPA1"), fb=("1990_STF4a", "NPA23"), level="tract_141",
                    shp="us_tract_1990_tl2008", white_only=False),
    "2000":    dict(pop=("2000_SF3a", "NP001A"), fb=("2000_SF3a", "NPCT019D"), level="tract",
                    shp="tiger2000", white_only=False),
    "2020-24": dict(pop=("2020_2024_ACS5a", "B01003"), fb=("2020_2024_ACS5b", "B05006"), level="tract",
                    shp="tiger2020", white_only=False),
}
TIGER = {"tiger2000": "https://www2.census.gov/geo/tiger/TIGER2010/TRACT/2000/tl_2010_17_tract00.zip",
         "tiger2020": "https://www2.census.gov/geo/tiger/TIGER2020/TRACT/tl_2020_17_tract.zip"}
COMMUNITY_AREAS = "https://data.cityofchicago.org/resource/igwz-8jzy.geojson?$limit=100"
COOK = "031"
UTM = 26916
# Published City of Chicago totals (decennial census) to check the tract sums against.
PUBLISHED_POP = {"1920": 2_701_705, "1930": 3_376_438, "1950": 3_620_962, "1970": 3_366_957,
                 "1990": 2_783_726, "2000": 2_896_016}
# ------------------
KEY = (Path.home() / ".ipums_api_key").read_text().strip()
API = "https://api.ipums.org"

def nhgis(method, path, body=None):
    r = requests.request(method, f"{API}/{path}", params={"collection": "nhgis", "version": 2},
                         headers={"Authorization": KEY}, json=body, timeout=120)
    if not r.ok:
        raise RuntimeError(f"{r.status_code}: {r.text[:500]}")
    return r.json()

def table_meta(ds, table):
    f = META / f"{ds}__{table}.json"
    if not f.exists():
        f.write_text(json.dumps(nhgis("GET", f"metadata/datasets/{ds}/data_tables/{table}")))
        time.sleep(1)
    return json.loads(f.read_text())
""")

md(r"""
## 1 · Get the NHGIS extract

Two requests: one for the tables (small) and one for the historical tract boundaries (about 550 MB). NHGIS builds each on its servers, so this cell waits and checks every 30 seconds. If it's interrupted, running it again picks up the same extracts.
""")

code(r"""
def tables_body():
    ds = {}
    for spec in YEARS.values():
        for d, t in (spec["pop"], spec["fb"]):
            e = ds.setdefault(d, {"dataTables": [], "geogLevels": [spec["level"]]})
            if t not in e["dataTables"]:
                e["dataTables"].append(t)
    return {"description": "Immigrant Chicago tract tables, 1920-2024", "datasets": ds,
            "geographicExtents": ["170"], "dataFormat": "csv_no_header", "breakdownAndDataTypeLayout": "single_file"}

def shapes_body():
    return {"description": "Immigrant Chicago tract boundaries",
            "shapefiles": [s["shp"] for s in YEARS.values() if not s["shp"].startswith("tiger")]}

def get_extract(name, body, kind):
    # One extract per kind, so changing a table doesn't re-download 500 MB of boundaries.
    # The request is saved next to the download; if the settings change, a new extract is made.
    dest, state = NHG / f"{name}.zip", NHG / f"{name}.json"
    if dest.exists() and state.exists() and json.loads(state.read_text())["body"] == body:
        return dest
    saved = json.loads(state.read_text()) if state.exists() else {}
    if saved.get("body") == body:
        number = saved["number"]
    else:
        number = nhgis("POST", "extracts", body)["number"]
        state.write_text(json.dumps({"number": number, "body": body}))
        dest.unlink(missing_ok=True)
    print(f"NHGIS extract {number} ({name})")
    while True:
        x = nhgis("GET", f"extracts/{number}")
        print(" ", time.strftime("%H:%M:%S"), x["status"])
        if x["status"] == "completed":
            break
        if x["status"] in ("failed", "canceled"):
            raise RuntimeError(x)
        time.sleep(30)
    with requests.get(x["downloadLinks"][kind]["url"], headers={"Authorization": KEY}, stream=True, timeout=600) as r:
        r.raise_for_status()
        tmp = dest.with_suffix(".part")
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)
        tmp.rename(dest)
    return dest

tables_zip = get_extract("tables", tables_body(), "tableData")
gis_zip = get_extract("gis", shapes_body(), "gisData")
for z in (tables_zip, gis_zip):
    print(f"{z.name}: {z.stat().st_size / 1e6:.0f} MB")
for name, url in TIGER.items():
    f = RAW / f"{name}.zip"
    if not f.exists():
        f.write_bytes(requests.get(url, timeout=300).content)
ca_file = RAW / "community_areas.geojson"
if not ca_file.exists():
    ca_file.write_bytes(requests.get(COMMUNITY_AREAS, timeout=120).content)
""")

md(r"""
## 2 · Read the tables

Each year's tables are read from the extract and cut to Cook County. Variable labels come from the NHGIS catalog. Only the most detailed places are kept: in the newer tables "Europe" and "Eastern Europe" are subtotals of the countries below them, and counting them too would count people twice.
""")

code(r"""
with zipfile.ZipFile(tables_zip) as z:
    CSVS = {n: z.read(n) for n in z.namelist() if n.endswith(".csv")}
print(len(CSVS), "csv files:", *sorted(Path(n).name for n in CSVS), sep="\n  ")

_frames = {}
def frame_with(code):
    # The CSV that holds a table's columns (plain 'A99001' or ACS estimate 'AU1OE001').
    for n, b in CSVS.items():
        if n not in _frames:
            _frames[n] = pd.read_csv(io.BytesIO(b), dtype=str, encoding="latin-1")
        df = _frames[n]
        if any(c.startswith(code) and c[len(code):].lstrip("E").isdigit() for c in df.columns):
            return df
    raise KeyError(code)

def col(df, var):
    if var in df.columns:
        return var
    acs = var[:4] + "E" + var[4:]
    if acs in df.columns:
        return acs
    raise KeyError(var)

def clean_label(s):
    parts = [re.sub(r"\s*\([^)]*\)", "", p).strip() for p in re.split(r":|>>", s)]
    return ": ".join(p for p in parts if p)

def tract_rows(df, level):
    df = df.copy()
    if "COUNTYA" in df.columns and df["COUNTYA"].notna().any():
        df = df[df["COUNTYA"].str.zfill(3) == COOK]
    if level != "tract":
        # Same tract split by metro area pieces: rebuild a plain tract id and add the pieces up.
        df["GISJOIN"] = "G" + df.STATEA.str.zfill(2) + "0" + df.COUNTYA.str.zfill(3) + "0" + df.TRACTA
    df["GEOID"] = df.get("STATEA", "17").astype(str).str.zfill(2) + COOK + df.get("TRACTA", "").astype(str).str.zfill(6)
    return df

def load_year(year, spec):
    (pds, ptab), (fds, ftab) = spec["pop"], spec["fb"]
    pm, fm = table_meta(pds, ptab), table_meta(fds, ftab)
    pdf = tract_rows(frame_with(pm["nhgisCode"]), spec["level"])
    pop = pdf[["GISJOIN", "GEOID"]].copy()
    pop["pop"] = sum(pd.to_numeric(pdf[col(pdf, v["nhgisCode"])], errors="coerce").fillna(0) for v in pm["variables"])
    pop = pop.groupby(["GISJOIN", "GEOID"], as_index=False)["pop"].sum()

    labels = {v["nhgisCode"]: v["description"] for v in fm["variables"]}
    if year == "1970":   # keep the foreign-born half, drop their US-born children
        labels = {k: v.split(">>")[1] for k, v in labels.items() if v.startswith("Foreign born")}
    labels = {k: clean_label(v) for k, v in labels.items()}
    texts = set(labels.values())
    leaves = {k: v for k, v in labels.items() if v != "Total" and not any(t.startswith(v + ": ") for t in texts)}
    fdf = tract_rows(frame_with(fm["nhgisCode"]), spec["level"])
    long = fdf[["GISJOIN", "GEOID"] + [col(fdf, k) for k in leaves]].melt(["GISJOIN", "GEOID"], var_name="var", value_name="n")
    long["var"] = long["var"].map({col(fdf, k): k for k in leaves})
    long["label"] = long["var"].map(leaves)
    long["n"] = pd.to_numeric(long.n, errors="coerce").fillna(0)
    long = long.groupby(["GISJOIN", "GEOID", "label"], as_index=False)["n"].sum()
    long["year"] = year
    pop["year"] = year
    return pop, long

pops, fbs = zip(*(load_year(y, s) for y, s in YEARS.items()))
pop_t, fb_t = pd.concat(pops, ignore_index=True), pd.concat(fbs, ignore_index=True)
print(pop_t.groupby("year").agg(tracts=("GISJOIN", "nunique"), people=("pop", "sum")).to_string())
print(fb_t.groupby("year").agg(places=("label", "nunique"), foreign_born=("n", "sum")).to_string())
""")

md(r"""
## 3 · Countries

Each census label becomes **one country**, named the way the Census reports it, with a few spelling and name fixes (Rumania → Romania, Persia → Iran, Burma → Myanmar). No countries are merged into regions. The only combinations are ones inside a single country: England, Scotland, Wales and Northern Ireland are counted together as the United Kingdom, and Canada's "French" and "other" lines are added together.

Two kinds of label can't be split:
- **Places the Census itself didn't break out**, such as 1970's single "Africa" line, 1950's single "Asia" line, or "Other Western Africa". These become "Africa: country not listed", "Asia: country not listed" and so on. They count toward totals but are never named as a neighborhood's largest group, because they aren't one group.
- **Not reported / all other**, which goes to "Other & not reported".

1920 and 1930 "Russia" means the Russian Empire's lands (the census asked where people were born, under the old borders), so it's labeled "Russian Empire". 1950 to 1990 are "USSR". From 2000 the successor countries (Russia, Ukraine, Belarus and others) are separate.

The table below lists every label with its Cook County count and the country and region it was given, so a wrong assignment would show up here. Region is used only for map colors.
""")

code(r"""
OTHER = "Other & not reported"
FIX = {"rumania": "Romania", "luxenburg": "Luxembourg", "persia": "Iran", "burma": "Myanmar (Burma)",
       "trinidad/tobago": "Trinidad and Tobago", "western samoa": "Samoa", "azores islands": "Portugal",
       "cape verde": "Cabo Verde", "ivory coast": "Côte d'Ivoire", "congo": "Republic of the Congo",
       "democratic republic of congo": "DR Congo", "irish free state": "Ireland",
       "china, excluding hong kong and taiwan": "China", "u.s.s.r.": "USSR", "soviet union": "USSR", "ussr": "USSR",
       "north macedonia": "North Macedonia"}
UK = r"^(england|scotland|wales|whales|england and wales|northern ireland|united kingdom.*)$"
CANADA = r"^canada"
LEFTOVER = r"^(other countries|all other.*|not reported)$"
REGION_ONLY = r"^(other\b.*|.*n\.e\.c\.|asia|africa|europe|southwest asia|west indies)$"
REGION_RX = [   # for map colors only
    ("Africa", r"africa|nigeria|ethiopia|egypt|ghana|kenya|morocco|liberia|cameroon|eritrea|somalia|sierra leone|"
               r"cabo verde|cape verde|sudan|algeria|tanzania|uganda|zimbabwe|congo|ivory|côte|senegal|togo"),
    ("Latin America", r"mexico|guatemala|honduras|salvador|nicaragua|costa rica|panama|belize|central america|"
                      r"cuba|dominic|haiti|jamaica|trinidad|barbados|bahamas|grenada|antigua|lucia|vincent|caribbean|"
                      r"west indies|colombia|ecuador|peru|venezuela|brazil|argentina|chile|bolivia|guyana|uruguay|"
                      r"paraguay|south america|other america|latin america"),
    ("Asia", r"asia|china|hong kong|taiwan|japan|korea|philippines|india|vietnam|pakistan|bangladesh|thailand|laos|"
             r"cambodia|burma|myanmar|indonesia|malaysia|singapore|nepal|bhutan|sri lanka|afghanistan|syria|palestine|"
             r"persia|iran|iraq|israel|jordan|lebanon|turkey|saudi|yemen|kuwait|emirates|armenia|azerbaijan|georgia|"
             r"kazakhstan|uzbekistan"),
    ("Oceania", r"oceania|australia|zealand|fiji|tonga|samoa|marshall|micronesia"),
]

def region_of(label):
    t = label.lower()
    if re.search(r"^north america: (canada|other north america)|northern america", t):
        return "Europe & Canada"
    for r_, rx in REGION_RX:
        if re.search(rx, t):
            return r_
    return "Europe & Canada"

def country_of(label, year):
    parts = label.split(": ")
    leaf = parts[-1].strip()
    low = leaf.lower()
    if re.match(LEFTOVER, low):
        return OTHER
    if re.match(CANADA, low) or (len(parts) > 1 and parts[0].lower().startswith("canada")):
        return "Canada"
    if re.match(REGION_ONLY, low):
        cont = parts[0] if len(parts) > 1 else leaf
        cont = re.sub(r"^(other|all other)\s+", "", cont, flags=re.I)
        cont = {"Americas": "Americas", "North America": "Americas", "South America": "Americas",
                "Southwest Asia": "Asia", "America": "Americas", "Countries": OTHER}.get(cont, cont)
        if cont == OTHER:
            return OTHER
        if cont in ("Asian", "Asia"): cont = "Asia"
        if "Africa" in cont: cont = "Africa"
        return f"{cont}: country not listed"
    if re.match(UK, low):
        return "United Kingdom"
    if low == "russia" and year in ("1920", "1930"):
        return "Russian Empire"
    return FIX.get(low, leaf)

def residual(country):
    return country == OTHER or country.endswith("country not listed")

labels = fb_t.groupby(["year", "label"], as_index=False)["n"].sum()
labels["group"] = [country_of(l, y) for l, y in zip(labels.label, labels.year)]
labels["region"] = labels.label.map(region_of)
labels.loc[labels.group == OTHER, "region"] = "Other"
labels["residual"] = labels.group.map(residual)
fb_t["group"] = [country_of(l, y) for l, y in zip(fb_t.label, fb_t.year)]
group_region = (labels.groupby("group").region.agg(lambda s: s.mode().iloc[0]).rename("region").reset_index()
                .assign(residual=lambda d: d.group.map(residual)))
for y in YEARS:
    t = labels[labels.year == y].sort_values("n", ascending=False)
    print(f"\n=== {y}: {t.group.nunique()} countries or leftovers ===")
    print(t[["label", "group", "region", "n"]].assign(n=t.n.round().astype(int)).to_string(index=False))
""")

md(r"""
## 4 · Tract boundaries

Historical boundaries come from NHGIS and 2000 and 2020 come from Census TIGER. Every tract with numbers should find a shape: the match rate should be 100% or very close. Only tracts touching Chicago are kept.
""")

code(r"""
areas = gpd.read_file(ca_file).to_crs(UTM)
areas["ca"] = areas.community.str.title()
areas["ca_num"] = areas.area_numbe.astype(int)
city = areas.dissolve()
box = gpd.GeoSeries([city.geometry.iloc[0].envelope.buffer(2000)], crs=UTM)

with zipfile.ZipFile(gis_zip) as z:
    inner = {n: z.read(n) for n in z.namelist() if n.endswith(".zip")}
    for n, b in inner.items():
        (NHG / Path(n).name).write_bytes(b)
print("boundary files:", *sorted(Path(n).name for n in inner), sep="\n  ")

def shapes(year, spec):
    if spec["shp"].startswith("tiger"):
        g = gpd.read_file(RAW / f"{spec['shp']}.zip", bbox=box)
        g["GEOID"] = g[[c for c in g.columns if c.startswith("GEOID") or c.startswith("CTIDFP")][0]].astype(str)
        key = "GEOID"
    else:
        f = next(NHG.glob(f"*{spec['shp'].rsplit('_', 1)[0]}.zip"))   # e.g. ..._tl2008_us_tract_1920.zip
        g = gpd.read_file(f, bbox=box)
        key = "GISJOIN"
    g = g.to_crs(UTM)
    g = g[g.intersects(city.geometry.iloc[0])]
    return g[[key, "geometry"]].dissolve(key).reset_index(), key

tracts, rows = {}, []
for y, spec in YEARS.items():
    g, key = shapes(y, spec)
    p = pop_t[pop_t.year == y]
    hit = p[key].isin(g[key])
    tracts[y] = (g, key)
    rows.append({"year": y, "tract shapes in city": len(g), "tracts with data": len(p),
                 "data rows matched": f"{hit.mean():.1%}",
                 "people in matched tracts": int(p.loc[hit, "pop"].sum()),
                 "shapes without data": int((~g[key].isin(p[key])).sum())})
print(pd.DataFrame(rows).to_string(index=False))
""")

md(r"""
## 5 · Check: do the tracts add up to Chicago?

The population of tracts inside the city, split by area at the city line, should come close to the published City of Chicago total for each census. Small gaps are normal (tracts that straddle the city line, sample estimates in 1970 to 2000). A big gap would mean missing tracts or a bad join.
""")

code(r"""
pieces = {}
for y, (g, key) in tracts.items():
    g = g.assign(tract_area=g.area)
    ov = gpd.overlay(g, areas[["ca", "ca_num", "geometry"]], how="intersection", keep_geom_type=True)
    ov["w"] = ov.area / ov.tract_area
    pieces[y] = ov[[key, "ca", "ca_num", "w"]]

check = []
for y, spec in YEARS.items():
    key = tracts[y][1]
    p = pop_t[pop_t.year == y].merge(pieces[y], on=key)
    in_city = (p["pop"] * p.w).sum()
    fbsum = (fb_t[fb_t.year == y].merge(pieces[y], on=key).eval("n * w")).sum()
    check.append({"year": y, "people in city": round(in_city), "published": PUBLISHED_POP.get(y),
                  "foreign-born in city": round(fbsum), "white only": spec["white_only"]})
check = pd.DataFrame(check)
check["vs published"] = (check["people in city"] / check["published"] - 1).map(lambda v: f"{v:+.1%}" if pd.notna(v) else "")
check["foreign-born share"] = (check["foreign-born in city"] / check["people in city"]).map("{:.1%}".format)
print(check.to_string(index=False))
""")

md(r"""
## 6 · Check: how much of today's city does each year cover?

Chicago's borders grew after 1920 (the O'Hare area came in the 1950s), and early tract maps may skip parkland or rail yards. For each year, this lists the community areas where less than 90% of the land is covered by tracts with data. A community area under 80% covered in a year is greyed out on maps for that year (slightly lower than 90% because tracts with no residents, like big parks and rail yards, often have no data row).
""")

code(r"""
ca_land = areas.set_index("ca").area
cov = {}
for y, (g, key) in tracts.items():
    have = g[g[key].isin(pop_t.loc[pop_t.year == y, key])]
    inter = gpd.overlay(areas[["ca", "geometry"]], have[["geometry"]], how="intersection", keep_geom_type=True)
    cov[y] = (inter.dissolve("ca").area / ca_land).reindex(ca_land.index).fillna(0)
cov = pd.DataFrame(cov)
low = cov[(cov < 0.9).any(axis=1)]
print(f"{len(low)} community areas under 90% in some year:")
print((low * 100).round(0).astype(int).to_string())
""")

md(r"""
## 7 · Move every year onto community areas
""")

code(r"""
out = []
for y in YEARS:
    key = tracts[y][1]
    f = fb_t[fb_t.year == y].merge(pieces[y], on=key)
    f["n"] = f.n * f.w
    out.append(f.groupby(["year", "ca", "ca_num", "group"], as_index=False)["n"].sum())
ca_fb = pd.concat(out, ignore_index=True)

tot = []
for y in YEARS:
    key = tracts[y][1]
    p = pop_t[pop_t.year == y].merge(pieces[y], on=key)
    p["pop"] = p["pop"] * p.w
    tot.append(p.groupby(["year", "ca", "ca_num"], as_index=False)["pop"].sum())
ca_pop = pd.concat(tot, ignore_index=True)
ca_pop = ca_pop.merge(ca_fb.groupby(["year", "ca"], as_index=False)["n"].sum().rename(columns={"n": "foreign_born"}),
                      on=["year", "ca"], how="left")
ca_pop["coverage"] = [cov.loc[c, y] for c, y in zip(ca_pop.ca, ca_pop.year)]
ca_pop["fb_share"] = ca_pop.foreign_born / ca_pop["pop"]

city_groups = ca_fb.pivot_table(index="group", columns="year", values="n", aggfunc="sum").reindex(columns=list(YEARS))
city_groups = city_groups.loc[city_groups.max(axis=1).sort_values(ascending=False).index]
print("Foreign-born by country, whole city (rounded):")
print(city_groups.round(-2).fillna(0).astype(int).to_string())
""")

md(r"""
## 8 · First look: each community area's largest group, year by year
""")

code(r"""
top = (ca_fb[~ca_fb.group.map(residual)].sort_values("n", ascending=False).groupby(["year", "ca"]).head(1)
       .pivot(index="ca", columns="year", values="group").reindex(columns=list(YEARS)))
lead = top.stack().groupby(level="year").value_counts().unstack(0).reindex(columns=list(YEARS)).fillna(0).astype(int)
print("How many community areas each group leads:")
print(lead.loc[lead.max(axis=1).sort_values(ascending=False).index].to_string())

fig, axes = plt.subplots(1, len(YEARS), figsize=(3.1 * len(YEARS), 4.6))
for ax, y in zip(axes, YEARS):
    d = areas.merge(ca_pop[ca_pop.year == y], on="ca")
    d.plot(column="fb_share", ax=ax, cmap="viridis", vmin=0, vmax=0.45, linewidth=0)
    areas[~areas.ca.isin(d[d.coverage >= 0.8].ca)].plot(ax=ax, color="#bbbbbb", linewidth=0)
    ax.set_title(f"{y}\n{'white ' if YEARS[y]['white_only'] else ''}foreign-born share", fontsize=9)
    ax.set_axis_off()
plt.tight_layout(); plt.show()
""")

md(r"""
## 9 · Save results
""")

code(r"""
ca_fb.to_csv(RES / "ca_foreign_born_by_group.csv", index=False)
ca_pop.to_csv(RES / "ca_population.csv", index=False)
labels.to_csv(RES / "label_groups.csv", index=False)
group_region.to_csv(RES / "group_regions.csv", index=False)
check.to_csv(RES / "city_totals_check.csv", index=False)
cov.to_csv(RES / "ca_coverage.csv")
fb_t.to_parquet(RES / "tract_foreign_born.parquet", index=False)
pop_t.to_parquet(RES / "tract_population.parquet", index=False)
areas[["ca", "ca_num", "geometry"]].to_file(RES / "community_areas.gpkg", driver="GPKG")
print("saved:", *sorted(p.name for p in RES.iterdir()))
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3 (ipykernel)", "language": "python", "name": "python3"},
      "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
root = Path(__file__).resolve().parents[1]
(root / "notebooks").mkdir(exist_ok=True)
(root / "notebooks" / "01-immigrant-chicago.ipynb").write_text(json.dumps(nb, indent=1))
print("wrote notebooks/01-immigrant-chicago.ipynb with", len(cells), "cells")
