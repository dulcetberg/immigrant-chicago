"""Build the bergstromgis.com page for the immigrant Chicago post from draft/post.md.

Reuses the site's nav, hero, sidebar and footer from an existing case-study page so they
stay identical, converts the draft's small Markdown subset to HTML, and drops the dark
figures (from make_figures.py) in where the draft has [MAP: ...] / [CHART: ...] lines.

Writes into the gis-portfolio repo; commit and push are done separately.
Run:  ~/miniconda3/envs/geo/bin/python site/build_page.py
"""
import html
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = Path.home() / "gis-portfolio" / "docs"
TEMPLATE = SITE / "work" / "chicagoland-parking.html"
SLUG = "immigrant-chicago"
PAGE = SITE / "work" / f"{SLUG}.html"
ASSETS = SITE / SLUG
CARD = SITE / "images" / f"{SLUG}.jpg"
URL = f"https://bergstromgis.com/work/{SLUG}.html"
REPO = "https://github.com/dulcetberg/immigrant-chicago"
FIG = ROOT / "figures"

DESCRIPTION = ("In 1920, 30% of Chicagoans were white immigrants, mostly from Poland, Germany and the Russian Empire. "
               "The share fell to 11% by 1970 and is back to 21% today, two in five of them born in Mexico. A century of "
               "census counts, neighborhood by neighborhood.")
OG_ALT = ("Two dark maps of Chicago's community areas side by side. In 1920, every area with a clear largest immigrant "
          "group is blue, for Europe. In 2020-24, most areas are orange, for Mexico and Latin America, with aqua areas "
          "for Asian countries along the North Side and around Chinatown, hatched aqua areas on the South Side where "
          "Nigerian-born residents lead, and blue for Poland on the Northwest Side.")

FIGURES = {
    "[MAP: HANDOVER]": ("handover_map_dark.png", "01-handover-map.webp", "",
        "Seven small maps of Chicago's 77 community areas, one per census: 1920, 1930, 1950, 1970, 1990, 2000 and "
        "2020-24. Each area is colored by the world region of the country where its largest immigrant group was born. From 1920 to 1950 almost every "
        "area with a clear leader is blue, for Europe and Canada. In 1970 orange areas for Mexico and Latin America "
        "appear on the Near West and Southwest Sides, in South Chicago, Woodlawn, Uptown and Edgewater, and aqua "
        "areas for Asia in Chinatown, Douglas and Lincoln Park. "
        "By 1990 and 2000 orange covers most of the West and Southwest Sides, and by 2020-24 most of the city, with "
        "aqua for Asian countries on the North Side and near downtown, hatched aqua for Nigeria in three South Side "
        "areas, and blue for Poland remaining on the Northwest Side. Dark brown areas have no clear leader or fewer than 500 "
        "immigrants.",
        "Largest group in each community area: one country, colored by its world region. 1920 to 1950 count white immigrants only, "
        "and 1930 leaves out Mexican-born residents. Puerto Ricans are US citizens by birth and aren't counted as "
        "immigrants."),
    "[CHART: CURVE]": ("curve_dark.png", "02-curve.webp", "",
        "Bar chart of the share of Chicagoans born abroad by census: 30 percent in 1920, 25 in 1930, 15 in 1950, 11 "
        "in 1970, 17 in 1990, 22 in 2000 and 21 in 2020-24. The 1920 to 1950 bars are hatched because they count "
        "white immigrants only. Notes mark 1924, when Congress sharply limited immigration, and 1965, when country "
        "quotas ended.",
        "1920 to 1950 count white immigrants only, so the true share was somewhat higher."),
    "[CHART: WHO]": ("who_dark.png", "03-who-came.webp", "",
        "Eight small bar charts on the same scale, showing thousands of Chicagoans born in each place by census. "
        "Poland peaks at 150,000 in 1930 and is 26,000 today. Germany peaks at 112,000 in 1920 and is 4,000 today. "
        "Italy peaks at 74,000 in 1930 and is 3,000 today. Sweden peaks at 66,000 in 1930 and is under 1,000 today. "
        "Mexico rises from almost none to 292,000 in 2000 and is 222,000 today. China, counted from 1970, reaches "
        "34,000 today, India 26,000, and the Philippines peaks at 23,000 in 1990 and is 21,000 today.",
        "Same scale in every panel. An x marks a year when that country's immigrants weren't counted."),
    "[CHART: CLOSEUPS]": ("closeups_dark.png", "04-closeups.webp", "",
        "Three line charts of the share of all residents born in each country. Chinatown (Armour Square): Italian-born "
        "about 13 percent in 1920 falling to near zero, Chinese-born rising from 12 percent in 1970 to 44 percent in "
        "2000 and 42 percent in 2020-24. Pilsen and Little Village: Czech-born 16 percent and Polish-born 11 percent in 1920, both near zero "
        "by 1990; Mexican-born rising from 13 percent in 1970 to 47 percent in 2000 and 30 percent in 2020-24. Albany "
        "Park: born in the Russian Empire or USSR about 10 percent in 1930 and 1950, Korean-born 6 percent in 1990, Mexican-born 19 "
        "percent in 2000 and 13 percent in 2020-24.",
        "Asian-born residents weren't counted before 1970, and Mexican-born residents weren't counted in 1930."),
}

STYLE = """<style>
  /* Page-local only. Every colour is a brand.css token. */
  .project-body figure { margin: 2rem 0 0.6rem; }
  .project-body figure img { display: block; width: 100%; height: auto; }
  .project-body figure.wide { max-width: none; width: min(100%, 1000px); }
  .project-body figcaption { font-size: 0.8rem; color: var(--text-muted); margin-top: 0.9rem; line-height: 1.55; max-width: 640px; }
  .scroll { overflow-x: auto; border: 1px solid var(--rule); background: var(--bg-raised); margin: 1.5rem 0; }
  .project-body table { border-collapse: collapse; width: 100%; font-size: 0.88rem; }
  .project-body th { font-size: 0.66rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--text-muted);
    text-align: left; padding: 0.8rem 0.85rem; border-bottom: 1px solid var(--rule); font-weight: 700; white-space: nowrap; }
  .project-body td { padding: 0.7rem 0.85rem; border-bottom: 1px solid var(--rule); vertical-align: top;
    font-variant-numeric: tabular-nums; }
  .project-body th.num, .project-body td.num { text-align: right; }
  .project-body tbody tr:last-child td { border-bottom: none; }
  .figures { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px; background: var(--rule);
    border: 1px solid var(--rule); margin: 0 0 2rem; }
  .figures div { background: var(--bg-raised); padding: 1rem; }
  .figures b { display: block; font-family: var(--font-heading); font-size: 1.5rem; font-weight: 600;
    color: var(--text); font-variant-numeric: tabular-nums; }
  .figures span { display: block; font-size: 0.66rem; letter-spacing: 0.07em; text-transform: uppercase;
    color: var(--text-muted); margin-top: 0.35rem; line-height: 1.4; }
  @media (max-width: 720px) { .figures { grid-template-columns: repeat(2, 1fr); } }
</style>"""

STATS = [("30%", "Chicagoans who were white immigrants, 1920"),
         ("11%", "Chicagoans born abroad at the low point, 1970"),
         ("21%", "Chicagoans born abroad, 2020-24"),
         ("40%", "Of today's immigrants born in Mexico, up from 0.1% in 1920")]


# ---------- tiny Markdown subset ----------
def inline(text):
    t = html.escape(text, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"(https?://[^\s<)]+)", r'<a href="\1">\1</a>', t)
    return t


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def table_html(rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows if not re.match(r"^\|[-| ]+\|$", r.strip())]
    num = lambda c: bool(re.match(r"^[$\d.,%]+%?$", c))
    cols = len(cells[0])
    is_num = [all(num(r[k]) for r in cells[1:] if r[k]) for k in range(cols)]
    cl = lambda k: ' class="num"' if is_num[k] else ""
    head = "".join(f"<th{cl(k)}>{inline(c)}</th>" for k, c in enumerate(cells[0]))
    body = "".join("<tr>" + "".join(f"<td{cl(k)}>{inline(c)}</td>" for k, c in enumerate(r)) + "</tr>" for r in cells[1:])
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def body_html(md):
    lines, i, out = md.split("\n"), 0, []
    while i < len(lines):
        ln = lines[i].rstrip()
        if ln.startswith("CHECK:"):
            print("  WARNING: skipping unresolved line:", ln[:90])
            i += 1
        elif ln.startswith("Code:"):
            out.append(f'<p>Code: <a href="{REPO}">{REPO.replace("https://", "")}</a></p>')
            i += 1
        elif ln.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            out.append(table_html(lines[i:j]))
            i = j
        elif re.match(r"^\d+\. ", ln):
            items = []
            while i < len(lines) and re.match(r"^\d+\. ", lines[i]):
                items.append(re.sub(r"^\d+\. ", "", lines[i]).strip()); i += 1
            out.append("<ol>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ol>")
        elif not ln or ln.startswith("# ") or ln.startswith("*Subtitle:*") or ln.startswith("*Stats row:*"):
            i += 1
        elif ln in FIGURES:
            _, src, cls, alt, cap = FIGURES[ln]
            w, h = Image.open(ASSETS / src).size
            out.append(f'<figure class="{cls}"><a href="../{SLUG}/{src}" title="Open full size">'
                       f'<img src="../{SLUG}/{src}" width="{w}" height="{h}" loading="lazy" '
                       f'alt="{html.escape(alt)}"></a><figcaption>{inline(cap)} Click to open full size.'
                       f'</figcaption></figure>')
            i += 1
        elif ln.startswith("### "):
            head = ln[4:].strip()
            out.append(f'<h3 id="{slugify(head)}">{inline(head)}</h3>')
            i += 1
        elif ln.startswith("## "):
            head = ln[3:].strip()
            out.append(f'<h2 id="{slugify(head)}">{inline(head)}</h2>')
            i += 1
        elif ln.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(lines[i][2:].strip()); i += 1
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
        else:
            j = i
            while (j < len(lines) and lines[j].strip() and not lines[j].startswith(("#", "- ", "[", "|", "CHECK:", "Code:"))
                   and not re.match(r"^\d+\. ", lines[j])):
                j += 1
            out.append(f"<p>{inline(' '.join(x.strip() for x in lines[i:j]))}</p>")
            i = j
    return "\n".join(out)


def field(md, label):
    m = re.search(rf"^\*{label}:\*\s*(.+)$", md, re.M)
    return m.group(1).strip()


# ---------- assets ----------
def build_assets():
    ASSETS.mkdir(exist_ok=True)
    for png, webp, *_ in FIGURES.values():
        Image.open(FIG / png).convert("RGB").save(ASSETS / webp, quality=88)
    hero = Image.open(FIG / "hero_dark.png").convert("RGB").resize((1200, 630), Image.LANCZOS)
    hero.save(ASSETS / "00-hero.webp", quality=88)
    hero.save(CARD, quality=88)


def build():
    md = (ROOT / "draft" / "post.md").read_text()
    title = re.search(r"^# (.+)$", md, re.M).group(1).strip()
    subtitle = field(md, "Subtitle")
    stats_row = [s.strip() for s in field(md, "Stats row").split("·")]

    build_assets()
    t = TEMPLATE.read_text()

    # <head>: title + social metadata, page-local style
    t_title = html.escape(title, quote=False)
    meta = f"""<title>{t_title} &mdash; Brian Bergstrom</title>
<meta name="description" content="{html.escape(DESCRIPTION)}">
<link rel="canonical" href="{URL}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Brian Bergstrom">
<meta property="og:title" content="{t_title} &mdash; Brian Bergstrom">
<meta property="og:description" content="{html.escape(DESCRIPTION)}">
<meta property="og:image" content="https://bergstromgis.com/images/{SLUG}.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{html.escape(OG_ALT)}">
<meta property="og:url" content="{URL}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t_title} &mdash; Brian Bergstrom">
<meta name="twitter:description" content="{html.escape(DESCRIPTION)}">
<meta name="twitter:image" content="https://bergstromgis.com/images/{SLUG}.jpg">"""
    t = re.sub(r"<title>.*?<meta name=\"twitter:image\"[^>]*>", lambda _: meta, t, count=1, flags=re.S)
    t = re.sub(r"<style>.*?</style>", lambda _: STYLE, t, count=1, flags=re.S)
    # keep the template's #redmap SVG filter: the site header (brand.css) uses it to turn the map red

    stats = "".join(f'<span class="stat">{html.escape(s)}</span>' for s in stats_row)
    figures = "".join(f"<div><b>{b}</b><span>{s}</span></div>" for b, s in STATS)
    middle = f"""<a class="breadcrumb" href="../work-personal.html">&larr; Back to personal work</a>

    <header class="project-header">
      <span class="tag tag-personal">Personal &mdash; Data story</span>
      <h1>{t_title}</h1>
      <p class="subtitle">{inline(subtitle)}</p>
      <div class="meta-row">
        {stats}
      </div>
    </header>
  </div>

  <div class="project-hero-media">
    <div class="media-inner">
      <img src="../{SLUG}/00-hero.webp" width="1200" height="630" alt="{html.escape(OG_ALT)}">
    </div>
  </div>

  <div class="project-body">
    <div class="figures">{figures}</div>
{body_html(md)}

    <div class="evidence-panel">
      <p>The notebooks and the figure script are in the repo, from requesting a century of census tract tables
      from NHGIS to moving each census onto today's community areas and checking it against the published totals.</p>
      <a class="btn btn-outline" href="{REPO}" target="_blank" rel="noopener">
        View the code <span class="visually-hidden">(opens in a new tab)</span>
      </a>
    </div>
  </div>
    </div>

    <aside class="blog-sidebar\""""
    a = t.index('<a class="breadcrumb"')
    b = t.index('<aside class="blog-sidebar"') + len('<aside class="blog-sidebar"')
    t = t[:a] + middle + t[b:]

    PAGE.write_text(t)
    print(f"wrote {PAGE} ({len(t):,} bytes) and {len(list(ASSETS.iterdir()))} assets")


if __name__ == "__main__":
    build()
