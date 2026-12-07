"""
Render the 10 publication figures as static PNGs for the All-Spine manuscript.
=============================================================================
Word needs static PNGs; the figures currently exist only as interactive HTML.
This script reconstructs the SAME Plotly figure objects produced by

  * src/05_visualization/generate_figures.py   (fig1–fig7)
  * src/04_analysis/journal_breakdown.py        (fig8–fig10)

for journal slug "ALL", then writes each to PNG via Plotly + kaleido at
scale=2 instead of HTML.

Strategy
--------
Instead of re-implementing the figure math (which risks drift from the
authoritative HTML figures), we IMPORT the real figure-building functions and
temporarily redirect Plotly's ``Figure.write_html`` to a capturer. Each source
function builds its ``fig`` exactly as it does for the HTML pipeline and then
calls ``fig.write_html(...)``; we intercept that call, grab the finished figure
object, apply manuscript sizing overrides, and ``write_image(... scale=2)`` it
to ``outputs/figures/png/``.

This keeps the figures identical to the interactive versions while only
swapping the output backend, and it inherits any future edits to the source
functions automatically.

Output PNGs (outputs/figures/png/):
    fig1_topic_map_ALL.png
    fig2_top_words_ALL.png
    fig3_topics_over_time_ALL.png
    fig4_temporal_heatmap_ALL.png
    fig5_topic_sizes_ALL.png
    fig6_trend_summary_ALL.png
    fig7_hierarchy_ALL.png
    fig8_journal_topic_heatmap_ALL.png
    fig9_journal_corpus_bars_ALL.png
    fig10_hot_topic_journal_stack_ALL.png

Usage (from project root, venv active):
    python src/05_visualization/render_figures_png_ALL.py
"""

from __future__ import annotations

import os
import sys
import stat
import traceback
from pathlib import Path

import plotly.graph_objects as go

# ─────────────────────────────────────────────────────────────────────────────
# Paths / constants
# ─────────────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]  # project root (two up from this file)
SRC = ROOT / "src"
VIZ_DIR = SRC / "05_visualization"
ANALYSIS_DIR = SRC / "04_analysis"
PNG_DIR = ROOT / "outputs" / "figures" / "png"
TABLES_DIR = ROOT / "outputs" / "tables"

JOURNAL = "ALL"
SCALE = 2  # crisp print text at ~6.5" embed width

# The 10 required PNG base stems (without "_ALL.png").
REQUIRED_STEMS = [
    "fig1_topic_map",
    "fig2_top_words",
    "fig3_topics_over_time",
    "fig4_temporal_heatmap",
    "fig5_topic_sizes",
    "fig6_trend_summary",
    "fig7_hierarchy",
    "fig8_journal_topic_heatmap",
    "fig9_journal_corpus_bars",
    "fig10_hot_topic_journal_stack",
]

# Per-figure (width, height) overrides applied AFTER the source function builds
# the figure (these win over whatever the source function set). Chosen for 37
# topics so labels do not collide; figures embed ~6.5" wide in Word.
#   - fig2: 20 topics x 10 words, 3 columns x 7 rows -> very tall, needs lots of height + width
#   - fig7: hierarchy dendrogram -> tall enough for 37 readable leaf labels
#   - fig4 / fig8: row-per-topic heatmaps -> height scales with row count
#     (handled inside source fns as len(rows)*20+offset; we still set width and
#      enforce a floor height so kaleido renders a sane canvas)
SIZE_OVERRIDES = {
    "fig1_topic_map": dict(width=1100, height=900),
    "fig2_top_words": dict(width=2400, height=3600),  # 3 cols x 7 rows; widened 1500->2400 + taller so panels/titles/x-ticks are well spread out
    "fig3_topics_over_time": dict(width=1300, height=850),
    "fig4_temporal_heatmap": dict(width=1200),               # height set by source (len*20+100); floored below
    "fig5_topic_sizes": dict(width=1200, height=700),
    "fig6_trend_summary": dict(width=1200, height=800),
    "fig7_hierarchy": dict(width=1300, height=1100),
    "fig8_journal_topic_heatmap": dict(width=1100),          # height set by source (len*20+120); floored below
    "fig9_journal_corpus_bars": dict(width=1100, height=650),
    "fig10_hot_topic_journal_stack": dict(width=1200),       # height set by source (len*28+150); floored below
}
# Minimum height floor for the heatmap/stack figures whose source-set height is
# data-driven (guards against a too-short canvas if the topic set is small).
MIN_HEIGHT_FLOOR = {
    "fig4_temporal_heatmap": 900,
    "fig8_journal_topic_heatmap": 900,
    "fig10_hot_topic_journal_stack": 450,
}

# Top margin (px, pre-scale) applied after the baked-in title is stripped. Tight
# by default so the freed title strip is reclaimed; fig2 needs headroom because
# its multi-line subplot titles are anchored at the top edge and grow upward into
# the margin (clipping otherwise). Top margin is INSIDE the canvas, so changing
# it does NOT change width/height / aspect ratio.
DEFAULT_TOP_MARGIN = 10
TOP_MARGIN_OVERRIDES = {
    "fig2_top_words": 190,
    # fig3's journal entry-year markers are top-anchored annotations ("Spine",
    # "Eur Spine J", ...) sitting at the plot's top edge; the tight default
    # margin clips them. Add headroom (inside the canvas, so width/height and
    # aspect ratio are unchanged).
    "fig3_topics_over_time": 55,
}


# ─────────────────────────────────────────────────────────────────────────────
# Defensive kaleido fix: kaleido 0.2.1's launcher shell script does an unquoted
# `cd $DIR` / `./bin/kaleido $@`, which breaks when the venv path contains a
# space (this project lives in ".../BERTopic All-Spine"). Patch the launcher in
# place so write_image works. No-op if already patched or file absent.
# ─────────────────────────────────────────────────────────────────────────────
def _ensure_kaleido_path_fix() -> None:
    try:
        import kaleido  # noqa: F401
    except Exception:
        return
    launcher = Path(kaleido.__file__).resolve().parent / "executable" / "kaleido"
    if not launcher.exists():
        return
    try:
        text = launcher.read_text()
    except Exception:
        return
    if "cd $DIR" in text or "./bin/kaleido $@" in text:
        patched = text.replace("cd $DIR", 'cd "$DIR"').replace(
            "./bin/kaleido $@", './bin/kaleido "$@"'
        )
        try:
            launcher.write_text(patched)
            st = os.stat(launcher)
            os.chmod(launcher, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
            print(f"  [kaleido] patched launcher for spaces-in-path: {launcher}")
        except Exception as e:  # noqa: BLE001
            print(f"  [kaleido] WARNING could not patch launcher ({e}); "
                  f"write_image may fail if the path contains a space.")


# ─────────────────────────────────────────────────────────────────────────────
# write_html -> write_image capture machinery
# ─────────────────────────────────────────────────────────────────────────────
_CAPTURED: dict[str, go.Figure] = {}
_CURRENT_STEM: list[str] = []  # acts as a 1-slot stack for the active stem
_ORIG_WRITE_HTML = go.Figure.write_html


def _stem_from_html_path(path) -> str | None:
    """Map an outgoing write_html path like '.../fig2_top_words_ALL.html' to its
    required stem 'fig2_top_words'. Returns None if it doesn't match any stem."""
    name = Path(str(path)).name
    for stem in REQUIRED_STEMS:
        if name == f"{stem}_{JOURNAL}.html":
            return stem
    return None


def _capturing_write_html(self, path, *args, **kwargs):  # noqa: ANN001
    """Replacement for Figure.write_html: capture the figure instead of writing
    HTML. Keyed by the stem inferred from the path (falls back to the
    explicitly-set current stem)."""
    stem = _stem_from_html_path(path) or (_CURRENT_STEM[0] if _CURRENT_STEM else None)
    if stem is not None:
        _CAPTURED[stem] = self
    # Intentionally do NOT write the HTML (we only want PNGs from this script).
    return None


def _apply_overrides_and_write(stem: str, fig: go.Figure) -> Path:
    """Apply size overrides + height floor, then write the PNG. Returns path."""
    over = dict(SIZE_OVERRIDES.get(stem, {}))

    # Enforce a height floor for data-driven-height figures.
    floor = MIN_HEIGHT_FLOOR.get(stem)
    if floor is not None:
        cur_h = None
        try:
            cur_h = fig.layout.height
        except Exception:
            cur_h = None
        target_h = max(int(cur_h) if cur_h else 0, floor)
        over["height"] = target_h

    if over:
        fig.update_layout(**over)

    # ── (Step 4) Remove the baked-in plot title from ALL 10 figures and reclaim
    # the freed strip via a tight top margin. Word captions carry the
    # description, so no on-figure title is wanted. This must NOT change
    # width/height (only title + top margin), so aspect ratios are preserved.
    # margin_t updates ONLY the top component (leaves l/r/b as set by the source).
    #
    # fig2's subplot titles are top-anchored annotations (y=1, yanchor=bottom)
    # that grow upward INTO the top margin; a 3-line wrapped title needs headroom
    # or its upper lines clip off-canvas. Give it a larger top margin (still
    # inside the fixed canvas, so width/height are unchanged). All others get the
    # tight value since they have no top-anchored content.
    top_margin = TOP_MARGIN_OVERRIDES.get(stem, DEFAULT_TOP_MARGIN)
    fig.update_layout(title=None, title_text=None, margin_t=top_margin)

    out_path = PNG_DIR / f"{stem}_{JOURNAL}.png"
    fig.write_image(str(out_path), scale=SCALE)
    return out_path


# ─────────────────────────────────────────────────────────────────────────────
# Import the authoritative figure builders (dirs start with a digit, so we
# extend sys.path and import the modules by their plain file names).
# ─────────────────────────────────────────────────────────────────────────────
def _import_builders():
    sys.path.insert(0, str(VIZ_DIR))
    sys.path.insert(0, str(ANALYSIS_DIR))
    import generate_figures as gf  # type: ignore
    import journal_breakdown as jb  # type: ignore
    return gf, jb


def main() -> int:
    print(f"Project root: {ROOT}")
    print(f"PNG output:   {PNG_DIR}")
    PNG_DIR.mkdir(parents=True, exist_ok=True)

    _ensure_kaleido_path_fix()

    gf, jb = _import_builders()

    # ---- Load shared data via the source loaders (single source of truth) ----
    # fig1–fig7 inputs
    model, topic_info, doc_topics, temporal_trends, topics_over_time = gf.load_data(JOURNAL)

    # fig8–fig10 inputs (reuse journal_breakdown helpers — do NOT re-implement math)
    jb_doc_topics = jb.pd.read_csv(TABLES_DIR / f"doc_topics_{JOURNAL}.csv")
    jb_topic_info = jb.pd.read_csv(TABLES_DIR / f"topic_info_{JOURNAL}.csv")
    llm_labels = jb.load_llm_labels(JOURNAL)
    trends_primary = jb.load_primary_trends(JOURNAL)
    label_for = jb.build_label_resolver(jb_topic_info, llm_labels)

    count_mat = jb.build_count_matrix(jb_doc_topics)
    t3_pct_within_topic = jb.table_pct_within_topic(count_mat, label_for)
    t4_corpus_summary = jb.table_journal_corpus_summary(jb_doc_topics, label_for)

    contrib = None
    if trends_primary is not None and {"trend_class", "topic_id"} <= set(trends_primary.columns):
        contrib = jb.table_journal_contrib_hot_emerging(t3_pct_within_topic, trends_primary, label_for)

    # ---- Build (stem -> zero-arg builder that calls the original fig fn) ----
    # Each lambda calls the real source function; that function internally calls
    # fig.write_html(...), which our patched write_html captures into _CAPTURED.
    builders: list[tuple[str, callable]] = [
        ("fig1_topic_map", lambda: gf.fig1_topic_map(model, JOURNAL)),
        ("fig2_top_words", lambda: gf.fig2_top_words(model, topic_info, JOURNAL)),
        ("fig3_topics_over_time",
         lambda: gf.fig3_topics_over_time(model, topics_over_time, temporal_trends, JOURNAL)),
        ("fig4_temporal_heatmap",
         lambda: gf.fig4_temporal_heatmap(doc_topics, temporal_trends, JOURNAL)),
        ("fig5_topic_sizes", lambda: gf.fig5_topic_sizes(temporal_trends, JOURNAL)),
        ("fig6_trend_summary", lambda: gf.fig6_trend_summary(temporal_trends, JOURNAL)),
        ("fig7_hierarchy", lambda: gf.fig7_hierarchy(model, JOURNAL)),
        ("fig8_journal_topic_heatmap",
         lambda: jb.fig8_journal_topic_heatmap(t3_pct_within_topic, count_mat, JOURNAL)),
        ("fig9_journal_corpus_bars",
         lambda: jb.fig9_journal_corpus_bars(jb_doc_topics, t4_corpus_summary, JOURNAL)),
        ("fig10_hot_topic_journal_stack",
         lambda: jb.fig10_hot_topic_journal_stack(contrib, JOURNAL)),
    ]

    # ---- Render each independently; collect failures but keep going ----
    go.Figure.write_html = _capturing_write_html  # install the interceptor
    produced: list[tuple[str, Path, int]] = []
    failures: list[tuple[str, str]] = []
    try:
        for stem, build in builders:
            _CAPTURED.pop(stem, None)
            _CURRENT_STEM[:] = [stem]
            try:
                build()  # runs the source fn, which captures the figure
                fig = _CAPTURED.get(stem)
                if fig is None:
                    raise RuntimeError(
                        "source builder did not produce a figure "
                        "(write_html was not called — figure may have been skipped)"
                    )
                out_path = _apply_overrides_and_write(stem, fig)
                size = out_path.stat().st_size
                produced.append((stem, out_path, size))
                print(f"  wrote {out_path.name}  ({size:,} bytes)")
            except Exception as e:  # noqa: BLE001
                failures.append((stem, f"{type(e).__name__}: {e}"))
                print(f"  FAILED {stem}: {type(e).__name__}: {e}")
                traceback.print_exc()
            finally:
                _CURRENT_STEM[:] = []
    finally:
        go.Figure.write_html = _ORIG_WRITE_HTML  # restore

    # ---- Verify all 10 exist and are non-trivial; FAIL LOUDLY otherwise ----
    print()
    print("=" * 70)
    missing_or_small: list[str] = []
    for stem in REQUIRED_STEMS:
        p = PNG_DIR / f"{stem}_{JOURNAL}.png"
        if not p.exists():
            missing_or_small.append(f"{p.name} — MISSING")
        elif p.stat().st_size < 20_000:
            missing_or_small.append(f"{p.name} — only {p.stat().st_size:,} bytes (<20KB)")

    print(f"Produced {len(produced)}/{len(REQUIRED_STEMS)} PNGs in {PNG_DIR}")
    if failures:
        print("\nFailures during rendering:")
        for stem, msg in failures:
            print(f"  - {stem}: {msg}")

    if missing_or_small:
        print("\nERROR: the following required PNGs are missing or too small:")
        for m in missing_or_small:
            print(f"  - {m}")
        print("\nAll 10 PNGs are required — exiting non-zero.")
        return 1

    print("\nAll 10 required PNGs present and >= 20KB. SUCCESS.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
