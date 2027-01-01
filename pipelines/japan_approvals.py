"""PMDA: new drugs approved in Japan since April 2004, tallied by therapeutic area.

PMDA's list says in words what each approval is for, so the area comes from the regulator's own text. An approval is
either a new medicine or a change to one already approved, such as a new use. Each active ingredient or combination
counts once, with every use the list gives it.

Not covered: generics, and uses approved only before April 2004. The list does not show later withdrawals.

Run by hand each quarter. PMDA does not allow automated downloads, so a person saves the PDF from PAGE in a browser:
    python pipelines/japan_approvals.py path/to/list.pdf
Needs pdftotext (poppler-utils), so it is not part of the monthly refresh.
"""
from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from datetime import datetime
from html import unescape

from common import matcher, now, save_refreshed, taxonomy
from fda_approvals import MISLEADING
from national_approvals import FOLDER
from uk_approvals import key

PAGE = "https://www.pmda.go.jp/english/review-services/reviews/approved-information/drugs/0002.html"
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="[\d.]+">(.*?)</word>')
WIDTH = re.compile(r'width="([\d.]+)"')
MONTH = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
DATE = re.compile(r"(?<![2-9]\) )\b(?:(\d{1,2})-(M)-(\d\d)\b|(M)[a-z]*\.? ?(\d{1,2}) ?,(?: ?(\d{4}))?)".replace("M", MONTH))
# Brackets that limit who may have a medicine, and so can name a disease it does not treat.
ASIDE = re.compile(r"\((?:(?:for |to be )?used? |only|when|excluding|except|limited|limitation|in (?:the )?cases?|(?:in |for )?patients|who|where|if|provided)[^()]*(?:\([^()]*\)[^()]*)*\)", re.I)
# Diseases named only as the setting, not as what the medicine treats.
SETTING = re.compile(r"heart transplant\w*|during cardiovascular surgery|patients with ha?ematologic malignanc\w+|associated with sepsis|radiotherapy for head and neck cancer|parathyroid carcinoma", re.I)
# Older or unusual terms, in the words the areas are matched on.
TERMS = (("hyperlipemia", "hyperlipidemia"), ("attention-deficit/", "attention deficit "), ("articular rheumatism", "rheumatoid arthritis"))
EXAMPLES = 3
Word = tuple[float, float, float, str]  # left, top, right, text


def lines(words: Iterable[Word]) -> list[list[Word]]:
    """Words grouped into printed lines, top to bottom, each left to right."""
    out: list[list[Word]] = []
    for w in sorted(words, key=lambda w: w[1]):
        if out and w[1] - out[-1][0][1] < 4:
            out[-1].append(w)
        else:
            out.append([w])
    return [sorted(x) for x in out]


def said(words: Iterable[Word]) -> str:
    return " ".join(w[3] for line in lines(words) for w in line)


def edge(words: list[Word], low: float, high: float) -> float:
    """Where a column starts: the left position that most often follows a gap in a line."""
    found = Counter(round(w[0]) for line in lines(words) for before, w in zip([(0.0, 0.0, 0.0, "")] + line, line) if low < w[0] < high and w[0] - before[2] > 7)
    return found.most_common(1)[0][0] - 4 if found else low


def approvals(pages: Iterable[str]) -> Iterator[tuple[str, str, str]]:
    """Date, active ingredient and note of each approval. Columns move from page to page, so they are found on each."""
    row: list[str] | None = None
    for page in pages:
        scale = max(1.0, 976 / float(WIDTH.search(page)[1]))  # some years are on smaller pages with smaller print
        words = [(float(x) * scale, float(y) * scale, float(r) * scale, unescape(t)) for x, y, r, t in WORD.findall(page)]
        kinds = Counter(round(w[0]) for w in words if w[3] in ("Approval", "Change", "Partial") and w[0] > 300)
        heads = [w[1] for w in words if re.fullmatch(r"ingredient(\(?s\)?)?\)", w[3])]
        if not kinds:
            continue
        kind = kinds.most_common(1)[0][0]
        body = [w for w in words if not heads or w[1] > heads[0] + 4]
        name, note = edge(body, kind + 35, kind + 85), edge(body, kind + 130, kind + 200)
        starts = []
        left = [(min(w[1] for w in line) - 4, " ".join(w[3] for w in line)) for line in lines(w for w in body if w[0] < kind - 150)]
        for i, (top, text) in enumerate(left):
            if m := DATE.search(text):
                year = m[3] or m[6] or re.search(r"\b20\d\d\b", " ".join(t for _, t in left[i + 1:i + 4]))[0]  # the year can sit on the next line
                starts.append((top, datetime.strptime(f"{m[1] or m[5]} {m[2] or m[4]} {year[-2:]}", "%d %b %y").date().isoformat()))
        for (top, day), (end, _) in zip([(0.0, "")] + starts, starts + [(1e9, "")]):
            cells = [said(w for w in body if top <= w[1] < end and left <= w[0] < right) for left, right in ((name, note), (note, 1e9))]
            if day:
                if row:
                    yield tuple(row)
                row = [day, *cells]
            elif row:  # the last row of the page before runs on
                row = [row[0], *(f"{a} {b}".strip() for a, b in zip(row[1:], cells))]
    if row:
        yield tuple(row)


def read(path: str) -> list[str]:
    return subprocess.run(["pdftotext", "-bbox", path, "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace").split("<page ")[1:]


def use(note: str) -> str:
    """What the note says the medicine is for, less review tags, limits on who may have it and wording that misleads."""
    text = re.sub(r"\[[^\]]*\]|<[^>]*>", " ", note)
    for old, new in TERMS:
        text = text.replace(old, new)
    text = SETTING.sub(" ", ASIDE.sub(" ", text))
    text = " ".join(s for s in re.split(r"(?<=[.;]) (?=[A-Z])", text) if not s.startswith("For use only"))
    return MISLEADING.sub(" ", text)


def medicine(ingredient: str) -> str:
    """Active ingredient without the words on how it is made."""
    return " ".join(re.sub(r"\((genetical|subcutaneous)[^)]*\)?|\[[^\]]*\]|（.*?）", " ", ingredient, flags=re.I).split())


def tally(rows: Iterable[tuple[str, str, str]]) -> dict:
    areas = matcher(taxonomy()["areas"])
    names: dict[str, str] = {}
    uses: dict[str, list[str]] = defaultdict(list)
    newest: dict[str, dict[str, str]] = defaultdict(dict)
    unnamed = 0
    for day, ingredient, note in sorted(rows, reverse=True):
        name = medicine(ingredient)
        if not name or re.match(r"N/A|\(combination drug", name):  # fluids and the like, listed without their ingredients
            unnamed += 1
            continue
        k = " ".join(sorted(re.findall(r"\w+", key(name))))  # the same combination can be listed in another order
        names.setdefault(k, name)
        uses[k].append(use(note))
        for a, rx in areas.items():
            if rx.search(uses[k][-1]):
                newest[a].setdefault(k, day)
    placed = {k for found in newest.values() for k in found}
    return {"total": len(names), "unnamed": unnamed, "placed": len(placed), "area": {a: len(newest[a]) for a in areas if newest[a]},
            "newest": {a: max(newest[a].values()) for a in areas if newest[a]},
            "examples": {a: [names[k] for k in list(newest[a]) if len(names[k]) < 40][:EXAMPLES] for a in areas if newest[a]}}


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"Save the list of approved products from {PAGE} in a browser, then pass its path.")
    rows = list(approvals(read(sys.argv[1])))
    gaps = set(range(2004, int(max(rows)[0][:4]) + 1)) - {int(day[:4]) for day, _, _ in rows} if rows else {2004}
    if gaps:  # a change of layout in one year's pages
        raise SystemExit(f"japan_approvals: no approvals read for {', '.join(map(str, sorted(gaps)))}; keeping the previous snapshot")
    save_refreshed(f"{FOLDER}/JPN.json", {
        "source_id": "pmda_new_drugs", "regulator": "Japan's PMDA", "page": PAGE, "stated_use": True, "data_as_of": max(rows)[0], "retrieved_at": now(),
        "countries": {"JPN": tally(rows)},
    }, size=lambda cs: sum(c["placed"] for c in cs.values()))


if __name__ == "__main__":
    main()
