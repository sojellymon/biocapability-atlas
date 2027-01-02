"""Writes small .xlsx files for the tests."""
import zipfile

MAIN, LINKS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def sample_book(path, sheets, shared=()):
    """`sheets` gives each sheet's rows. A whole number is a place in `shared`, and an empty cell is left out, as Excel does."""
    def cell(ref, v):
        return f'<c r="{ref}" t="s"><v>{v}</v></c>' if isinstance(v, int) else f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>'

    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{MAIN}" xmlns:r="{LINKS}"><sheets>' + "".join(f'<sheet name="{n}" r:id="r{i}"/>' for i, n in enumerate(sheets)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", "<Relationships>" + "".join(f'<Relationship Id="r{i}" Target="/xl/worksheets/s{i}.xml"/>' for i in range(len(sheets))) + "</Relationships>")
        if shared:
            z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{MAIN}">' + "".join(f"<si><r><t>{s}</t></r></si>" for s in shared) + "</sst>")
        for i, table in enumerate(sheets.values()):
            body = "".join("<row>" + "".join(cell(f"{chr(65 + c)}{n}", v) for c, v in enumerate(row) if v != "") + "</row>" for n, row in enumerate(table, 1))
            z.writestr(f"xl/worksheets/s{i}.xml", f'<worksheet xmlns="{MAIN}"><sheetData>{body}</sheetData></worksheet>')
    return str(path)
