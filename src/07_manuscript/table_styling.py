"""Apply the example three-line academic table style to a python-docx Table.

The style matches `example table format.docx`:
    - Times New Roman everywhere
    - Header row: 1.0pt top border + 0.75pt bottom border (black), bold
    - All other internal borders removed
    - Last body row: 1.0pt bottom border (closes the table)
    - Centered vertical alignment, single line spacing
    - No cell shading, no table-level Light Grid style
"""

from __future__ import annotations

from docx.oxml.ns import qn
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph
from lxml import etree


HEADER_TOP_SZ = 8   # eighths of a point -> 1.0pt
HEADER_BOTTOM_SZ = 6   # 0.75pt
TABLE_BOTTOM_SZ = 8   # 1.0pt (closes the table under the last row)
FONT_NAME = "Times New Roman"
BLACK = "000000"


def _make_border(side: str, val: str, sz: int | None = None, color: str = BLACK) -> etree._Element:
    """Build a single <w:{side}> element under <w:tcBorders>."""
    el = etree.SubElement(etree.Element("dummy"), qn(f"w:{side}"))
    el.set(qn("w:val"), val)
    if val != "nil":
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
    return el


def _set_cell_borders(
    cell: _Cell,
    top: tuple[str, int | None],
    bottom: tuple[str, int | None],
    left: tuple[str, int | None] = ("nil", None),
    right: tuple[str, int | None] = ("nil", None),
) -> None:
    """Replace <w:tcBorders> in the cell's <w:tcPr>. Each side is (val, sz)."""
    tc = cell._tc
    tcPr = tc.find(qn("w:tcPr"))
    if tcPr is None:
        tcPr = etree.SubElement(tc, qn("w:tcPr"))
        tc.insert(0, tcPr)

    old = tcPr.find(qn("w:tcBorders"))
    if old is not None:
        tcPr.remove(old)

    borders = etree.SubElement(tcPr, qn("w:tcBorders"))
    for side, (val, sz) in [
        ("top", top),
        ("left", left),
        ("bottom", bottom),
        ("right", right),
    ]:
        b = etree.SubElement(borders, qn(f"w:{side}"))
        b.set(qn("w:val"), val)
        if val != "nil":
            b.set(qn("w:sz"), str(sz))
            b.set(qn("w:space"), "0")
            b.set(qn("w:color"), BLACK)


def _set_cell_valign(cell: _Cell, val: str = "center") -> None:
    tc = cell._tc
    tcPr = tc.find(qn("w:tcPr"))
    if tcPr is None:
        tcPr = etree.SubElement(tc, qn("w:tcPr"))
        tc.insert(0, tcPr)
    old = tcPr.find(qn("w:vAlign"))
    if old is not None:
        tcPr.remove(old)
    v = etree.SubElement(tcPr, qn("w:vAlign"))
    v.set(qn("w:val"), val)


def _remove_cell_shading(cell: _Cell) -> None:
    tcPr = cell._tc.find(qn("w:tcPr"))
    if tcPr is None:
        return
    shd = tcPr.find(qn("w:shd"))
    if shd is not None:
        tcPr.remove(shd)


def _set_run_font(run_el: etree._Element, bold: bool) -> None:
    """Force Times New Roman + bold flag on a <w:r> element."""
    rPr = run_el.find(qn("w:rPr"))
    if rPr is None:
        rPr = etree.SubElement(run_el, qn("w:rPr"))
        run_el.insert(0, rPr)

    old_fonts = rPr.find(qn("w:rFonts"))
    if old_fonts is not None:
        rPr.remove(old_fonts)
    fonts = etree.SubElement(rPr, qn("w:rFonts"))
    fonts.set(qn("w:ascii"), FONT_NAME)
    fonts.set(qn("w:hAnsi"), FONT_NAME)
    fonts.set(qn("w:cs"), FONT_NAME)

    old_b = rPr.find(qn("w:b"))
    if old_b is not None:
        rPr.remove(old_b)
    old_bcs = rPr.find(qn("w:bCs"))
    if old_bcs is not None:
        rPr.remove(old_bcs)
    if bold:
        etree.SubElement(rPr, qn("w:b"))
        etree.SubElement(rPr, qn("w:bCs"))


def _set_paragraph_font_default(p: Paragraph) -> None:
    """Ensure paragraph-level rPr default also points at Times New Roman."""
    pPr = p._p.find(qn("w:pPr"))
    if pPr is None:
        pPr = etree.SubElement(p._p, qn("w:pPr"))
        p._p.insert(0, pPr)
    rPr = pPr.find(qn("w:rPr"))
    if rPr is None:
        rPr = etree.SubElement(pPr, qn("w:rPr"))
    old = rPr.find(qn("w:rFonts"))
    if old is not None:
        rPr.remove(old)
    fonts = etree.SubElement(rPr, qn("w:rFonts"))
    fonts.set(qn("w:ascii"), FONT_NAME)
    fonts.set(qn("w:hAnsi"), FONT_NAME)
    fonts.set(qn("w:cs"), FONT_NAME)


def _set_paragraph_line_spacing(p: Paragraph, line: int = 240) -> None:
    pPr = p._p.find(qn("w:pPr"))
    if pPr is None:
        pPr = etree.SubElement(p._p, qn("w:pPr"))
        p._p.insert(0, pPr)
    old = pPr.find(qn("w:spacing"))
    if old is not None:
        pPr.remove(old)
    sp = etree.SubElement(pPr, qn("w:spacing"))
    sp.set(qn("w:line"), str(line))
    sp.set(qn("w:lineRule"), "auto")
    # Move spacing element to the top of pPr (after rPr-style elements is fine,
    # but Word is tolerant — leaving append order).


def _style_cell_text(cell: _Cell, bold: bool) -> None:
    """Apply Times New Roman + bold flag to every run in every paragraph in the cell."""
    for p in cell.paragraphs:
        _set_paragraph_font_default(p)
        _set_paragraph_line_spacing(p, line=240)
        for r in p._p.findall(qn("w:r")):
            _set_run_font(r, bold=bold)


def _clear_table_style(table: Table) -> None:
    """Remove <w:tblStyle> so per-cell borders are not overridden by Light Grid."""
    tblPr = table._tbl.find(qn("w:tblPr"))
    if tblPr is None:
        return
    style = tblPr.find(qn("w:tblStyle"))
    if style is not None:
        tblPr.remove(style)
    # Also strip table-level borders if any.
    tblBorders = tblPr.find(qn("w:tblBorders"))
    if tblBorders is not None:
        tblPr.remove(tblBorders)


def apply_example_table_style(table: Table) -> None:
    """In-place restyle of a python-docx Table to match example_table_format.docx.

    Three-line academic style:
        - Row 0 (header): top 1.0pt, bottom 0.75pt, bold
        - Middle body rows: no borders
        - Last body row: bottom 1.0pt
    Times New Roman everywhere, no cell shading, centered vertical alignment.
    """
    _clear_table_style(table)

    n_rows = len(table.rows)
    if n_rows == 0:
        return

    for i, row in enumerate(table.rows):
        is_header = i == 0
        is_last = i == n_rows - 1

        if is_header:
            top = ("single", HEADER_TOP_SZ)
            bottom = ("single", HEADER_BOTTOM_SZ)
        else:
            top = ("nil", None)
            bottom = ("single", TABLE_BOTTOM_SZ) if is_last else ("nil", None)

        for cell in row.cells:
            _set_cell_borders(cell, top=top, bottom=bottom)
            _set_cell_valign(cell, "center")
            _remove_cell_shading(cell)
            _style_cell_text(cell, bold=is_header)
