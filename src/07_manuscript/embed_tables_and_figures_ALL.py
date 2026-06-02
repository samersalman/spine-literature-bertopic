"""Table & figure engine for the All-Spine BERTopic manuscript.

Ported from the SPINE project's
``src/05_visualization/embed_tables_and_figures_v4.py`` and re-pointed at the
six-journal All-Spine study.

This module exposes two kinds of helpers:

1. **Low-level OOXML helpers** (``_set_cell_borders``, ``_format_cell``,
   ``_merge_row_across_columns``, ``_build_empty_table``,
   ``_insert_table_after``, ``_insert_image_before``) that build three-line
   academic tables directly from OOXML and embed figures at ``Inches(6.5)``.
2. **CSV -> table-content builders** (``build_table1`` ... ``build_table5``)
   that read the All-Spine ``*_ALL.csv`` report/tables files, map raw machine
   topic labels to the clean §9 clinical labels, format numbers (slope to 3 dp,
   p-values as ``"<0.001"`` when < 0.001), and return
   ``(header_labels, rows, numeric_col_indices [, section_header_rows])`` tuples
   ready for ``_insert_table_after`` / the orchestrator.

The orchestrator (``build_allspine_manuscript.py``) imports these builders and
the insertion helpers; running this file directly executes a standalone
self-test that prints Tables 2-5 and verifies Table 3 sums to 40,401 / max
3,616.

Run from the project root with the venv active:
    python src/07_manuscript/embed_tables_and_figures_ALL.py
"""

from __future__ import annotations

import csv
from pathlib import Path

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches

JOURNAL = "ALL"

# project root: src/07_manuscript/ -> parents[2] == project root
ROOT = Path(__file__).resolve().parents[2]

# Upstream pipeline sources (read directly; the build script also stages copies
# into outputs/manuscript/v1/{tables,figures} so the deliverable is portable).
SOURCE_REPORTS_DIR = ROOT / "outputs" / "reports"
SOURCE_TABLES_DIR = ROOT / "outputs" / "tables"
SOURCE_FIGURES_DIR = ROOT / "outputs" / "figures" / "png"

TIMES = "Times New Roman"
BODY_FONT_PT = 10
FIG_WIDTH_INCHES = 6.5

# ---------------------------------------------------------------------------
# Figure map: manuscript Figure N -> rendered PNG filename.
# Main figures 1-7 are embedded; supplementary S1-S3 are caption-only in the
# docx but staged so the bundle is self-contained.
# ---------------------------------------------------------------------------
FIGURE_MAP: list[tuple[str, str]] = [
    ("Figure 1.", "fig2_top_words_ALL.png"),
    ("Figure 2.", "fig3_topics_over_time_ALL.png"),
    ("Figure 3.", "fig4_temporal_heatmap_ALL.png"),
    ("Figure 4.", "fig5_topic_sizes_ALL.png"),
    ("Figure 5.", "fig6_trend_summary_ALL.png"),
    ("Figure 6.", "fig9_journal_corpus_bars_ALL.png"),
    ("Figure 7.", "fig8_journal_topic_heatmap_ALL.png"),
]

# Supplementary figures (caption-only in docx; PNGs staged alongside).
SUPP_FIGURE_MAP: list[tuple[str, str]] = [
    ("Figure S1.", "fig1_topic_map_ALL.png"),
    ("Figure S2.", "fig7_hierarchy_ALL.png"),
    ("Figure S3.", "fig10_hot_topic_journal_stack_ALL.png"),
]

# All 10 PNGs to stage (main + supplementary).
ALL_FIGURE_PNGS: list[str] = [png for _, png in FIGURE_MAP] + [
    png for _, png in SUPP_FIGURE_MAP
]

# Source CSVs to stage into the self-contained tables/ dir. Includes
# table4_cold_topics_ALL.csv as the Table S1 (caption-only) data source.
STAGED_TABLE_CSVS: list[tuple[Path, str]] = [
    (SOURCE_REPORTS_DIR / f"table1_corpus_{JOURNAL}.csv", f"table1_corpus_{JOURNAL}.csv"),
    (
        SOURCE_TABLES_DIR / f"journal_corpus_summary_{JOURNAL}.csv",
        f"journal_corpus_summary_{JOURNAL}.csv",
    ),
    (
        SOURCE_TABLES_DIR / f"temporal_trends_{JOURNAL}_primary2013.csv",
        f"temporal_trends_{JOURNAL}_primary2013.csv",
    ),
    (
        SOURCE_REPORTS_DIR / f"table5_validation_{JOURNAL}.csv",
        f"table5_validation_{JOURNAL}.csv",
    ),
    # Table S1 source (caption-only in docx, data staged as a file):
    (
        SOURCE_REPORTS_DIR / f"table4_cold_topics_{JOURNAL}.csv",
        f"table4_cold_topics_{JOURNAL}.csv",
    ),
]

# Load-bearing verification constants (from _DATA_OF_RECORD.md).
FULL_CORPUS_N = 40401
N_TOPICS = 37
MAX_TOPIC_COUNT = 3616
MIN_TOPIC_COUNT = 183
MEDIAN_TOPIC_COUNT = 911

# ---------------------------------------------------------------------------
# §9 clean clinical-label map (topic_id 0-36). Transcribed verbatim from
# outputs/manuscript/v1/_DATA_OF_RECORD.md §9. Used for every topic label in
# Tables 2/3/4. Verified at import to cover all of 0..36.
# ---------------------------------------------------------------------------
CLINICAL_LABELS: dict[int, str] = {
    0: "Case reports (tumors/cysts/vascular anomalies)",
    1: "Perioperative outcomes: opioid use, readmission, length of stay",
    2: "Systematic reviews / meta-analyses",
    3: "Cadaveric biomechanics / range-of-motion testing",
    4: "Intervertebral-disc cell & molecular biology",
    5: "Occupational biomechanics / EMG of low back pain",
    6: "Spinopelvic alignment / sagittal balance",
    7: "Adjacent-segment disease & cervical degenerative surgery",
    8: "Animal models of nerve injury / pain (rat DRG)",
    9: "Pedicle-screw placement: navigation & fluoroscopy",
    10: "Vertebral/vascular surgical anatomy (cadaveric morphometry)",
    11: "Inter-/intra-observer reliability of measurements",
    12: "Spinal metastases: resection, radiotherapy, survival",
    13: "Patient-reported outcomes / MCID (SRS, PROMIS)",
    14: "Low back pain epidemiology / physical activity",
    15: "Psychosocial low back pain & return-to-work",
    16: "rhBMP & bone-graft animal fusion models",
    17: "Intraoperative neuromonitoring (evoked potentials)",
    18: "Questionnaire validation / cross-cultural adaptation",
    19: "Bone graft / allograft & pseudarthrosis (fusion)",
    20: "Vertebral bone quality (VBQ) / BMD / Hounsfield units",
    21: "Proximal junctional kyphosis / adult deformity (PJK/ASD)",
    22: "Chemonucleolysis / chymopapain (historical RCTs)",
    23: "Machine learning / predictive modeling (AUC, nomograms)",
    24: "Bibliometrics / publishing & AI (ChatGPT, readability)",
    25: "Cost-effectiveness / QALY analyses",
    26: "Genetic association / polymorphism studies",
    27: "Laminoplasty / OPLL & cord signal change",
    28: "Lumbar/cervical fusion techniques (TLIF/ACDF) & pseudarthrosis",
    29: "Early-onset scoliosis: growing rods (MCGR) / casting",
    30: "EQ-5D / Swedish spine registry outcomes",
    31: "Tumor resection / osteotomy & reconstruction",
    32: "Diffusion tensor imaging (DTI) of the cord",
    33: "PROMIS / MCID responsiveness (deformity PROs)",
    34: "Bone graft / iliac crest & rib harvest (deformity fusion)",
    35: "Cervical disc arthroplasty vs ACDF (IDE trials)",
    36: "Laminoplasty / OPLL resection (cervical myelopathy)",
}

# Fail fast if the map is ever edited and loses a topic.
_missing = [i for i in range(N_TOPICS) if i not in CLINICAL_LABELS]
if _missing:  # pragma: no cover - guard
    raise AssertionError(f"CLINICAL_LABELS missing topic ids: {_missing}")

# Ordering for the all-topics table (Table 3): Emerging, Stable, Cold.
TREND_CLASS_ORDER = {"Emerging": 0, "Stable": 1, "Cold": 2}

# Note appended below Table 1 (2026 partial-year caveat).
TABLE1_NOTE = (
    "Note: Cumulative = running total of publications through that year. "
    "2026 reflects partial-year data and should not be read as a complete "
    "calendar year."
)


# ---------------------------------------------------------------------------
# Low-level OOXML helpers (ported verbatim from the SPINE v4 engine)
# ---------------------------------------------------------------------------

def _set_cell_borders(tc, top: int | None = None, bottom: int | None = None) -> None:
    """Write <w:tcBorders> with left=nil, right=nil and the requested top/bottom
    widths as raw eighths-of-a-point sz values (matching the example file: 8 -> 1pt,
    6 -> 0.75pt). Removes any pre-existing <w:tcBorders> so re-runs do not stack.
    """
    tcPr = tc.find(qn("w:tcPr"))
    if tcPr is None:
        tcPr = OxmlElement("w:tcPr")
        tc.insert(0, tcPr)
    existing = tcPr.find(qn("w:tcBorders"))
    if existing is not None:
        tcPr.remove(existing)
    borders = OxmlElement("w:tcBorders")

    top_el = OxmlElement("w:top")
    if top is not None:
        top_el.set(qn("w:val"), "single")
        top_el.set(qn("w:sz"), str(top))
        top_el.set(qn("w:space"), "0")
        top_el.set(qn("w:color"), "000000")
    else:
        top_el.set(qn("w:val"), "nil")
    borders.append(top_el)

    left_el = OxmlElement("w:left")
    left_el.set(qn("w:val"), "nil")
    borders.append(left_el)

    bottom_el = OxmlElement("w:bottom")
    if bottom is not None:
        bottom_el.set(qn("w:val"), "single")
        bottom_el.set(qn("w:sz"), str(bottom))
        bottom_el.set(qn("w:space"), "0")
        bottom_el.set(qn("w:color"), "000000")
    else:
        bottom_el.set(qn("w:val"), "nil")
    borders.append(bottom_el)

    right_el = OxmlElement("w:right")
    right_el.set(qn("w:val"), "nil")
    borders.append(right_el)

    tcPr.append(borders)


def _format_cell(
    cell,
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    right: bool = False,
    indent: bool = False,
) -> None:
    """Replace cell contents with a single paragraph styled per the example.

    - Times New Roman on every run.
    - Optional bold / italic.
    - Right alignment via <w:jc w:val="right"/> when requested.
    - Paragraph spacing after=0 line=240 (single, no extra space).
    - 4 leading spaces with xml:space="preserve" when indent=True.
    """
    # Clear any existing paragraphs in the cell.
    for p in list(cell._tc.findall(qn("w:p"))):
        cell._tc.remove(p)

    p = OxmlElement("w:p")
    cell._tc.append(p)

    pPr = OxmlElement("w:pPr")
    p.append(pPr)
    spacing = OxmlElement("w:spacing")
    spacing.set(qn("w:after"), "0")
    spacing.set(qn("w:line"), "240")
    spacing.set(qn("w:lineRule"), "auto")
    pPr.append(spacing)
    if right:
        jc = OxmlElement("w:jc")
        jc.set(qn("w:val"), "right")
        pPr.append(jc)

    run = OxmlElement("w:r")
    p.append(run)
    rPr = OxmlElement("w:rPr")
    run.append(rPr)
    rFonts = OxmlElement("w:rFonts")
    rFonts.set(qn("w:ascii"), TIMES)
    rFonts.set(qn("w:hAnsi"), TIMES)
    rFonts.set(qn("w:cs"), TIMES)
    rPr.append(rFonts)
    if bold:
        b = OxmlElement("w:b")
        rPr.append(b)
    if italic:
        i = OxmlElement("w:i")
        rPr.append(i)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(BODY_FONT_PT * 2))  # half-points
    rPr.append(sz)

    body = ("    " + text) if indent else text
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = body
    run.append(t)


def _merge_row_across_columns(row, ncols: int) -> None:
    """Make the first <w:tc> in the row span all columns; drop the rest."""
    tcs = row._tr.findall(qn("w:tc"))
    if not tcs:
        return
    first = tcs[0]
    tcPr = first.find(qn("w:tcPr"))
    if tcPr is None:
        tcPr = OxmlElement("w:tcPr")
        first.insert(0, tcPr)
    grid = tcPr.find(qn("w:gridSpan"))
    if grid is None:
        grid = OxmlElement("w:gridSpan")
        tcPr.append(grid)
    grid.set(qn("w:val"), str(ncols))
    for tc in tcs[1:]:
        row._tr.remove(tc)


def _build_empty_table(nrows: int, ncols: int):
    """Construct a bare <w:tbl> with `nrows` rows x `ncols` cells.

    Returns both the <w:tbl> XML element and a python-docx Table wrapper for
    convenient .rows / .cells access.
    """
    from docx.table import Table

    tbl = OxmlElement("w:tbl")

    tblPr = OxmlElement("w:tblPr")
    tbl.append(tblPr)
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), "5000")
    tblW.set(qn("w:type"), "pct")  # 100% of page text width
    tblPr.append(tblW)
    tblLayout = OxmlElement("w:tblLayout")
    tblLayout.set(qn("w:type"), "autofit")
    tblPr.append(tblLayout)

    tblGrid = OxmlElement("w:tblGrid")
    tbl.append(tblGrid)
    for _ in range(ncols):
        gridCol = OxmlElement("w:gridCol")
        tblGrid.append(gridCol)

    for _ in range(nrows):
        tr = OxmlElement("w:tr")
        for _ in range(ncols):
            tc = OxmlElement("w:tc")
            tcPr = OxmlElement("w:tcPr")
            tc.append(tcPr)
            p = OxmlElement("w:p")
            tc.append(p)
            tr.append(tc)
        tbl.append(tr)

    return tbl, Table(tbl, None)


def _insert_table_after(
    anchor_p,
    rows: list[list[str]],
    header_labels: list[str],
    numeric_col_indices: set[int],
    section_header_rows: dict[int, str] | None = None,
):
    """Insert a styled <w:tbl> immediately after anchor_p in the document body.

    Args:
        anchor_p: docx Paragraph object whose <w:p> becomes the insertion anchor.
        rows: data rows (excluding header), each a list[str] with len == ncols.
            For section-header rows the entry must be a single-element list whose
            text appears in section_header_rows; the row is otherwise placeholder.
        header_labels: column headers; len defines ncols.
        numeric_col_indices: zero-based column indices that should be right-aligned
            in data rows. The header row is always left-aligned and bold.
        section_header_rows: optional mapping of zero-based row index (within
            `rows`) to the section title text. Those rows are gridSpan'd across
            all columns and styled bold+italic.

    Returns the inserted python-docx Table.
    """
    ncols = len(header_labels)
    if section_header_rows is None:
        section_header_rows = {}

    tbl_elem, tbl = _build_empty_table(1 + len(rows), ncols)

    # --- Header row -------------------------------------------------------
    header_row = tbl.rows[0]
    for j, label in enumerate(header_labels):
        cell = header_row.cells[j]
        _format_cell(cell, label, bold=True, right=False)
        _set_cell_borders(cell._tc, top=8, bottom=6)

    # --- Data rows --------------------------------------------------------
    last_data_idx = len(rows) - 1
    for i, row_values in enumerate(rows):
        row = tbl.rows[i + 1]
        is_last = i == last_data_idx
        if i in section_header_rows:
            first_cell = row.cells[0]
            _format_cell(
                first_cell,
                section_header_rows[i],
                bold=True,
                italic=True,
                right=False,
            )
            _set_cell_borders(first_cell._tc, top=None, bottom=None)
            _merge_row_across_columns(row, ncols)
            continue
        for j, value in enumerate(row_values):
            cell = row.cells[j]
            is_numeric = j in numeric_col_indices
            _format_cell(cell, value, right=is_numeric)
            if is_last:
                _set_cell_borders(cell._tc, top=None, bottom=8)
            else:
                _set_cell_borders(cell._tc, top=None, bottom=None)

    anchor_p._p.addnext(tbl_elem)
    return tbl


def _insert_image_before(anchor_p, png_path: Path, width_inches: float = FIG_WIDTH_INCHES) -> None:
    """Insert a centered figure paragraph immediately before anchor_p."""
    new_p = OxmlElement("w:p")
    pPr = OxmlElement("w:pPr")
    new_p.append(pPr)
    jc = OxmlElement("w:jc")
    jc.set(qn("w:val"), "center")
    pPr.append(jc)
    spacing = OxmlElement("w:spacing")
    spacing.set(qn("w:after"), "120")
    spacing.set(qn("w:line"), "240")
    spacing.set(qn("w:lineRule"), "auto")
    pPr.append(spacing)
    anchor_p._p.addprevious(new_p)

    # Wrap the new <w:p> as a python-docx Paragraph so add_run works.
    from docx.text.paragraph import Paragraph

    para = Paragraph(new_p, anchor_p._parent)
    run = para.add_run()
    run.add_picture(str(png_path), width=Inches(width_inches))


# ---------------------------------------------------------------------------
# CSV reading + number formatting (ported)
# ---------------------------------------------------------------------------

def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def _fmt_slope(value) -> str:
    return f"{float(value):.3f}"


def _fmt_pvalue(value) -> str:
    v = float(value)
    if v < 0.001:
        return "<0.001"
    return f"{v:.3f}"


def _fmt_pct(value, decimals: int = 1) -> str:
    return f"{float(value):.{decimals}f}"


def _topic_id_from_raw(raw_name: str) -> int:
    """Parse the leading integer from a raw machine label like ``"21_pjk_..."``."""
    return int(str(raw_name).split("_", 1)[0])


def _label_for(topic_id: int) -> str:
    return CLINICAL_LABELS[int(topic_id)]


def _fmt_int(value) -> str:
    """Render an integer count without a thousands separator (matches example)."""
    return str(int(float(value)))


# ---------------------------------------------------------------------------
# CSV -> table-content builders (re-pointed to All-Spine columns / labels)
# ---------------------------------------------------------------------------

def build_table1(
    tables_dir: Path | None = None,
) -> tuple[list[str], list[list[str]], set[int]]:
    """Table 1: Year | Publications | Cumulative (all 49 rows, 1978-2026)."""
    src = (tables_dir or SOURCE_REPORTS_DIR) / f"table1_corpus_{JOURNAL}.csv"
    headers = ["Year", "Publications", "Cumulative"]
    rows: list[list[str]] = []
    for r in _read_csv(src):
        rows.append([
            _fmt_int(r["year"]),
            _fmt_int(r["n_publications"]),
            _fmt_int(r["cumulative"]),
        ])
    return headers, rows, {1, 2}


def build_table2(
    tables_dir: Path | None = None,
) -> tuple[list[str], list[list[str]], set[int]]:
    """Table 2: six-journal corpus composition.

    Journal | Documents | Years | % of Pool | Dominant Topic (clean label).
    """
    src = (tables_dir or SOURCE_TABLES_DIR) / f"journal_corpus_summary_{JOURNAL}.csv"
    headers = ["Journal", "Documents", "Years", "% of Pool", "Dominant Topic"]
    rows: list[list[str]] = []
    for r in _read_csv(src):
        years = f"{_fmt_int(r['min_year'])}–{_fmt_int(r['max_year'])}"  # en dash
        dom = _label_for(_topic_id_from_raw(r["dominant_topic_id"]
                                           if str(r["dominant_topic_id"]).isdigit()
                                           else r["dominant_topic_label"]))
        rows.append([
            r["pretty"],
            _fmt_int(r["n_docs"]),
            years,
            _fmt_pct(r["pct_of_pool"], 1),
            dom,
        ])
    return headers, rows, {1, 3}


def build_table3(
    tables_dir: Path | None = None,
) -> tuple[list[str], list[list[str]], set[int]]:
    """Table 3: all 37 topics.

    Topic | Documents (FULL-CORPUS topic_count) | Trend Class | Slope (%/yr) |
    P (FDR) | Peak Year. Sorted by trend_class order then Documents desc.
    """
    src = (tables_dir or SOURCE_TABLES_DIR) / f"temporal_trends_{JOURNAL}_primary2013.csv"
    headers = [
        "Topic",
        "Documents",
        "Trend Class",
        "Slope (%/yr)",
        "P (FDR)",
        "Peak Year",
    ]
    records = _read_csv(src)
    # Sort: trend_class order (Emerging, Stable, Cold), then full-corpus count desc.
    records.sort(
        key=lambda r: (
            TREND_CLASS_ORDER.get(r["trend_class"], 99),
            -int(float(r["topic_count"])),
        )
    )
    rows: list[list[str]] = []
    for r in records:
        rows.append([
            _label_for(r["topic_id"]),
            _fmt_int(r["topic_count"]),  # FULL-CORPUS count
            r["trend_class"],
            _fmt_slope(r["slope"]),
            _fmt_pvalue(r["p_adj"]),
            _fmt_int(r["peak_year"]),
        ])
    return headers, rows, {1, 3, 4}


def build_table4(
    tables_dir: Path | None = None,
) -> tuple[list[str], list[list[str]], set[int]]:
    """Table 4: 9 Emerging topics, sorted by slope desc.

    Topic | Documents (full-corpus topic_count) | Slope | P (FDR) | Peak Year |
    Recent 5-yr Share %.
    """
    src = (tables_dir or SOURCE_TABLES_DIR) / f"temporal_trends_{JOURNAL}_primary2013.csv"
    headers = [
        "Topic",
        "Documents",
        "Slope (%/yr)",
        "P (FDR)",
        "Peak Year",
        "Recent 5-yr Share (%)",
    ]
    records = [r for r in _read_csv(src) if r["trend_class"] == "Emerging"]
    records.sort(key=lambda r: -float(r["slope"]))
    rows: list[list[str]] = []
    for r in records:
        rows.append([
            _label_for(r["topic_id"]),
            _fmt_int(r["topic_count"]),  # FULL-CORPUS count
            _fmt_slope(r["slope"]),
            _fmt_pvalue(r["p_adj"]),
            _fmt_int(r["peak_year"]),
            _fmt_pct(r["recent_5yr_pct"], 1),
        ])
    return headers, rows, {1, 2, 4, 5}


def build_table_s1(
    tables_dir: Path | None = None,
) -> tuple[list[str], list[list[str]], set[int]]:
    """Table S1 (caption-only in docx; data staged as a CSV): 15 Cold topics.

    Built from ``temporal_trends_ALL_primary2013.csv`` filtered to
    ``trend_class == "Cold"`` so it matches the manuscript conventions used by
    Tables 3/4: FULL-CORPUS document count (``topic_count``) and FDR-adjusted P
    value (``p_adj``). Sorted by slope ascending (most negative / steepest
    decline first). Columns:

        Topic (clean §9 clinical label) | Documents (full-corpus topic_count) |
        Slope (%/yr) | P (FDR) | Peak Year | Early 5-yr Share (%).
    """
    src = (tables_dir or SOURCE_TABLES_DIR) / f"temporal_trends_{JOURNAL}_primary2013.csv"
    headers = [
        "Topic",
        "Documents",
        "Slope (%/yr)",
        "P (FDR)",
        "Peak Year",
        "Early 5-yr Share (%)",
    ]
    records = [r for r in _read_csv(src) if r["trend_class"] == "Cold"]
    records.sort(key=lambda r: float(r["slope"]))  # ascending: most negative first
    rows: list[list[str]] = []
    for r in records:
        rows.append([
            _label_for(r["topic_id"]),
            _fmt_int(r["topic_count"]),  # FULL-CORPUS count
            _fmt_slope(r["slope"]),
            _fmt_pvalue(r["p_adj"]),
            _fmt_int(r["peak_year"]),
            _fmt_pct(r["early_5yr_pct"], 1),
        ])
    return headers, rows, {1, 2, 4, 5}


def stage_table_s1(tables_dst: Path, tables_dir: Path | None = None) -> str:
    """Write the full-corpus+FDR Table S1 reference CSV into the v1 bundle.

    Generates ``tableS1_cold_topics_ALL.csv`` from :func:`build_table_s1` so the
    Table S1 caption's promise ("full-corpus document count ... FDR-adjusted P
    value") is satisfied by the staged data. Returns the destination filename.
    """
    headers, rows, _ = build_table_s1(tables_dir)
    name = f"tableS1_cold_topics_{JOURNAL}.csv"
    tables_dst.mkdir(parents=True, exist_ok=True)
    with (tables_dst / name).open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)
    return name


def build_table5(
    reports_dir: Path | None = None,
) -> tuple[list[str], list[list[str]], set[int]]:
    """Table 5: model validation, transposed to Metric | Value (9 metric rows)."""
    src = (reports_dir or SOURCE_REPORTS_DIR) / f"table5_validation_{JOURNAL}.csv"
    [r] = _read_csv(src)
    headers = ["Metric", "Value"]
    rows: list[list[str]] = [
        ["Documents", _fmt_int(r["n_documents"])],
        ["Topics", _fmt_int(r["n_topics"])],
        ["Noise", f"{float(r['noise_pct']):.1f}%"],
        ["Coherence (c-NPMI)", f"{float(r['coherence_npmi']):.4f}"],
        ["Topic diversity", f"{float(r['diversity']):.4f}"],
        ["Silhouette score", _fmt_silhouette(r["silhouette_score"])],
        ["Median topic size", _fmt_int(r["median_topic_size"])],
        ["Smallest topic", _fmt_int(r["min_topic_size"])],
        ["Largest topic", _fmt_int(r["max_topic_size"])],
    ]
    # Value column (idx 1) right-aligned.
    return headers, rows, {1}


def _fmt_silhouette(value) -> str:
    """Render silhouette with a true Unicode minus sign (matches spec '-0.01')."""
    v = float(value)
    s = f"{abs(v):.2f}"
    return f"−{s}" if v < 0 else s


# ---------------------------------------------------------------------------
# Standalone staging + verification helpers (used by the build script)
# ---------------------------------------------------------------------------

def stage_inputs(tables_dst: Path, figures_dst: Path) -> tuple[list[str], list[str]]:
    """Copy source CSVs and all 10 PNGs into the self-contained v1 bundle.

    Returns (copied_tables, copied_figures) as lists of destination names for
    logging. Always overwrites so the bundle reflects the latest artifacts.
    """
    import shutil

    tables_dst.mkdir(parents=True, exist_ok=True)
    figures_dst.mkdir(parents=True, exist_ok=True)

    copied_tables: list[str] = []
    for src, name in STAGED_TABLE_CSVS:
        if src.exists():
            shutil.copy2(src, tables_dst / name)
            copied_tables.append(name)
        else:  # pragma: no cover - defensive
            print(f"  [stage] WARNING missing table source: {src}")

    copied_figures: list[str] = []
    for png in ALL_FIGURE_PNGS:
        src = SOURCE_FIGURES_DIR / png
        if src.exists():
            shutil.copy2(src, figures_dst / png)
            copied_figures.append(png)
        else:  # pragma: no cover - defensive
            print(f"  [stage] WARNING missing figure source: {src}")

    return copied_tables, copied_figures


def verify_table3(tables_dir: Path | None = None) -> tuple[int, int, int, int]:
    """Recompute Table 3's Documents column and return (n_rows, total, mx, mn)."""
    _, rows, _ = build_table3(tables_dir)
    docs = [int(c[1].replace(",", "")) for c in rows]
    return len(rows), sum(docs), max(docs), min(docs)


def _print_verification(path) -> None:
    """Open a built docx and print table/image counts and per-table headers."""
    from docx import Document

    doc = Document(str(path))
    print(f"Verification for {path}")
    print(f"  Tables (python-docx): {len(doc.tables)} (expected 5)")
    print(f"  Inline images: {len(doc.inline_shapes)} (expected 7)")
    for i, t in enumerate(doc.tables, start=1):
        header_cells = [c.text for c in t.rows[0].cells]
        print(
            f"  Table {i}: rows={len(t.rows)}, cols={len(t.columns)}, "
            f"header={header_cells}"
        )


# ---------------------------------------------------------------------------
# Standalone self-test of the table builders
# ---------------------------------------------------------------------------

def _selftest() -> None:
    def show(name, headers, rows, numeric, limit=None):
        print(f"\n===== {name} =====")
        print(" | ".join(headers))
        print(f"  numeric (right-aligned) col indices: {sorted(numeric)}")
        shown = rows if limit is None else rows[:limit]
        for r in shown:
            print("  " + " | ".join(r))
        if limit is not None and len(rows) > limit:
            print(f"  ... ({len(rows) - limit} more rows)")
        print(f"  total rows: {len(rows)}")

    h1, r1, n1 = build_table1()
    print(f"\n===== Table 1 (Year|Publications|Cumulative) =====")
    print(f"  rows={len(r1)} (expected 49); first={r1[0]}; last={r1[-1]}")
    assert len(r1) == 49, f"Table 1 expected 49 rows, got {len(r1)}"
    assert r1[-1] == ["2026", "1307", "40401"], r1[-1]

    h2, r2, n2 = build_table2()
    show("Table 2 (six-journal composition)", h2, r2, n2)
    assert len(r2) == 6, f"Table 2 expected 6 rows, got {len(r2)}"

    h3, r3, n3 = build_table3()
    show("Table 3 (all 37 topics)", h3, r3, n3, limit=10)
    docs3 = [int(c[1]) for c in r3]
    print(f"  Documents sum={sum(docs3)} (expected {FULL_CORPUS_N}), "
          f"max={max(docs3)} (expected {MAX_TOPIC_COUNT}), min={min(docs3)}")
    assert len(r3) == N_TOPICS, f"Table 3 expected {N_TOPICS} rows, got {len(r3)}"
    assert sum(docs3) == FULL_CORPUS_N, f"Table 3 Documents sum {sum(docs3)} != {FULL_CORPUS_N}"
    assert max(docs3) == MAX_TOPIC_COUNT, f"Table 3 max {max(docs3)} != {MAX_TOPIC_COUNT}"
    assert min(docs3) == MIN_TOPIC_COUNT, f"Table 3 min {min(docs3)} != {MIN_TOPIC_COUNT}"
    # confirm sort order: first block Emerging, then Stable, then Cold
    classes = [c[2] for c in r3]
    order = [TREND_CLASS_ORDER[c] for c in classes]
    assert order == sorted(order), "Table 3 not sorted by trend class order"

    h4, r4, n4 = build_table4()
    show("Table 4 (9 Emerging)", h4, r4, n4)
    assert len(r4) == 9, f"Table 4 expected 9 rows, got {len(r4)}"
    slopes4 = [float(c[2]) for c in r4]
    assert slopes4 == sorted(slopes4, reverse=True), "Table 4 not sorted by slope desc"

    h5, r5, n5 = build_table5()
    show("Table 5 (validation, transposed)", h5, r5, n5)
    assert len(r5) == 9, f"Table 5 expected 9 metric rows, got {len(r5)}"
    metrics = {row[0]: row[1] for row in r5}
    assert metrics["Documents"] == "40401", metrics["Documents"]
    assert metrics["Topics"] == "37", metrics["Topics"]
    assert metrics["Largest topic"] == "3616", metrics["Largest topic"]
    assert metrics["Silhouette score"] == "−0.01", repr(metrics["Silhouette score"])

    print("\nALL TABLE-BUILDER SELF-TESTS PASSED.")
    print(f"  Table 3 Documents sum = {sum(docs3)}  max = {max(docs3)}  "
          f"(rows = {len(r3)})")


if __name__ == "__main__":
    _selftest()
