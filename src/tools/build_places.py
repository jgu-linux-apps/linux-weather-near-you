#!/usr/bin/env python3
"""Build data/places.tsv.gz from GeoNames cities1000.zip (CC BY 4.0, https://www.geonames.org/).

    python3 -I tools/build_places.py ~/.cache/wny-build/geonames/cities1000.zip

Keeps: name, lat, lon (4 decimals), country code, population. Used offline to name the place
around a GeoClue fix, so no coordinates have to be sent anywhere for that.
"""
import gzip
import io
import os
import sys
import zipfile

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "places.tsv.gz")


def main(zip_path):
    rows = []
    with zipfile.ZipFile(zip_path) as z, z.open("cities1000.txt") as raw:
        for line in io.TextIOWrapper(raw, encoding="utf-8"):
            f = line.rstrip("\n").split("\t")
            if len(f) < 15:
                continue
            name, lat, lon, fclass, cc, pop = f[1], f[4], f[5], f[6], f[8], f[14]
            if fclass != "P" or not name or "\t" in name:
                continue
            try:
                rows.append(f"{name}\t{float(lat):.4f}\t{float(lon):.4f}\t{cc}\t{int(pop or 0)}")
            except ValueError:
                continue
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8", compresslevel=9) as g:
        g.write("# GeoNames cities1000 (CC BY 4.0, https://www.geonames.org/): name lat lon country population\n")
        g.write("\n".join(rows) + "\n")
    print(f"{len(rows)} places → {os.path.normpath(OUT)} ({os.path.getsize(OUT) // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1])
