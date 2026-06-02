"""
Phase 7b: Journal Breakdown of the Pooled Topic Model
======================================================
Stratifies the SINGLE pooled ("All-Spine") BERTopic model by `journal_key`.

The pooled model is fit once over all journals together; this script does NOT
re-fit anything. It simply slices the per-document topic assignments
(`doc_topics_ALL.csv`) by their source journal to expose which journals drive
which topics, how each journal's corpus is composed, and — when temporal trend
classifications are available — which journals are behind the Hot/Emerging
topics.

Usage:
    python src/04_analysis/journal_breakdown.py --journal ALL

Inputs (relative to project root):
    outputs/tables/doc_topics_{journal}.csv                  (REQUIRED)
    outputs/tables/topic_info_{journal}.csv                  (REQUIRED)
    outputs/tables/temporal_trends_{journal}_primary2013.csv (OPTIONAL)
    outputs/tables/topic_labels_llm_{journal}.json           (OPTIONAL)

Outputs (Tables → outputs/tables/, Figures → outputs/figures/):
    topic_by_journal_counts_{journal}.csv
    topic_by_journal_pct_within_journal_{journal}.csv
    topic_by_journal_pct_within_topic_{journal}.csv
    journal_corpus_summary_{journal}.csv
    topic_by_journal_era_{journal}.csv
    journal_contrib_hot_emerging_{journal}.csv          (only if primary trends exist)
    fig8_journal_topic_heatmap_{journal}.html
    fig9_journal_corpus_bars_{journal}.html
    fig10_hot_topic_journal_stack_{journal}.html        (only if primary trends exist)
"""

import argparse
import json
import sys
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from loguru import logger

OUTPUT_TABLES = Path("outputs/tables")
OUTPUT_FIGURES = Path("outputs/figures")
for d in [OUTPUT_TABLES, OUTPUT_FIGURES]:
    d.mkdir(parents=True, exist_ok=True)

# ── Canonical journal metadata ──────────────────────────────────────────────────
JOURNAL_ORDER = ["SPINE", "EUR_SPINE", "SPINE_J", "JNS_SPINE", "GLOBAL_SPINE", "SPINE_DEF"]
PRETTY = {"SPINE": "Spine", "EUR_SPINE": "Eur Spine J", "SPINE_J": "Spine J",
          "JNS_SPINE": "JNS: Spine", "GLOBAL_SPINE": "Global Spine J", "SPINE_DEF": "Spine Deform"}
ENTRY_YEAR = {"SPINE": 1976, "EUR_SPINE": 1992, "SPINE_J": 2001,
              "JNS_SPINE": 2004, "GLOBAL_SPINE": 2011, "SPINE_DEF": 2013}

# Trend → color, matching generate_figures.py so journal colors stay consistent
# with the rest of the figure set is handled separately; for journals we use a
# stable qualitative palette keyed to JOURNAL_ORDER.
JOURNAL_COLORS = {
    "Spine": "#1f77b4",
    "Eur Spine J": "#ff7f0e",
    "Spine J": "#2ca02c",
    "JNS: Spine": "#d62728",
    "Global Spine J": "#9467bd",
    "Spine Deform": "#8c564b",
}

# Era boundaries (shared by table 5 and any era-stacked figure)
ERA_ORDER = ["pre-2000", "2000-2012", "2013-26"]


def era_for_year(year) -> str:
    """Bucket a publication year into one of the three study eras."""
    if pd.isna(year):
        return "2013-26"  # treat unknown years conservatively as most-recent era
    y = int(year)
    if y < 2000:
        return "pre-2000"
    elif y <= 2012:
        return "2000-2012"
    else:
        return "2013-26"


def build_label_resolver(topic_info: pd.DataFrame, llm_labels: dict):
    """
    Return a function tid -> display label.

    Preference order: LLM label → topic_info `Name` → f"Topic {tid}".
    """
    name_map = {}
    if topic_info is not None and "Topic" in topic_info.columns and "Name" in topic_info.columns:
        name_map = topic_info.set_index("Topic")["Name"].to_dict()

    llm_labels = llm_labels or {}

    def label_for(tid) -> str:
        if tid in llm_labels and llm_labels[tid]:
            return str(llm_labels[tid])
        name = name_map.get(tid)
        if isinstance(name, str) and name.strip():
            return name
        return f"Topic {tid}"

    return label_for


def load_llm_labels(journal: str) -> dict:
    """Load optional {topic_id: label} map (keys cast to int). Empty dict if absent."""
    llm_path = OUTPUT_TABLES / f"topic_labels_llm_{journal}.json"
    if not llm_path.exists():
        return {}
    try:
        raw = json.loads(llm_path.read_text())
        return {int(k): v for k, v in raw.items()}
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Could not parse {llm_path.name} ({e}) — proceeding without LLM labels")
        return {}


def load_primary_trends(journal: str):
    """Load optional temporal-trends (primary 2013) table. None if absent."""
    trends_path = OUTPUT_TABLES / f"temporal_trends_{journal}_primary2013.csv"
    if not trends_path.exists():
        logger.warning(
            f"Optional file {trends_path.name} not found — "
            f"skipping Hot/Emerging outputs (fig10 + journal_contrib_hot_emerging table); "
            f"all other outputs will still be produced."
        )
        return None
    return pd.read_csv(trends_path)


# ── Table builders ──────────────────────────────────────────────────────────────

def build_count_matrix(doc_topics: pd.DataFrame) -> pd.DataFrame:
    """
    Topic × journal raw-count matrix (includes topic -1; callers drop it where
    required). Columns reindexed to JOURNAL_ORDER so every journal exists even
    if it contributed zero docs.
    """
    mat = pd.crosstab(doc_topics["topic_id"], doc_topics["journal_key"])
    mat = mat.reindex(columns=JOURNAL_ORDER, fill_value=0)
    return mat


def table_counts(count_mat: pd.DataFrame, label_for) -> pd.DataFrame:
    """Table 1: raw counts (topics × journals) + topic_label + total. Excludes -1."""
    df = count_mat.drop(index=-1, errors="ignore").copy()
    df.insert(0, "topic_label", [label_for(tid) for tid in df.index])
    df["total"] = df[JOURNAL_ORDER].sum(axis=1)
    df = df.reset_index().rename(columns={"index": "topic_id"})
    return df


def table_pct_within_journal(count_mat: pd.DataFrame, label_for) -> pd.DataFrame:
    """
    Table 2: column-normalized %. Within each journal, % of that journal's docs
    falling in each topic. Each journal column sums ~100. Excludes -1.
    """
    df = count_mat.drop(index=-1, errors="ignore").astype(float).copy()
    col_tot = df[JOURNAL_ORDER].sum(axis=0).replace(0, np.nan)
    df[JOURNAL_ORDER] = (df[JOURNAL_ORDER] / col_tot * 100).round(4)
    df = df.fillna(0.0)
    df.insert(0, "topic_label", [label_for(tid) for tid in df.index])
    df = df.reset_index().rename(columns={"index": "topic_id"})
    return df


def table_pct_within_topic(count_mat: pd.DataFrame, label_for) -> pd.DataFrame:
    """
    Table 3: row-normalized %. Within each topic, % of that topic's docs coming
    from each journal ("journal contribution to each topic"). Each topic row
    sums ~100. Excludes -1.
    """
    df = count_mat.drop(index=-1, errors="ignore").astype(float).copy()
    row_tot = df[JOURNAL_ORDER].sum(axis=1).replace(0, np.nan)
    df[JOURNAL_ORDER] = df[JOURNAL_ORDER].div(row_tot, axis=0).mul(100).round(4)
    df = df.fillna(0.0)
    df.insert(0, "topic_label", [label_for(tid) for tid in df.index])
    df = df.reset_index().rename(columns={"index": "topic_id"})
    return df


def table_journal_corpus_summary(doc_topics: pd.DataFrame, label_for) -> pd.DataFrame:
    """
    Table 4: one row per journal (in JOURNAL_ORDER) with corpus-level summary
    stats and the dominant (most-frequent non-noise) topic.
    """
    total = len(doc_topics)
    rows = []
    for jk in JOURNAL_ORDER:
        sub = doc_topics[doc_topics["journal_key"] == jk]
        n_docs = len(sub)

        if n_docs > 0 and sub["year"].notna().any():
            min_year = int(sub["year"].min())
            max_year = int(sub["year"].max())
            span = max_year - min_year + 1
        else:
            min_year = max_year = span = np.nan

        non_noise = sub[sub["topic_id"] != -1]
        n_topics_present = int(non_noise["topic_id"].nunique())

        if len(non_noise) > 0:
            dom = non_noise["topic_id"].value_counts().idxmax()
            dominant_topic_id = int(dom)
            dominant_topic_label = label_for(dominant_topic_id)
        else:
            dominant_topic_id = np.nan
            dominant_topic_label = ""

        rows.append({
            "journal_key": jk,
            "pretty": PRETTY[jk],
            "n_docs": n_docs,
            "min_year": min_year,
            "max_year": max_year,
            "span": span,
            "pct_of_pool": round(n_docs / total * 100, 4) if total else 0.0,
            "n_topics_present": n_topics_present,
            "dominant_topic_id": dominant_topic_id,
            "dominant_topic_label": dominant_topic_label,
            "entry_year": ENTRY_YEAR[jk],
        })
    return pd.DataFrame(rows)


def table_topic_by_journal_era(doc_topics: pd.DataFrame, label_for) -> pd.DataFrame:
    """
    Table 5: long format topic × journal × era counts. Excludes -1.
    """
    df = doc_topics[doc_topics["topic_id"] != -1].copy()
    df["era"] = df["year"].apply(era_for_year)
    grp = (
        df.groupby(["topic_id", "journal_key", "era"]).size().reset_index(name="n")
    )
    grp["topic_label"] = grp["topic_id"].map(label_for)
    grp["journal_key"] = pd.Categorical(grp["journal_key"], categories=JOURNAL_ORDER, ordered=True)
    grp["era"] = pd.Categorical(grp["era"], categories=ERA_ORDER, ordered=True)
    grp = grp.sort_values(["topic_id", "journal_key", "era"])
    return grp[["topic_id", "topic_label", "journal_key", "era", "n"]]


def table_journal_contrib_hot_emerging(
    pct_within_topic: pd.DataFrame, trends: pd.DataFrame, label_for
) -> pd.DataFrame:
    """
    Table 6 (optional): for each Hot/Emerging topic, its per-journal within-topic
    % contribution (from table 3) plus the leading journal (pretty label).
    """
    hot = trends[trends["trend_class"].isin(["Hot", "Emerging"])].copy()
    if hot.empty:
        logger.warning("No Hot/Emerging topics in primary trends — contribution table will be empty")

    contrib_by_tid = pct_within_topic.set_index("topic_id")
    rows = []
    for _, tr in hot.iterrows():
        tid = int(tr["topic_id"])
        if tid not in contrib_by_tid.index:
            # topic present in trends but absent from pooled doc_topics (e.g. noise) — skip
            continue
        contrib = contrib_by_tid.loc[tid, JOURNAL_ORDER].astype(float)
        # leading journal = max contribution; ties broken by JOURNAL_ORDER via idxmax order
        leading_key = contrib.idxmax() if contrib.sum() > 0 else None
        row = {
            "topic_id": tid,
            "topic_label": label_for(tid),
            "trend_class": tr["trend_class"],
        }
        for jk in JOURNAL_ORDER:
            row[jk] = round(float(contrib[jk]), 4)
        row["leading_journal"] = PRETTY.get(leading_key, "") if leading_key else ""
        rows.append(row)

    cols = ["topic_id", "topic_label", "trend_class"] + JOURNAL_ORDER + ["leading_journal"]
    return pd.DataFrame(rows, columns=cols)


# ── Figure builders (each wrapped in try/except by the caller-side helper) ───────

def _safe_figure(fn, name: str):
    """Run a figure-building function; log + continue on any error (non-fatal)."""
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"{name} failed (non-fatal): {e}")


def fig8_journal_topic_heatmap(
    pct_within_topic: pd.DataFrame, count_mat: pd.DataFrame, journal: str, top_n: int = 40
):
    """Heatmap of within-topic % contribution: top ~N topics (rows) × journals (cols)."""
    totals = count_mat.drop(index=-1, errors="ignore")[JOURNAL_ORDER].sum(axis=1)
    top_tids = totals.sort_values(ascending=False).head(top_n).index.tolist()

    df = pct_within_topic[pct_within_topic["topic_id"].isin(top_tids)].copy()
    # order rows by total count (largest topic at top)
    order = [t for t in top_tids if t in set(df["topic_id"])]
    df["__order"] = df["topic_id"].map({t: i for i, t in enumerate(order)})
    df = df.sort_values("__order")

    z = df[JOURNAL_ORDER].values
    y_labels = df["topic_label"].tolist()
    x_labels = [PRETTY[j] for j in JOURNAL_ORDER]

    fig = px.imshow(
        z,
        x=x_labels,
        y=y_labels,
        labels=dict(x="Journal", y="Topic", color="% of Topic Docs"),
        title=f"<b>Journal contribution to each topic — Pooled Spine Literature ({journal})</b>",
        color_continuous_scale="RdYlGn",
        aspect="auto",
    )
    fig.update_layout(height=max(400, len(y_labels) * 20 + 120))
    fig.write_html(OUTPUT_FIGURES / f"fig8_journal_topic_heatmap_{journal}.html")
    logger.info("Fig 8: Journal-topic heatmap saved")


def fig9_journal_corpus_bars(doc_topics: pd.DataFrame, summary: pd.DataFrame, journal: str):
    """Bar chart of documents per journal, stacked by era (falls within JOURNAL_ORDER)."""
    df = doc_topics.copy()
    df["era"] = df["year"].apply(era_for_year)
    df["pretty"] = df["journal_key"].map(PRETTY)
    df = df[df["journal_key"].isin(JOURNAL_ORDER)]

    grp = df.groupby(["pretty", "era"]).size().reset_index(name="n_docs")
    grp["pretty"] = pd.Categorical(
        grp["pretty"], categories=[PRETTY[j] for j in JOURNAL_ORDER], ordered=True
    )
    grp["era"] = pd.Categorical(grp["era"], categories=ERA_ORDER, ordered=True)
    grp = grp.sort_values(["pretty", "era"])

    fig = px.bar(
        grp,
        x="pretty",
        y="n_docs",
        color="era",
        category_orders={"pretty": [PRETTY[j] for j in JOURNAL_ORDER], "era": ERA_ORDER},
        title=f"<b>Documents per Journal by Era — Pooled Spine Literature ({journal})</b>",
        labels={"pretty": "Journal", "n_docs": "Number of Documents", "era": "Era"},
    )
    fig.update_layout(height=600, xaxis_tickangle=-25)
    fig.write_html(OUTPUT_FIGURES / f"fig9_journal_corpus_bars_{journal}.html")
    logger.info("Fig 9: Journal corpus bars saved")


def fig10_hot_topic_journal_stack(contrib: pd.DataFrame, journal: str):
    """100%-stacked horizontal bars: one bar per Hot/Emerging topic, segments = journals."""
    if contrib is None or contrib.empty:
        logger.warning("No Hot/Emerging contribution rows — skipping Fig 10")
        return

    df = contrib.copy()
    # Largest leading-journal share at top reads best; keep input order otherwise.
    long = df.melt(
        id_vars=["topic_id", "topic_label", "trend_class"],
        value_vars=JOURNAL_ORDER,
        var_name="journal_key",
        value_name="pct",
    )
    long["journal"] = long["journal_key"].map(PRETTY)

    fig = px.bar(
        long,
        x="pct",
        y="topic_label",
        color="journal",
        orientation="h",
        color_discrete_map=JOURNAL_COLORS,
        category_orders={
            "journal": [PRETTY[j] for j in JOURNAL_ORDER],
            "topic_label": df["topic_label"].tolist(),
        },
        title=f"<b>Which journals drive the Hot/Emerging topics ({journal})</b>",
        labels={"pct": "% of Topic Docs (within-topic)", "topic_label": "Topic", "journal": "Journal"},
        hover_data=["trend_class"],
    )
    fig.update_layout(barmode="stack", height=max(400, len(df) * 28 + 150))
    fig.write_html(OUTPUT_FIGURES / f"fig10_hot_topic_journal_stack_{journal}.html")
    logger.info("Fig 10: Hot/Emerging journal stack saved")


# ── Entry point ─────────────────────────────────────────────────────────────────

def run_journal_breakdown(journal: str = "ALL"):
    logger.info(f"Journal breakdown (Phase 7b) for pooled model: {journal}")

    # --- REQUIRED inputs ---
    doc_path = OUTPUT_TABLES / f"doc_topics_{journal}.csv"
    info_path = OUTPUT_TABLES / f"topic_info_{journal}.csv"

    if not doc_path.exists():
        logger.error(f"Required input missing: {doc_path} — run the modeling step first.")
        sys.exit(1)
    if not info_path.exists():
        logger.error(f"Required input missing: {info_path} — run the modeling step first.")
        sys.exit(1)

    doc_topics = pd.read_csv(doc_path)
    topic_info = pd.read_csv(info_path)

    # --- GUARD: journal_key column must exist ---
    if "journal_key" not in doc_topics.columns:
        logger.error(
            f"`journal_key` column missing from {doc_path.name} — re-run "
            f"src/01_data_collection/fetch_pubmed.py (it tags journal_key) and the "
            f"modeling step so the pooled doc_topics carries journal_key."
        )
        sys.exit(1)

    # Warn about any journal_key values outside the canonical set (kept out of the
    # JOURNAL_ORDER-reindexed matrix, so flag them so totals aren't silently off).
    unknown = sorted(set(doc_topics["journal_key"].dropna().unique()) - set(JOURNAL_ORDER))
    if unknown:
        logger.warning(
            f"journal_key values not in JOURNAL_ORDER will be excluded from journal "
            f"columns: {unknown}"
        )

    logger.info(f"Loaded {len(doc_topics)} pooled documents across "
                f"{doc_topics['journal_key'].nunique()} journal_key values")

    # --- OPTIONAL inputs ---
    llm_labels = load_llm_labels(journal)
    if llm_labels:
        logger.info(f"Using {len(llm_labels)} LLM topic labels for display")
    trends = load_primary_trends(journal)

    label_for = build_label_resolver(topic_info, llm_labels)

    # --- Count matrix (built once) ---
    count_mat = build_count_matrix(doc_topics)

    # --- TABLES ---
    t1 = table_counts(count_mat, label_for)
    t1.to_csv(OUTPUT_TABLES / f"topic_by_journal_counts_{journal}.csv", index=False)
    logger.success(f"Saved topic_by_journal_counts_{journal}.csv ({len(t1)} topics)")

    t2 = table_pct_within_journal(count_mat, label_for)
    t2.to_csv(OUTPUT_TABLES / f"topic_by_journal_pct_within_journal_{journal}.csv", index=False)
    logger.success(f"Saved topic_by_journal_pct_within_journal_{journal}.csv")

    t3 = table_pct_within_topic(count_mat, label_for)
    t3.to_csv(OUTPUT_TABLES / f"topic_by_journal_pct_within_topic_{journal}.csv", index=False)
    logger.success(f"Saved topic_by_journal_pct_within_topic_{journal}.csv")

    t4 = table_journal_corpus_summary(doc_topics, label_for)
    t4.to_csv(OUTPUT_TABLES / f"journal_corpus_summary_{journal}.csv", index=False)
    logger.success(f"Saved journal_corpus_summary_{journal}.csv")

    t5 = table_topic_by_journal_era(doc_topics, label_for)
    t5.to_csv(OUTPUT_TABLES / f"topic_by_journal_era_{journal}.csv", index=False)
    logger.success(f"Saved topic_by_journal_era_{journal}.csv ({len(t5)} rows)")

    contrib = None
    if trends is not None:
        if "trend_class" not in trends.columns or "topic_id" not in trends.columns:
            logger.warning(
                "Primary trends file lacks topic_id/trend_class columns — "
                "skipping Hot/Emerging contribution table + Fig 10"
            )
        else:
            contrib = table_journal_contrib_hot_emerging(t3, trends, label_for)
            contrib.to_csv(
                OUTPUT_TABLES / f"journal_contrib_hot_emerging_{journal}.csv", index=False
            )
            logger.success(
                f"Saved journal_contrib_hot_emerging_{journal}.csv "
                f"({len(contrib)} Hot/Emerging topics)"
            )

    # --- FIGURES (each non-fatal) ---
    _safe_figure(lambda: fig8_journal_topic_heatmap(t3, count_mat, journal), "Fig 8")
    _safe_figure(lambda: fig9_journal_corpus_bars(doc_topics, t4, journal), "Fig 9")
    if contrib is not None:
        _safe_figure(lambda: fig10_hot_topic_journal_stack(contrib, journal), "Fig 10")
    else:
        logger.info("Skipping Fig 10 (no primary-trends-derived contribution table)")

    logger.success("Journal breakdown complete — tables in outputs/tables/, figures in outputs/figures/")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Stratify the pooled All-Spine BERTopic model by journal_key (Phase 7b)"
    )
    parser.add_argument("--journal", default="ALL")
    args = parser.parse_args()
    run_journal_breakdown(args.journal)
