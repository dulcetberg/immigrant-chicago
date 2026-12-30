# A Century of Immigrant Chicago

Where Chicago's foreign-born residents came from, and where in the city they lived, from 1920 to 2020-24. The census has counted immigrants by country of birth at the census tract level since 1920. This project moves every census onto Chicago's 77 community areas so the decades can be compared.

Write-up: https://bergstromgis.com/work/immigrant-chicago.html

| | 1920 | 1970 | 2020-24 |
|---|---|---|---|
| Share of Chicagoans born abroad | 30% (white immigrants only) | 11% | 21% |
| Largest group | Poland (135,000) | Poland (56,000) | Mexico (222,000) |
| Mexico's share of the city's immigrants | 0.1% | 10% | 40% |

Only Jefferson Park and Norwood Park, both on the Northwest Side and both Polish, kept the same largest immigrant group in every census where they had a clear one.

## Data

- **Census tract tables and historical tract boundaries:** IPUMS NHGIS, University of Minnesota. Steven Manson, Jonathan Schroeder, David Van Riper, Katherine Knowles, Tracy Kugler, Finn Roberts and Steven Ruggles. IPUMS National Historical Geographic Information System. Minneapolis, MN: IPUMS. Tables used:
  - 1920: 1920_tPop_Chi NT12, NT14 (white foreign-born by nation of origin)
  - 1930: 1930_tPH_Chi NT1, NT10 (white foreign-born by country)
  - 1950: 1950_tPH_Major NT1, NT8 (white foreign-born by country)
  - 1970: 1970_Cnt4Pa NT126, 1970_Cnt4Pb NT22 (foreign stock by country, foreign-born half)
  - 1990: 1990_STF4a NPA1, NPA23 (place of birth)
  - 2000: 2000_SF3a NP001A, NPCT019D (selected detailed place of birth)
  - 2020-24: ACS 5-year B01003, B05006 (place of birth for the foreign-born)
- **2000 and 2020 tract boundaries:** U.S. Census Bureau, TIGER/Line.
- **Community areas:** City of Chicago Data Portal.

The downloads aren't in this repo. Notebook 01 requests them from the NHGIS API, which needs a free IPUMS account and an API key in `~/.ipums_api_key`. The boundary files are about 550 MB.

## How it works

1. `notebooks/01-immigrant-chicago.ipynb` requests the NHGIS extracts, reads each census, sorts about 450 census birthplace labels into about 30 country groups that hold together across the century, matches tracts to boundaries, checks the tract totals against Chicago's published population (within 0.4% every year), and splits each tract across community areas by land area.
2. `notebooks/02-leaders-and-closeups.ipynb` finds each community area's largest group per census, with guards: no leader where there are fewer than 500 immigrants, and "close" where the top two are within 20%. It also prints the neighborhood close-ups.
3. `make_figures.py` draws the dark figures for the write-up from the saved results.

`.tools/` holds the scripts that generate the notebooks, and `site/` holds the scripts that build the page on bergstromgis.com.

## Caveats

- **1920, 1930 and 1950 count white immigrants only.** Black immigrants and most Asian immigrants are missing from those years, and in 1930 the census counted "Mexican" as a race, so Mexican-born residents are missing from 1930 entirely.
- **Missing years.** 1910 and 1940 have no tract counts by country for Chicago. 1960 counts only "foreign stock" (immigrants plus their US-born children), and 1980's country table comes at a geography that doesn't join cleanly. All four are left out.
- **Puerto Ricans aren't counted as immigrants**, since they're US citizens by birth, and neither are migrants from other states, such as the Great Migration from the South.
- **Countries, not regions.** Every country the census lists by name is kept separate (since December 29, 2026; an earlier version grouped countries into regions). 1920 and 1930 "Russia" is the Russian Empire and 1950 to 1990 the USSR. Where the census itself only gave a region (1950 "Asia", 1970 "Africa", 2000 "Other Central America"), the label becomes "Asia: country not listed" and so on, and is never named as a neighborhood's largest group. `results/label_groups.csv` lists every census label with its country and region.
- **Estimates.** Tract counts are split across community areas by land area, which assumes people are spread evenly within a tract. 1970 to 2000 are census sample counts, and 2020-24 is an American Community Survey estimate with margins of error.

Analysis by Brian Bergstrom.
