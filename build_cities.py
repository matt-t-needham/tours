"""Regenerate cities.tsv from GeoNames' cities1000 dump.

    curl -LO https://download.geonames.org/export/dump/cities1000.zip
    unzip cities1000.zip
    python3 build_cities.py cities1000.txt

Keeps populated places in the countries JamBase covers that trips search
(name, country, region, population), one row per name + region (the most
populous). GeoNames data is CC BY 4.0.
"""
import csv
import sys
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parent / "cities.tsv"

# cities1000.txt columns (tab-separated, no header)
ASCII_NAME, FEATURE_CLASS, COUNTRY, ADMIN1, POPULATION = 2, 6, 8, 10, 14

# GeoNames admin1 -> the ISO 3166-2 subdivision JamBase's geoStateIso takes
# (after "<country>-"). US admin1 codes are already the postal codes; Canada's
# and Australia's are numbers (from admin1CodesASCII.txt).
REGIONS = {
    "CA": {"01": "AB", "02": "BC", "03": "MB", "04": "NB", "05": "NL", "07": "NS",
           "08": "ON", "09": "PE", "10": "QC", "11": "SK", "12": "YT", "13": "NT",
           "14": "NU"},
    "AU": {"01": "ACT", "02": "NSW", "03": "NT", "04": "QLD", "05": "SA", "06": "TAS",
           "07": "VIC", "08": "WA"},
}
COUNTRIES = {"US", *REGIONS}

# GeoNames names that differ from the city name JamBase resolves.
RENAME = {"New York City": "New York"}


def region_of(country: str, admin1: str, name: str) -> str:
    if country == "US":
        if len(admin1) != 2 or not admin1.isalpha():
            raise SystemExit(f"unexpected US admin1 code {admin1!r} for {name!r}")
        return admin1
    try:
        return REGIONS[country][admin1]
    except KeyError:
        raise SystemExit(f"no ISO code for {country} admin1 {admin1!r} ({name!r})"
                         " — add it to REGIONS")


def main(src: str) -> None:
    best: dict[tuple[str, str, str], int] = {}
    with open(src, encoding="utf-8", newline="") as f:
        for row in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            country = row[COUNTRY]
            if country not in COUNTRIES or row[FEATURE_CLASS] != "P":
                continue
            name = RENAME.get(row[ASCII_NAME], row[ASCII_NAME])
            if country != "US" and row[ADMIN1] == "00":
                continue       # intentional: GeoNames has no region for it, so JamBase can't be asked
            key = (name, country, region_of(country, row[ADMIN1], name))
            best[key] = max(best.get(key, 0), int(row[POPULATION] or 0))
    counts = {c: sum(1 for k in best if k[1] == c) for c in sorted(COUNTRIES)}
    if min(counts.values()) < 1000:
        raise SystemExit(f"too few cities {counts} in {src} — wrong file?")
    rows = sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        f.write(f"# Cities from GeoNames cities1000 (CC BY 4.0, geonames.org),"
                f" built {date.today().isoformat()} by build_cities.py — don't edit\n")
        for (name, country, region), pop in rows:
            f.write(f"{name}\t{country}\t{region}\t{pop}\n")
    print(f"wrote {len(rows)} cities to {OUT}: {counts}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
