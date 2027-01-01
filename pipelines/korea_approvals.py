"""South Korea: approved medicines, tallied by therapeutic area from their ATC codes.

The Health Insurance Review and Assessment Service (HIRA) publishes every medicine that has a Korean standard code,
insured or not, with its ATC code, approval date and any cancellation date. The file names products in Korean, so the
examples take the English names Health Canada and EMA give the same codes.

Left out: cancelled products, and products made only for export. A medicine whose sales are suspended, such as
ranitidine, still counts, because its approval stands.

Run by hand each quarter. The portal refuses cloud connections, so a person saves the CSV from PAGE in a browser:
    python pipelines/korea_approvals.py path/to/file_YYYYMMDD.csv
"""
from __future__ import annotations

import csv
import re
import sys
from collections.abc import Iterable, Iterator
from datetime import datetime

import atc
import ema
from common import get_json, now, save_refreshed
from national_approvals import CANADA, FOLDER

PAGE = "https://www.data.go.kr/data/15067462/fileData.do"
NAME, PRODUCT, CANCELLED, CODE = "한글상품명", "품목기준코드", "취소일자", "국제표준코드(ATC코드)"
EXPORT = "수출"  # "export", found in the product name, the remarks or the reason for having no serial number
NOTES = (NAME, "비고", "일련번호생략사유")


def english() -> dict[str, str]:
    """A substance name for each ATC code."""
    europe = {m["atc_code_human"]: m["international_non_proprietary_name_common_name"].replace(";", " and ") for m in get_json(ema.URL)["data"] if m["category"] == "Human"}
    return europe | {c["tc_atc_number"]: c["tc_atc"] for c in get_json(f"{CANADA}therapeuticclass/?lang=en&type=json") if c["tc_atc_number"] and c["tc_atc"]}


def products(rows: Iterable[dict], names: dict[str, str]) -> Iterator[tuple[str, str]]:
    """Code and English name of each product once. The file has a row for every pack size."""
    seen = set()
    for r in rows:
        if r[CANCELLED].strip() or any(EXPORT in r[k] for k in NOTES) or r[PRODUCT] in seen:
            continue
        seen.add(r[PRODUCT])
        code = r[CODE].strip().upper()
        yield code, names.get(code, "")


def main() -> None:
    dated = re.search(r"_(20\d{6})\.csv$", sys.argv[1]) if len(sys.argv) == 2 else None
    if not dated:
        raise SystemExit(f"Save the CSV from {PAGE} in a browser, then pass its path. Keep the date at the end of its name.")
    with open(sys.argv[1], encoding="cp949", newline="") as f:
        counted = atc.tally(products(csv.DictReader(f), english()))
    save_refreshed(f"{FOLDER}/KOR.json", {
        "source_id": "hira_standard_codes", "regulator": "South Korea's HIRA", "page": PAGE, "language": "", "basis": "ATC code",
        "data_as_of": datetime.strptime(dated[1], "%Y%m%d").date().isoformat(), "retrieved_at": now(), "countries": {"KOR": counted} if counted["placed"] else {},
    }, size=lambda cs: sum(c["placed"] for c in cs.values()))


if __name__ == "__main__":
    main()
