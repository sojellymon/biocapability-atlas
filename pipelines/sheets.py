"""Reads .xlsx files with the standard library, a row at a time, for the sources a person downloads by hand."""
from __future__ import annotations

import re
import zipfile
from collections.abc import Callable, Iterator
from xml.etree import ElementTree

XML = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
LINK = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def each(z: zipfile.ZipFile, member: str, tag: str) -> Iterator[ElementTree.Element]:
    """Each element of one kind, freed once used: a register's whole file is too large to hold."""
    with z.open(member) as f:
        parents = []
        for event, e in ElementTree.iterparse(f, events=("start", "end")):
            if event == "start":
                parents.append(e)
                continue
            parents.pop()
            if e.tag == f"{XML}{tag}":
                yield e
                parents[-1].clear()


def workbook(path: str) -> Callable[[str | None], Iterator[dict[str, str]]]:
    """A function that gives a sheet's rows by column name. With no sheet name it reads the first sheet."""
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        shared = ["".join(t.text or "" for t in s.iter(f"{XML}t")) for s in each(z, "xl/sharedStrings.xml", "si")]
    targets = {r.get("Id"): r.get("Target", "") for r in ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    members = {s.get("name"): "xl/" + targets[s.get(LINK)].removeprefix("/").removeprefix("xl/") for s in ElementTree.fromstring(z.read("xl/workbook.xml")).iter(f"{XML}sheet")}

    def text(c: ElementTree.Element) -> str:
        value = c.findtext(f"{XML}v") or "".join(t.text or "" for t in c.iter(f"{XML}t"))
        return (shared[int(value)] if c.get("t") == "s" and value else value).strip()

    def rows(sheet: str | None = None) -> Iterator[dict[str, str]]:
        if sheet and sheet not in members:
            raise SystemExit(f"{path}: no sheet named {sheet}")
        head = None
        for row in each(z, members[sheet] if sheet else next(iter(members.values())), "row"):
            cells = {re.sub(r"\d", "", c.get("r", "")): text(c) for c in row.iter(f"{XML}c")}
            if head is None:
                head = cells
            else:
                yield {name: cells.get(k, "") for k, name in head.items()}

    return rows
