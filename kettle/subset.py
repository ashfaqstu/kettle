"""Write the committed replay window: the demo day, the 28 days Kettle learns from, and one day each side.
Rows are copied unchanged from CASAS labeled/hh113.csv (CC BY 4.0, Zenodo 15708568)."""
import csv
import gzip
import io
import json
import zipfile
from datetime import date, timedelta

from .data import RAW_ZIP, ROOT, SUBSET, complete_days, day_of, load_events, split_days
from .routine import LEARN_DAYS


def main():
    demo = date.fromisoformat(json.loads((ROOT / "data" / "demo_day.json").read_text())["demo_day"])
    cd = complete_days(split_days(load_events()))
    i = cd.index(demo)
    lo, hi = cd[i - LEARN_DAYS] - timedelta(days=1), demo + timedelta(days=1)
    SUBSET.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with zipfile.ZipFile(RAW_ZIP) as z, z.open("labeled/hh113.csv") as f, gzip.open(SUBSET, "wt", encoding="utf-8",
                                                                                    newline="") as out:
        w = csv.writer(out)
        for row in csv.reader(io.TextIOWrapper(f, encoding="utf-8", errors="replace")):
            if len(row) < 4:
                continue
            try:
                from datetime import datetime
                d = day_of(datetime.fromisoformat(f"{row[0]}T{row[1]}"))
            except ValueError:
                continue
            if lo <= d <= hi:
                w.writerow(row); n += 1
    print("wrote", n, "rows", lo, "->", hi, SUBSET.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
