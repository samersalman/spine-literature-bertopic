"""
Phase 9: Visualization
=======================
Generates all publication-ready figures.

Figures produced:
  Fig 1: Intertopic distance map (2D UMAP)
  Fig 2: Top words per topic (bar chart)
  Fig 3: Topics over time (line chart)
  Fig 4: Temporal trend heatmap (topics x years)
  Fig 5: Topic size distribution
  Fig 6: Hot/Cold/Emerging/Stable classification summary
  Fig 7: Hierarchical topic tree (dendrogram)

Usage:
    python src/05_visualization/generate_figures.py --journal ARTHROSCOPY

Outputs:
    outputs/figures/fig1_topic_map_ARTHROSCOPY.html
    outputs/figures/fig2_top_words_ARTHROSCOPY.html
    outputs/figures/fig3_topics_over_time_ARTHROSCOPY.html
    outputs/figures/fig4_temporal_heatmap_ARTHROSCOPY.html
    outputs/figures/fig5_topic_sizes_ARTHROSCOPY.html
    outputs/figures/fig6_trend_summary_ARTHROSCOPY.html
    outputs/figures/fig7_hierarchy_ARTHROSCOPY.html
"""

import argparse
import json
import itertools
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from pathlib import Path
from bertopic import BERTopic
from loguru import logger

OUTPUT_FIGURES = Path("outputs/figures")
OUTPUT_FIGURES.mkdir(parents=True, exist_ok=True)
OUTPUT_TABLES = Path("outputs/tables")

TREND_COLORS = {
    "Emerging": "#2ECC71",
    "Hot": "#E74C3C",
    "Stable": "#95A5A6",
    "Cold": "#3498DB",
}

# PubMed entry years per journal — used as vertical markers on year-axis figures.
ENTRY_YEARS = {"Spine": 1978, "Eur Spine J": 1992, "Spine J": 2001,
               "JNS: Spine": 2004, "Global Spine J": 2011, "Spine Deform": 2013}


def _add_entry_year_markers(fig):
    """Add light vertical journal-entry markers; non-fatal if it fails.

    Several journals launched within a few years of each other (Spine J 2001 &
    JNS: Spine 2004; Global Spine J 2011 & Spine Deform 2013), so their
    top-anchored labels collide on the year axis. Stagger alternating labels onto
    two rows via ``annotation_yshift`` so neighbours never share a row. Both rows
    sit inside the figure's top margin (see TOP_MARGIN_OVERRIDES in
    render_figures_png_ALL.py), so no label overlaps the plotted data.
    """
    # Pre-scale px offsets above the plot's top edge; alternated by insertion
    # order so adjacent markers land on different rows (higher vs lower).
    STAGGER = (22, 4)
    for i, (label, year) in enumerate(ENTRY_YEARS.items()):
        try:
            fig.add_vline(
                x=year,
                line_width=1,
                line_dash="dot",
                line_color="grey",
                annotation_text=label,
                annotation_position="top",
                annotation_yshift=STAGGER[i % 2],
            )
        except Exception as e:
            logger.warning(f"Could not add entry-year marker for {label} ({year}): {e}")


# ── Clean clinical topic labels (single source of truth) ─────────────────────────
# Written by src/05_visualization/export_topic_labels_ALL.py from the canonical
# CLINICAL_LABELS dict, so figure labels match the tables verbatim.
def load_clean_labels(journal: str) -> dict[int, str]:
    """Return {int topic_id: clean clinical name} from topic_labels_llm_*.json.

    Empty dict if the JSON is absent (run export_topic_labels_ALL.py first).
    """
    path = OUTPUT_TABLES / f"topic_labels_llm_{journal}.json"
    if not path.exists():
        logger.warning(
            f"{path.name} not found — figures will fall back to raw model names. "
            f"Run src/05_visualization/export_topic_labels_ALL.py first."
        )
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return {int(k): str(v) for k, v in raw.items()}
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Could not parse {path.name} ({e}) — proceeding without clean labels")
        return {}


def soft_wrap(text: str, width: int = 28) -> str:
    """Insert <br> at EXISTING spaces only so long labels wrap without colliding.

    HARD INVARIANT: result.replace("<br>", " ") == text (characters never altered;
    breaks never land inside a word). Greedy line-fill on whitespace boundaries.
    """
    if not isinstance(text, str) or not text:
        return text
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        if cur == "":
            cur = w
        elif len(cur) + 1 + len(w) <= width:
            cur = cur + " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return "<br>".join(lines)


def _relabel_topic_slider(fig, journal: str) -> None:
    """Rewrite fig1's animation-slider step labels from 'Topic N' to clean names.

    BERTopic 0.16.4's ``visualize_topics`` ignores ``custom_labels`` for the
    slider that selects which topic is highlighted, so its 37 step labels stay
    'Topic 0'..'Topic 36'. We map each 'Topic N' label to the clean clinical name
    (soft-wrapped) so the static PNG carries NO numeric 'Topic N' prefixes.
    Non-fatal if the figure has no slider.
    """
    clean = load_clean_labels(journal)
    if not clean:
        return
    sliders = getattr(fig.layout, "sliders", None)
    if not sliders:
        return
    import re
    for slider in sliders:
        for step in slider.steps:
            lbl = step.label
            if not isinstance(lbl, str):
                continue
            m = re.fullmatch(r"\s*Topic\s+(\d+)\s*", lbl)
            if m:
                tid = int(m.group(1))
                if tid in clean:
                    step.label = soft_wrap(clean[tid])


def load_data(journal: str):
    model = BERTopic.load(f"outputs/models/bertopic_model_{journal}")
    topic_info = pd.read_csv(OUTPUT_TABLES / f"topic_info_{journal}.csv")
    doc_topics = pd.read_csv(OUTPUT_TABLES / f"doc_topics_{journal}.csv")
    temporal_trends = pd.read_csv(OUTPUT_TABLES / f"temporal_trends_{journal}.csv")

    tot_path = OUTPUT_TABLES / f"topics_over_time_{journal}.csv"
    topics_over_time = pd.read_csv(tot_path) if tot_path.exists() else None

    # Clean clinical names (single source of truth = CLINICAL_LABELS).
    clean = load_clean_labels(journal)
    if clean:
        # (Step 2) Custom px plots fig4/fig5/fig6 prefer an `llm_label` column.
        temporal_trends["llm_label"] = temporal_trends["topic_id"].map(clean)
        # (Step 3) Built-in viz fig1/fig2/fig3/fig7 read the model's custom labels.
        # set_topic_labels expects {topic_id: label} for the represented topics.
        try:
            model.set_topic_labels({tid: name for tid, name in clean.items()})
        except Exception as e:  # noqa: BLE001
            logger.warning(f"model.set_topic_labels failed ({e}) — built-in viz may show raw names")

    return model, topic_info, doc_topics, temporal_trends, topics_over_time


def fig1_topic_map(model, journal):
    """Intertopic distance map using BERTopic built-in."""
    # NB: passing title=None to the BERTopic built-ins yields a literal "None"
    # title string; we omit the arg and let render_figures_png_ALL strip the
    # default title centrally. Slider step labels (Topic N) are remapped to clean
    # names below since custom_labels=True does not touch them in 0.16.4.
    fig = model.visualize_topics(custom_labels=True)
    _relabel_topic_slider(fig, journal)
    fig.write_html(OUTPUT_FIGURES / f"fig1_topic_map_{journal}.html")
    logger.info("Fig 1: Topic map saved")


def fig2_top_words(model, topic_info, journal, top_n=20, n_words=10, columns=3):
    """Bar chart of top words for top N topics by document count.

    Hand-built 3-column subplot grid that mirrors BERTopic 0.16.4's
    visualize_barchart (bertopic/plotting/_barchart.py) — same topic selection,
    same per-topic words/scores from model.get_topic, same colour cycle, same
    clinical-label subplot titles — but with 3 columns (BERTopic hardcodes 4),
    wider inter-panel spacing, and larger fonts so the words (y), scores (x), and
    subplot titles read at >=10 pt when the figure is embedded 6.5" wide in the
    Word doc. The 4-column built-in cannot reach 10 pt without words colliding
    into the neighbouring panel.

    Subplot titles come from model.custom_labels_ (set by load_data from the
    canonical CLINICAL_LABELS, exactly the source BERTopic's custom_labels=True
    uses) and are soft_wrap()-ped at spaces, so the label-consistency invariant
    holds: each title de-wraps EXACTLY to its canonical clinical name
    (verify_consistency.py CHECK 2). Font px are starting points tuned by
    inspecting the rendered PNG; target pt = px * 468 / 1500 (>=10 pt).
    """
    top_topics = topic_info[topic_info["Topic"] != -1].nlargest(top_n, "Count")["Topic"].tolist()

    # BERTopic's colour cycle (unchanged).
    colors = itertools.cycle(
        ["#D55E00", "#0072B2", "#CC79A7", "#E69F00", "#56B4E9", "#009E73", "#F0E442"]
    )

    # Subplot titles = clean clinical names from the model's custom labels (same
    # source BERTopic's custom_labels=True uses), soft-wrapped at spaces. Wrap
    # width 28 keeps each title line comfortably inside the (now wider) panel so
    # it no longer overflows into the inter-panel gap; the extra wrapped line just
    # uses the ample vertical room. Fall back to "Topic N" only if custom labels
    # were never set.
    if model.custom_labels_ is not None:
        subplot_titles = [
            soft_wrap(model.custom_labels_[t + model._outliers], width=28) for t in top_topics
        ]
    else:
        subplot_titles = [f"Topic {t}" for t in top_topics]

    rows = int(np.ceil(len(top_topics) / columns))
    # horizontal_spacing 0.16: with the wide W=2400 canvas (below) each panel is
    # ~544 px (vs ~320 px at the old W=1500) and the inter-panel gap is ~384 px, so
    # long y-tick words ("reconstruction", "instrumentation") and the subplot
    # titles sit well clear of their neighbours. vertical_spacing set to
    # 0.36/rows for a little extra breathing room between rows.
    fig = make_subplots(
        rows=rows,
        cols=columns,
        shared_xaxes=False,
        horizontal_spacing=0.16,
        vertical_spacing=0.36 / rows if rows > 1 else 0,
        subplot_titles=subplot_titles,
    )

    row, column = 1, 1
    for t in top_topics:
        words = [word + "  " for word, _ in model.get_topic(t)][:n_words][::-1]
        scores = [score for _, score in model.get_topic(t)][:n_words][::-1]
        fig.add_trace(
            go.Bar(x=scores, y=words, orientation="h", marker_color=next(colors)),
            row=row,
            col=column,
        )
        if column == columns:
            column = 1
            row += 1
        else:
            column += 1

    # Canvas widened 1500 -> 2400 px and 3400 -> 3600 px tall to spread the panels
    # out: at the fixed 6.5" embed this makes the figure proportionally wider so
    # the 3 panels per row get generous breathing room instead of being squeezed.
    # Fonts read ~6.6 pt at the 6.5" embed (pt ~= px * 468 / 2400); the figure is a
    # large, near-full-page main figure, so legibility holds. nticks=3 (was 4)
    # keeps the small x-axis decimals from crowding inside each panel.
    fig.update_layout(
        template="plotly_white",
        showlegend=False,
        width=2400,
        height=3600,
        font=dict(size=30),
        hoverlabel=dict(bgcolor="white", font_size=16, font_family="Rockwell"),
    )
    fig.update_xaxes(showgrid=True, tickfont=dict(size=28), nticks=3, tickangle=0)
    fig.update_yaxes(showgrid=True, tickfont=dict(size=28), tickmode="linear", dtick=1)  # label every term
    for ann in fig.layout.annotations:  # subplot-title annotations made by make_subplots
        ann.font.size = 34

    fig.write_html(OUTPUT_FIGURES / f"fig2_top_words_{journal}.html")
    logger.info("Fig 2: Top words saved")


def fig3_topics_over_time(model, topics_over_time, temporal_trends, journal, top_n=20):
    """Topics over time line chart for top N topics."""
    if topics_over_time is None:
        logger.warning("Topics over time data not available — skipping Fig 3")
        return

    top_topics = temporal_trends.nlargest(top_n, "n_documents")["topic_id"].tolist()
    fig = model.visualize_topics_over_time(
        topics_over_time,
        topics=top_topics,
        custom_labels=True,
    )

    # (Step 5) Make the ~20 lines distinguishable WITHOUT color for B&W print
    #: cycle dash patterns + sparse cycled marker symbols
    # across the data traces, iterating by trace index. Skip the entry-year
    # vline annotation traces (those have no y data / are added below).
    dash_cycle = ["solid", "dash", "dot", "dashdot", "longdash", "longdashdot"]
    symbol_cycle = ["circle", "square", "diamond", "triangle-up", "x",
                    "cross", "star", "triangle-down", "pentagon", "hexagon"]
    line_idx = 0
    for tr in fig.data:
        # Only restyle the per-topic line traces (scatter w/ y data).
        if tr.type != "scatter" or tr.y is None or len(tr.y) == 0:
            continue
        tr.mode = "lines+markers"
        tr.line.dash = dash_cycle[line_idx % len(dash_cycle)]
        tr.marker.symbol = symbol_cycle[line_idx % len(symbol_cycle)]
        tr.marker.size = 5
        tr.marker.opacity = 0.55
        line_idx += 1

    _add_entry_year_markers(fig)
    fig.write_html(OUTPUT_FIGURES / f"fig3_topics_over_time_{journal}.html")
    logger.info("Fig 3: Topics over time saved")


def fig4_temporal_heatmap(doc_topics, temporal_trends, journal):
    """Heatmap: topics (rows) x year bins (cols), color = normalized frequency."""
    doc_topics = doc_topics.copy()
    doc_topics["year_bin"] = (doc_topics["year"] // 5 * 5).astype(str) + "–" + \
                              ((doc_topics["year"] // 5 * 5) + 4).astype(str)

    pivot = doc_topics[doc_topics["topic_id"] != -1].groupby(
        ["topic_id", "year_bin"]
    ).size().unstack(fill_value=0)

    # Normalize by row (within-topic)
    pivot_norm = pivot.div(pivot.sum(axis=1), axis=0) * 100

    # Get topic labels
    label_map = {}
    if "llm_label" in temporal_trends.columns:
        label_map = temporal_trends.set_index("topic_id")["llm_label"].dropna().to_dict()
    elif "topic_name" in temporal_trends.columns:
        label_map = temporal_trends.set_index("topic_id")["topic_name"].to_dict()

    # Rows are only ~20px tall, so wrapping a long name to multiple lines would
    # overlap neighbouring rows. Keep labels single-line; plotly auto-expands the
    # left margin to fit the longest horizontal tick text.
    pivot_norm.index = [label_map.get(i, f"Topic {i}") for i in pivot_norm.index]

    # Sort rows by trend class (Emerging → Hot → Stable → Cold).
    # Build name→trend directly to avoid a fragile reverse-lookup through label_map.
    trend_map = temporal_trends.set_index("topic_id")["trend_class"].to_dict()
    trend_order = {"Emerging": 0, "Hot": 1, "Stable": 2, "Cold": 3}
    name_to_trend = {
        label_map.get(tid, f"Topic {tid}"): trend_map.get(tid, "Stable")
        for tid in trend_map
    }
    sorted_idx = sorted(
        pivot_norm.index,
        key=lambda x: trend_order.get(name_to_trend.get(x, "Stable"), 2),
    )
    pivot_norm = pivot_norm.loc[sorted_idx]

    fig = px.imshow(
        pivot_norm,
        labels=dict(x="Year Range", y="Topic", color="% of Topic Docs"),
        title=None,
        color_continuous_scale="RdYlGn",
        aspect="auto",
    )
    fig.update_layout(height=max(400, len(pivot_norm) * 20 + 100))
    fig.write_html(OUTPUT_FIGURES / f"fig4_temporal_heatmap_{journal}.html")
    logger.info("Fig 4: Temporal heatmap saved")


def fig5_topic_sizes(temporal_trends, journal):
    """Bar chart of topic sizes, colored by trend class."""
    df = temporal_trends.sort_values("n_documents", ascending=False).head(30).copy()
    label_col = "llm_label" if "llm_label" in df.columns else "topic_name"
    df["label"] = df[label_col].fillna(df["topic_id"].astype(str))
    # Labels are rotated -45°, which separates them horizontally; keep them
    # single-line (wrapping stacks lines that collide along the bottom axis).

    fig = px.bar(
        df,
        x="label",
        y="n_documents",
        color="trend_class",
        color_discrete_map=TREND_COLORS,
        title=None,
        labels={"label": "Topic", "n_documents": "Number of Documents"},
    )
    fig.update_layout(xaxis_tickangle=-45, height=600)
    fig.write_html(OUTPUT_FIGURES / f"fig5_topic_sizes_{journal}.html")
    logger.info("Fig 5: Topic sizes saved")


def fig6_trend_summary(temporal_trends, journal):
    """Summary figure: scatter of slope vs. document count, colored by trend."""
    df = temporal_trends.copy()
    label_col = "llm_label" if "llm_label" in df.columns else "topic_name"
    df["label"] = df[label_col].fillna(df["topic_id"].astype(str))

    # (Step 6) Declutter the busy lower-middle: keep ALL points plotted but label
    # ONLY (a) every Emerging topic and (b) the single Cold topic with the most
    # documents. The set is computed from the data (no hardcoded ids).
    label_ids = set(temporal_trends.loc[temporal_trends["trend_class"] == "Emerging", "topic_id"])
    cold = temporal_trends[temporal_trends["trend_class"] == "Cold"]
    if not cold.empty:
        label_ids.add(int(cold.loc[cold["n_documents"].idxmax(), "topic_id"]))
    # Soft-wrap labelled names at spaces so they don't collide (Step 7 invariant).
    df["text_label"] = df.apply(
        lambda r: soft_wrap(r["label"]) if r["topic_id"] in label_ids else "", axis=1
    )

    fig = px.scatter(
        df,
        x="slope",
        y="n_documents",
        color="trend_class",
        color_discrete_map=TREND_COLORS,
        text="text_label",
        size="n_documents",
        title=None,
        labels={"slope": "Annual Growth Rate (% publications)", "n_documents": "Total Documents"},
        hover_data=["p_value", "r_squared", "peak_year"],
    )
    fig.add_vline(x=0, line_dash="dash", line_color="gray", opacity=0.5)
    fig.update_traces(textposition="top center", textfont_size=9)
    fig.update_layout(height=700)
    fig.write_html(OUTPUT_FIGURES / f"fig6_trend_summary_{journal}.html")
    logger.info("Fig 6: Trend summary saved")


def fig7_hierarchy(model, journal):
    """Hierarchical topic clustering dendrogram."""
    fig = model.visualize_hierarchy(custom_labels=True)
    fig.write_html(OUTPUT_FIGURES / f"fig7_hierarchy_{journal}.html")
    logger.info("Fig 7: Hierarchy saved")


def generate_all_figures(journal: str = "ALL"):
    logger.info(f"Generating all figures for {journal}...")
    model, topic_info, doc_topics, temporal_trends, topics_over_time = load_data(journal)

    fig1_topic_map(model, journal)
    fig2_top_words(model, topic_info, journal)
    fig3_topics_over_time(model, topics_over_time, temporal_trends, journal)
    fig4_temporal_heatmap(doc_topics, temporal_trends, journal)
    fig5_topic_sizes(temporal_trends, journal)
    fig6_trend_summary(temporal_trends, journal)
    fig7_hierarchy(model, journal)

    logger.success(f"All figures saved to outputs/figures/")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", default="ALL")
    args = parser.parse_args()
    generate_all_figures(args.journal)
