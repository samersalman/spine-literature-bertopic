"""Assemble the publication-ready All-Spine BERTopic Methods+Results manuscript.

Produces, in ``outputs/manuscript/v1/``:
    - ``manuscript_ALL_v1.docx`` -- title page + abstract + Methods + Results +
      5 embedded styled tables + 7 embedded figures + supplementary captions.
    - ``abstract_ALL_v1.docx`` -- standalone structured abstract (same text).
    - ``tables/`` and ``figures/`` -- staged copies of the CSVs + all 10 PNGs.

Prose comes from a sibling module ``allspine_prose`` (written by another agent),
consumed via the documented interface contract. This script never writes that
module; for development/CI it can run a self-contained smoke test against a stub
prose module (``--smoke``), which builds a throwaway ``_smoke.docx``, verifies
structure, and deletes it.

Formatting is matched to the example Spine v6 manuscript:
    - Title page is deep-copied (paragraph XML) from the example docx, with only
      the title text replaced.
    - Every heading and body run carries an EXPLICIT Times New Roman 11 pt
      override (the example's named styles are Calibri/Cambria with direct TNR
      overrides; relying on the style alone renders wrong).
    - Body double-spaced; US Letter; 1-inch margins.

Run from the project root with the venv active:

    # real build (requires allspine_prose.py to exist):
    python src/07_manuscript/build_allspine_manuscript.py

    # machinery smoke test with a stub prose module:
    python src/07_manuscript/build_allspine_manuscript.py --smoke
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

# Make sibling modules (embed_tables_and_figures_ALL, table_styling, and the
# externally-provided allspine_prose) importable when run directly.
THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import embed_tables_and_figures_ALL as eng  # noqa: E402
from table_styling import apply_example_table_style  # noqa: E402

JOURNAL = "ALL"

ROOT = Path(__file__).resolve().parents[2]
MANUSCRIPT_DIR = ROOT / "outputs" / "manuscript" / "v1"
TABLES_DIR = MANUSCRIPT_DIR / "tables"
FIGURES_DIR = MANUSCRIPT_DIR / "figures"
STAGED_FIGURES_DIR = FIGURES_DIR  # alias for clarity

OUT_DOCX = MANUSCRIPT_DIR / f"manuscript_{JOURNAL}_v1.docx"
ABSTRACT_DOCX = MANUSCRIPT_DIR / f"abstract_{JOURNAL}_v1.docx"

# Read-only example template (title page, styles, page setup).
EXAMPLE_DOCX = Path(
    "/Users/samersalman/Desktop/BERTopic Spine/outputs/manuscripts/v6/"
    "[current] v6-BERTopic-Spine-manuscript.docx"
)

CITATION_CFF = ROOT / "CITATION.cff"

TIMES = "Times New Roman"
BODY_PT = 11

# Spine-specific identifiers that appear in the example's Data Sharing Statement.
SPINE_REPO_URL = "https://github.com/samersalman/spine-literature-topic-modeling"
SPINE_ZENODO_DOI = "10.5281/zenodo.20471221"

# This project's identifiers. The repo URL and (once minted) the Zenodo DOI are
# read from CITATION.cff; this constant is the fallback if the file is unreadable.
ALLSPINE_REPO_URL = "https://github.com/samersalman/spine-literature-bertopic"


# ======================================================================
# Run-level formatting primitives (explicit TNR everywhere)
# ======================================================================

def _apply_tnr(run, *, size_pt: int | None = BODY_PT, bold=None, italic=None):
    """Force Times New Roman (+ optional size/bold/italic) on a python-docx run."""
    run.font.name = TIMES
    # Set complex-script + east-asian font slots too, so the override is total.
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(attr), TIMES)
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    return run


def _style_paragraph_runs(p, *, size_pt=BODY_PT):
    """Apply TNR to every run already in a paragraph (preserves bold/italic)."""
    for r in p.runs:
        _apply_tnr(r, size_pt=size_pt, bold=None, italic=None)


def _set_double_spacing(p):
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.DOUBLE
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)


def add_heading(doc: Document, text: str, level: int, *, italic: bool = False):
    """Add a heading with the example's TNR-11pt run override (not bold).

    The example renders all section headings as Times New Roman 11 pt, NOT bold
    (Heading 3 sub-sections are italic). We use the named Heading style for the
    outline level but force the run font explicitly.
    """
    p = doc.add_heading("", level=level)
    # add_heading seeds an empty run sometimes; clear and add our own.
    for r in list(p.runs):
        r.text = ""
    run = p.add_run(text)
    _apply_tnr(run, size_pt=BODY_PT, bold=False, italic=italic)
    _set_double_spacing(p)
    return p


def add_body(doc: Document, text: str):
    """Add one body paragraph (TNR 11 pt, double-spaced)."""
    p = doc.add_paragraph()
    run = p.add_run(text)
    _apply_tnr(run, size_pt=BODY_PT)
    _set_double_spacing(p)
    return p


def add_body_multi(doc: Document, body: str):
    """Split `body` on blank lines into multiple body paragraphs."""
    chunks = [b.strip() for b in body.split("\n\n") if b.strip()]
    if not chunks:
        chunks = [body.strip()]
    for chunk in chunks:
        add_body(doc, chunk)


def add_caption(doc: Document, prefix: str, body: str):
    """Caption paragraph: BOLD prefix (incl. trailing period+space) + plain title."""
    p = doc.add_paragraph()
    r1 = p.add_run(prefix + " ")
    _apply_tnr(r1, size_pt=BODY_PT, bold=True)
    r2 = p.add_run(body)
    _apply_tnr(r2, size_pt=BODY_PT, bold=False)
    _set_double_spacing(p)
    return p


def add_runin_lead(doc: Document, lead: str, body: str, *, bold=True, italic=False):
    """A paragraph that begins with a bold (and optionally italic) run-in lead."""
    p = doc.add_paragraph()
    r1 = p.add_run(lead)
    _apply_tnr(r1, size_pt=BODY_PT, bold=bold, italic=italic)
    if body:
        r2 = p.add_run(body)
        _apply_tnr(r2, size_pt=BODY_PT, bold=False, italic=False)
    _set_double_spacing(p)
    return p


# ======================================================================
# Title page (deep-copy from the example docx)
# ======================================================================

def _find_abstract_index(src: Document) -> int:
    """Index of the 'Abstract' heading paragraph in the example doc."""
    for i, p in enumerate(src.paragraphs):
        if (p.text or "").strip().lower() == "abstract":
            return i
    raise LookupError("Could not find 'Abstract' heading in example docx")


def _copy_normal_style(src: Document, dst: Document) -> None:
    """Overwrite dst's built-in Normal style rPr/pPr from src so deep-copied
    front-matter paragraphs (which inherit Normal) keep the example's TNR /
    spacing fallback."""
    def find_style(doc, sid):
        for s in doc.styles.element.findall(qn("w:style")):
            if s.get(qn("w:styleId")) == sid:
                return s
        return None

    src_norm = find_style(src, "Normal")
    dst_norm = find_style(dst, "Normal")
    if src_norm is None or dst_norm is None:
        return
    for tag in ("w:rPr", "w:pPr"):
        old = dst_norm.find(qn(tag))
        if old is not None:
            dst_norm.remove(old)
        new = src_norm.find(qn(tag))
        if new is not None:
            dst_norm.append(copy.deepcopy(new))


def _copy_section_setup(src: Document, dst: Document) -> None:
    """Match the example's page size / margins on dst's first section."""
    s, d = src.sections[0], dst.sections[0]
    d.page_width = s.page_width
    d.page_height = s.page_height
    d.left_margin = s.left_margin
    d.right_margin = s.right_margin
    d.top_margin = s.top_margin
    d.bottom_margin = s.bottom_margin
    d.orientation = s.orientation


def _replace_title_text(title_p_el, new_title: str) -> None:
    """Replace the visible text of a deep-copied title <w:p>, keeping its run
    formatting. Puts all text in the first run and blanks the rest."""
    runs = title_p_el.findall(qn("w:r"))
    if not runs:
        # No runs (unlikely); create one.
        r = OxmlElement("w:r")
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = new_title
        r.append(t)
        title_p_el.append(r)
        return
    first = True
    for r in runs:
        ts = r.findall(qn("w:t"))
        if first:
            if ts:
                ts[0].text = new_title
                ts[0].set(qn("xml:space"), "preserve")
                for extra in ts[1:]:
                    extra.text = ""
            else:
                t = OxmlElement("w:t")
                t.set(qn("xml:space"), "preserve")
                t.text = new_title
                r.append(t)
            first = False
        else:
            for t in ts:
                t.text = ""


def _read_citation_identifiers() -> tuple[str, str | None]:
    """Parse CITATION.cff for this project's repo URL and (if minted) concept DOI.

    Returns ``(repo_url, doi_or_None)``. A commented-out ``# doi:`` line (the
    pre-Zenodo state) is treated as absent. Falls back to ``ALLSPINE_REPO_URL``
    if the file is missing or has no ``repository-code``.
    """
    repo_url, doi = ALLSPINE_REPO_URL, None
    if CITATION_CFF.exists():
        text = CITATION_CFF.read_text(encoding="utf-8", errors="replace")
        m = re.search(r'^\s*repository-code:\s*"?([^"\n]+?)"?\s*$', text, re.M)
        if m:
            repo_url = m.group(1).strip()
        # Only an UNcommented top-level ``doi:`` counts (commented lines start "#").
        d = re.search(r'^\s*doi:\s*"?(10\.\d{4,}/[^"\s]+?)"?\s*$', text, re.M)
        if d:
            doi = d.group(1).strip()
    return repo_url, doi


def _substitute_data_sharing(paragraph_elems, repo_url: str, doi: str | None) -> int:
    """Replace the Spine repo URL / Zenodo DOI in the copied title-page paragraphs
    with this project's identifiers. Operates on visible text (``w:t``) only, which
    is what the manuscript displays (the source URL is a Word hyperlink field whose
    visible run text is the URL). Returns the number of replacements made.
    """
    doi_text = doi if doi else "to be assigned upon Zenodo deposit"
    n = 0
    for p in paragraph_elems:
        for t in p.iter(qn("w:t")):
            if not t.text:
                continue
            if SPINE_REPO_URL in t.text:
                t.text = t.text.replace(SPINE_REPO_URL, repo_url)
                n += 1
            if SPINE_ZENODO_DOI in t.text:
                t.text = t.text.replace(SPINE_ZENODO_DOI, doi_text)
                n += 1
    return n


def build_title_page(doc: Document, title: str) -> str:
    """Deep-copy the example title-page paragraphs (P0 .. up to Abstract) into
    `doc`, replacing only the title text. Returns the data-sharing message."""
    src = Document(str(EXAMPLE_DOCX))
    _copy_normal_style(src, doc)
    _copy_section_setup(src, doc)

    abstract_idx = _find_abstract_index(src)
    body = doc.element.body

    # Where to insert the title block so it lands at the TOP of the document,
    # before any later-appended content and before the trailing <w:sectPr>.
    #   - A fresh python-docx Document may have one empty sentinel <w:p>
    #     (older versions) or none (1.1.x); in the latter case body's only
    #     block is <w:sectPr>. Either way we must insert BEFORE that anchor.
    sentinel = body.find(qn("w:p"))  # empty seed paragraph, if any
    sectpr = body.find(qn("w:sectPr"))
    anchor = sentinel if sentinel is not None else sectpr

    copied_elems = []
    for i in range(abstract_idx):
        src_p = src.paragraphs[i]._p
        new_p = copy.deepcopy(src_p)
        if i == 0:
            _replace_title_text(new_p, title)
        if anchor is not None:
            anchor.addprevious(new_p)
        else:  # pragma: no cover - body always has a sectPr
            body.append(new_p)
        copied_elems.append(new_p)

    # Remove the empty seed paragraph (if it existed) so the title is P0.
    if sentinel is not None:
        body.remove(sentinel)

    # Data Sharing Statement: replace the example's Spine repo URL / DOI with this
    # project's identifiers (DOI read from CITATION.cff once minted).
    repo_url, doi = _read_citation_identifiers()
    n = _substitute_data_sharing(copied_elems, repo_url, doi)
    if n:
        doi_state = doi if doi else "DOI pending (assigned on Zenodo deposit)"
        msg = (
            f"Data Sharing Statement updated to this project: {repo_url} "
            f"[{doi_state}] ({n} substitution(s))."
        )
        print("\n" + "=" * 78)
        print(">> DATA SHARING STATEMENT")
        print("   " + msg)
        if not doi:
            print("   NEXT: add the minted Zenodo DOI to CITATION.cff, then rebuild "
                  "to finalize the statement.")
        print("=" * 78 + "\n")
    else:
        msg = (
            "WARNING: the Spine repo URL/DOI was not found in the copied title "
            "page; Data Sharing Statement may need manual review."
        )
        print("\n!! " + msg + "\n")
    return msg


# ======================================================================
# Abstract (structured, one paragraph with bold run-in labels + breaks)
# ======================================================================

def add_structured_abstract(doc: Document, abstract_sections, keywords: str) -> None:
    """Render the 4-section abstract as ONE paragraph with bold run-in labels
    separated by line breaks, then a 'Key words:' line."""
    p = doc.add_paragraph()
    for idx, (label, text) in enumerate(abstract_sections):
        if idx > 0:
            # soft line break before each subsequent section
            br_run = p.add_run()
            _apply_tnr(br_run, size_pt=BODY_PT)
            br_run.add_break()
        lab = p.add_run(label)
        _apply_tnr(lab, size_pt=BODY_PT, bold=True)
        rest = p.add_run(": " + text)
        _apply_tnr(rest, size_pt=BODY_PT, bold=False)
    _set_double_spacing(p)

    # Keywords line (own paragraph).
    kp = doc.add_paragraph()
    klab = kp.add_run("Key words")
    _apply_tnr(klab, size_pt=BODY_PT, bold=True)
    kbody = kp.add_run(": " + keywords)
    _apply_tnr(kbody, size_pt=BODY_PT, bold=False)
    _set_double_spacing(kp)


# ======================================================================
# Table embedding (build content via engine, style via table_styling)
# ======================================================================

def _add_table_from_spec(doc: Document, headers, rows, numeric_cols):
    """Add a python-docx table at the end of the doc, fill it, and apply the
    example three-line style + right-align numeric columns."""
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    # Header
    for j, label in enumerate(headers):
        table.rows[0].cells[j].text = label
    # Body
    for i, row in enumerate(rows, start=1):
        for j, val in enumerate(row):
            table.rows[i].cells[j].text = val
    # Three-line academic style + TNR + centered vAlign (shared module).
    apply_example_table_style(table)
    # Right-align numeric data cells (header stays left).
    for i in range(1, len(rows) + 1):
        for j in numeric_cols:
            cell = table.rows[i].cells[j]
            for para in cell.paragraphs:
                _set_paragraph_right(para)
    return table


def _set_paragraph_right(p) -> None:
    pPr = p._p.find(qn("w:pPr"))
    if pPr is None:
        pPr = OxmlElement("w:pPr")
        p._p.insert(0, pPr)
    old = pPr.find(qn("w:jc"))
    if old is not None:
        pPr.remove(old)
    jc = OxmlElement("w:jc")
    jc.set(qn("w:val"), "right")
    pPr.append(jc)


def add_tables_section(doc: Document, table_captions: dict[int, str]) -> None:
    add_heading(doc, "Tables", level=2)

    builders = {
        1: eng.build_table1,
        2: eng.build_table2,
        3: eng.build_table3,
        4: eng.build_table4,
        5: eng.build_table5,
    }
    for n in range(1, 6):
        add_caption(doc, f"Table {n}.", table_captions[n])
        headers, rows, numeric = builders[n]()
        _add_table_from_spec(doc, headers, rows, numeric)
        if n == 1:
            # Note under Table 1: 2026 partial.
            note = add_body(doc, eng.TABLE1_NOTE)
        # spacer between tables
        add_body(doc, "")


def add_figures_section(
    doc: Document, figure_captions: dict[int, str], figures_dir: Path
) -> None:
    add_heading(doc, "Figures", level=2)
    for n, (_prefix, png_name) in enumerate(eng.FIGURE_MAP, start=1):
        png = figures_dir / png_name
        if not png.exists():
            raise FileNotFoundError(f"Figure PNG missing: {png}")
        # Image ABOVE, centered.
        img_p = doc.add_paragraph()
        img_p.alignment = 1  # center
        _set_double_spacing(img_p)
        img_p.add_run().add_picture(str(png), width=Inches(eng.FIG_WIDTH_INCHES))
        # Caption BELOW.
        add_caption(doc, f"Figure {n}.", figure_captions[n])
        add_body(doc, "")


def add_supplementary_section(
    doc: Document,
    supp_figure_captions: dict[int, str],
    supp_table_captions: dict[int, str],
) -> None:
    add_heading(doc, "Supplementary Material", level=2)
    add_body(
        doc,
        "Supplementary figures (S1–S3) and the supplementary table (S1) are "
        "provided as separate files alongside this manuscript.",
    )
    # Supplementary figure captions (caption-only; no embedded images).
    for n in range(1, 4):
        add_caption(doc, f"Figure S{n}.", supp_figure_captions[n])
    # Supplementary table caption (caption-only; data staged as a file).
    add_caption(doc, "Table S1.", supp_table_captions[1])


# ======================================================================
# Methods / Results
# ======================================================================

def add_methods_section(doc: Document, methods) -> None:
    add_heading(doc, "Methods", level=2)
    for title, body in methods:
        add_heading(doc, title, level=3, italic=True)
        add_body_multi(doc, body)


def add_results_section(doc: Document, results) -> None:
    add_heading(doc, "Results", level=2)
    for idx, (title, body) in enumerate(results):
        if idx == 0:
            # First subsection -> bold+italic run-in lead beginning its paragraph.
            # Lead text is the title; the body follows in the same paragraph.
            lead = title + ". "
            # If body itself begins with multiple paragraphs, only the first
            # becomes the run-in; remaining paragraphs are plain body.
            paras = [b.strip() for b in body.split("\n\n") if b.strip()]
            first_body = paras[0] if paras else ""
            add_runin_lead(doc, lead, first_body, bold=True, italic=True)
            for extra in paras[1:]:
                add_body(doc, extra)
        else:
            add_heading(doc, title, level=2, italic=True)
            add_body_multi(doc, body)


# ======================================================================
# Full document assembly
# ======================================================================

def build_manuscript(prose, *, out_path: Path = OUT_DOCX, figures_dir: Path = FIGURES_DIR,
                     stage: bool = True) -> Path:
    """Build the full manuscript .docx from a prose module and return its path."""
    MANUSCRIPT_DIR.mkdir(parents=True, exist_ok=True)

    if stage:
        copied_t, copied_f = eng.stage_inputs(TABLES_DIR, FIGURES_DIR)
        print(f"[stage] tables -> {len(copied_t)}: {copied_t}")
        print(f"[stage] figures -> {len(copied_f)}: {copied_f}")
        # Table S1 reference data: full-corpus document count + FDR-adjusted P
        # (matches Tables 3/4 conventions and the Table S1 caption), as opposed
        # to the raw report CSV (window counts + raw P) also staged above.
        s1_name = eng.stage_table_s1(TABLES_DIR)
        print(f"[stage] Table S1 (full-corpus + FDR) -> {s1_name}")

    doc = Document()

    # 1. Title page (deep-copied; title replaced).
    build_title_page(doc, prose.TITLE)

    # 2. Abstract.
    add_heading(doc, "Abstract", level=2)
    add_structured_abstract(doc, prose.ABSTRACT, prose.ABSTRACT_KEYWORDS)

    # 3. Methods.
    add_methods_section(doc, prose.METHODS)

    # 4. Results.
    add_results_section(doc, prose.RESULTS)

    # 5. Tables.
    add_tables_section(doc, prose.TABLE_CAPTIONS)

    # 6. Figures.
    add_figures_section(doc, prose.FIGURE_CAPTIONS, figures_dir)

    # 7. Supplementary.
    add_supplementary_section(
        doc, prose.SUPP_FIGURE_CAPTIONS, prose.SUPP_TABLE_CAPTIONS
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"[build] wrote {out_path}")
    return out_path


def build_abstract_doc(prose, *, out_path: Path = ABSTRACT_DOCX) -> Path:
    """Standalone abstract: Title (Heading 1) + structured abstract + Key words."""
    doc = Document()
    # Match page setup / Normal style to the example for consistency.
    src = Document(str(EXAMPLE_DOCX))
    _copy_normal_style(src, doc)
    _copy_section_setup(src, doc)

    add_heading(doc, prose.TITLE, level=1)
    add_heading(doc, "Abstract", level=2)
    add_structured_abstract(doc, prose.ABSTRACT, prose.ABSTRACT_KEYWORDS)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"[build] wrote {out_path}")
    return out_path


def main() -> None:
    """Real build entry point. Requires allspine_prose.py to exist."""
    try:
        import allspine_prose as prose  # noqa: F401
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "allspine_prose.py not found. The prose module (TITLE, ABSTRACT, "
            "METHODS, RESULTS, *_CAPTIONS) must exist in src/07_manuscript/ "
            "before running the real build. To exercise the machinery, run with "
            "--smoke.\n  Underlying error: " + str(exc)
        )
    _assert_prose_contract(prose)
    build_manuscript(prose)
    build_abstract_doc(prose)
    print("\n[done] Real manuscript + standalone abstract written to "
          f"{MANUSCRIPT_DIR}")


def _assert_prose_contract(prose) -> None:
    """Validate the prose module exposes the agreed interface shapes."""
    assert isinstance(prose.TITLE, str) and prose.TITLE.strip(), "TITLE"
    assert len(prose.ABSTRACT) == 4, "ABSTRACT must have 4 (label,text) tuples"
    assert isinstance(prose.ABSTRACT_KEYWORDS, str), "ABSTRACT_KEYWORDS"
    assert len(prose.METHODS) == 5, "METHODS must have 5 (title,body) tuples"
    assert len(prose.RESULTS) == 3, "RESULTS must have 3 (title,body) tuples"
    assert prose.RESULTS[0][0] == "Corpus Overview", (
        "RESULTS[0] title must be 'Corpus Overview'"
    )
    assert set(prose.TABLE_CAPTIONS) >= {1, 2, 3, 4, 5}, "TABLE_CAPTIONS 1..5"
    assert set(prose.FIGURE_CAPTIONS) >= set(range(1, 8)), "FIGURE_CAPTIONS 1..7"
    assert 1 in prose.SUPP_TABLE_CAPTIONS, "SUPP_TABLE_CAPTIONS[1]"
    assert set(prose.SUPP_FIGURE_CAPTIONS) >= {1, 2, 3}, "SUPP_FIGURE_CAPTIONS 1..3"


# ======================================================================
# Smoke test (stub prose; throwaway _smoke.docx)
# ======================================================================

def _make_stub_prose():
    """Build a stub allspine_prose module with correctly-shaped placeholders."""
    import types

    stub = types.ModuleType("allspine_prose")
    stub.TITLE = ("STUB TITLE: Five Decades of Thematic Change in the Spine "
                  "Literature, 1978–2026")
    stub.ABSTRACT = [
        ("Background", "Stub background sentence describing the problem."),
        ("Methods", "Stub methods sentence describing the pipeline."),
        ("Results", "Stub results sentence with 40,401 abstracts and 37 topics."),
        ("Conclusion", "Stub conclusion sentence."),
    ]
    stub.ABSTRACT_KEYWORDS = (
        "spine, topic modeling, BERTopic, PubMedBERT, bibliometrics."
    )
    stub.METHODS = [
        ("Data Source and Corpus Assembly", "Stub corpus paragraph."),
        ("Text Embedding", "Stub embedding paragraph."),
        ("Topic Modeling", "Stub modeling paragraph one.\n\nStub modeling paragraph two."),
        ("Temporal Trend Analysis", "Stub trend paragraph."),
        ("Model Evaluation", "Stub evaluation paragraph."),
    ]
    stub.RESULTS = [
        ("Corpus Overview", "Stub corpus overview lead body.\n\nStub second corpus paragraph."),
        ("Topic Identification and Validation", "Stub topic identification body."),
        ("Temporal Trends", "Stub temporal trends body."),
    ]
    stub.TABLE_CAPTIONS = {
        1: "Stub caption for the annual/cumulative publication table.",
        2: "Stub caption for six-journal composition.",
        3: "Stub caption for all 37 topics.",
        4: "Stub caption for emerging topics.",
        5: "Stub caption for validation metrics.",
    }
    stub.FIGURE_CAPTIONS = {i: f"Stub caption for figure {i}." for i in range(1, 8)}
    stub.SUPP_FIGURE_CAPTIONS = {i: f"Stub caption for supplementary figure S{i}." for i in range(1, 4)}
    stub.SUPP_TABLE_CAPTIONS = {1: "Stub caption for supplementary table S1 (cold topics)."}
    return stub


def _run_smoke() -> int:
    """Inject a stub prose module, build to a throwaway _smoke.docx, verify,
    then delete the artifact. Returns process exit code (0 = pass)."""
    stub = _make_stub_prose()
    sys.modules["allspine_prose"] = stub
    _assert_prose_contract(stub)

    smoke_path = MANUSCRIPT_DIR / "_smoke.docx"
    failures: list[str] = []
    try:
        # Stage real inputs (so figure PNGs exist) but build to the throwaway path.
        build_manuscript(stub, out_path=smoke_path, figures_dir=FIGURES_DIR, stage=True)

        doc = Document(str(smoke_path))

        # --- check: exactly 5 tables ---
        n_tables = len(doc.tables)
        ok_tables = n_tables == 5
        print(f"[smoke] tables = {n_tables} (expected 5) -> {'OK' if ok_tables else 'FAIL'}")
        if not ok_tables:
            failures.append(f"tables={n_tables}")

        # --- check: exactly 7 inline images ---
        n_imgs = len(doc.inline_shapes)
        ok_imgs = n_imgs == 7
        print(f"[smoke] inline images = {n_imgs} (expected 7) -> {'OK' if ok_imgs else 'FAIL'}")
        if not ok_imgs:
            failures.append(f"images={n_imgs}")

        # --- check: supplementary captions present ---
        texts = [p.text for p in doc.paragraphs]
        joined = "\n".join(texts)
        supp_ok = all(
            any(t.startswith(pfx) for t in texts)
            for pfx in ("Figure S1.", "Figure S2.", "Figure S3.", "Table S1.")
        )
        print(f"[smoke] supplementary captions (S1-S3, Table S1) -> {'OK' if supp_ok else 'FAIL'}")
        if not supp_ok:
            failures.append("supp captions missing")

        # --- check: Table 3 has 37 data rows, Documents sums to 40,401 / max 3,616 ---
        # Table 3 is the only 6-col, 38-row table; locate by header.
        t3 = None
        for t in doc.tables:
            hdr = [c.text for c in t.rows[0].cells]
            if hdr[:3] == ["Topic", "Documents", "Trend Class"]:
                t3 = t
                break
        if t3 is None:
            print("[smoke] Table 3 not found -> FAIL")
            failures.append("table3 not found")
        else:
            data_rows = len(t3.rows) - 1
            docs = [int(t3.rows[i].cells[1].text.replace(",", ""))
                    for i in range(1, len(t3.rows))]
            t3_ok = (data_rows == 37 and sum(docs) == 40401 and max(docs) == 3616)
            print(f"[smoke] Table 3: data rows={data_rows} (37), "
                  f"Documents sum={sum(docs)} (40401), max={max(docs)} (3616) "
                  f"-> {'OK' if t3_ok else 'FAIL'}")
            if not t3_ok:
                failures.append("table3 contents")

            # --- check: numeric cells right-aligned ---
            # Documents column (idx 1) data cells should carry jc=right.
            right_ok = True
            for i in range(1, len(t3.rows)):
                cell = t3.rows[i].cells[1]
                jc_found = False
                for para in cell.paragraphs:
                    pPr = para._p.find(qn("w:pPr"))
                    if pPr is not None:
                        jc = pPr.find(qn("w:jc"))
                        if jc is not None and jc.get(qn("w:val")) == "right":
                            jc_found = True
                if not jc_found:
                    right_ok = False
                    break
            print(f"[smoke] numeric column right-aligned -> {'OK' if right_ok else 'FAIL'}")
            if not right_ok:
                failures.append("numeric not right-aligned")

        # --- check: fonts are Times New Roman ---
        # Sample heading + body + table cell runs.
        tnr_ok = _check_tnr(doc)
        print(f"[smoke] Times New Roman on headings/body/table -> {'OK' if tnr_ok else 'FAIL'}")
        if not tnr_ok:
            failures.append("fonts not TNR")

        # --- check: title replaced ---
        title_ok = doc.paragraphs[0].text.strip().startswith("STUB TITLE")
        print(f"[smoke] title replaced with prose.TITLE -> {'OK' if title_ok else 'FAIL'}")
        if not title_ok:
            failures.append("title not replaced")

        # --- check: author/affiliation block carried over ---
        authors_ok = any("Salman" in t for t in texts)
        print(f"[smoke] title-page author block carried over -> {'OK' if authors_ok else 'FAIL'}")
        if not authors_ok:
            failures.append("author block missing")

        # Also build the standalone abstract to a throwaway path and verify.
        smoke_abs = MANUSCRIPT_DIR / "_smoke_abstract.docx"
        build_abstract_doc(stub, out_path=smoke_abs)
        absdoc = Document(str(smoke_abs))
        abs_ok = (
            absdoc.paragraphs[0].text.strip().startswith("STUB TITLE")
            and any(p.text.startswith("Key words") for p in absdoc.paragraphs)
        )
        print(f"[smoke] standalone abstract title + Key words -> {'OK' if abs_ok else 'FAIL'}")
        if not abs_ok:
            failures.append("standalone abstract")
        smoke_abs.unlink(missing_ok=True)

    finally:
        # Clean up the throwaway artifacts no matter what.
        smoke_path.unlink(missing_ok=True)
        (MANUSCRIPT_DIR / "_smoke_abstract.docx").unlink(missing_ok=True)

    print("\n" + "=" * 60)
    if failures:
        print("SMOKE TEST FAILED: " + "; ".join(failures))
        print("=" * 60)
        return 1
    print("SMOKE TEST PASSED: 5 tables, 7 images, Table 3 sums to 40,401 "
          "(max 3,616, 37 rows), numeric right-aligned, TNR fonts, title-page "
          "block intact.")
    print("=" * 60)
    return 0


def _check_tnr(doc: Document) -> bool:
    """Confirm headings, body, and table-cell runs resolve to Times New Roman."""
    def run_font(run) -> str | None:
        # Prefer the explicit rFonts ascii attr if present, else font.name.
        rPr = run._element.find(qn("w:rPr"))
        if rPr is not None:
            rf = rPr.find(qn("w:rFonts"))
            if rf is not None:
                v = rf.get(qn("w:ascii"))
                if v:
                    return v
        return run.font.name

    # Heading + body paragraphs (skip empty).
    sampled = 0
    for p in doc.paragraphs:
        if not (p.text or "").strip():
            continue
        for r in p.runs:
            if not (r.text or "").strip():
                continue
            fn = run_font(r)
            if fn != TIMES:
                print(f"   non-TNR run: style={p.style.name!r} "
                      f"font={fn!r} text={r.text[:40]!r}")
                return False
            sampled += 1
        if sampled > 60:
            break
    # Table cells.
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        if not (r.text or "").strip():
                            continue
                        if run_font(r) != TIMES:
                            print(f"   non-TNR table run: {r.text[:40]!r}")
                            return False
    return True


if __name__ == "__main__":
    if "--smoke" in sys.argv:
        raise SystemExit(_run_smoke())
    main()
