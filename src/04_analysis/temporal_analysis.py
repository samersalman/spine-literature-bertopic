"""
Phase 7: Temporal Trend Analysis (All-Spine, pooled multi-journal)
==================================================================
For each topic, fits a linear regression of document *proportion* vs. year
and classifies the trend. Also generates topics-over-time data for visualization.

This is a POOLED multi-journal corpus. The six source journals entered PubMed in
very different years (Spine ~1976 -> Spine Deformity ~2013). In a single pooled
denominator a topic can look spuriously "rising" purely because a journal joined
the pool later (a compositional / Simpson's-paradox artifact). To separate real
field trends from composition artifacts, the analysis is run in SIX layers:

    1. primary2013     ALL journals, 2013->last-complete  (formal classification)
    2. sens2011        ALL journals, 2011->last-complete  (entry sensitivity)
    3. cohortSpineESJ  fixed cohort {SPINE, EUR_SPINE}, full span (composition-proof)
    4. withinjournal   each journal over its own span, BH-FDR within journal
    5. fullrange       ALL journals, min-year->last-complete (descriptive only)
    6. fourjournal2004 {SPINE, EUR_SPINE, SPINE_J, JNS_SPINE}, 2004->last-complete
                       (longer shared window without GLOBAL_SPINE and SPINE_DEF)

Two correctness fixes vs. the single-journal original:
    FIX 1 - data-derived regression window + drop the partial current year.
    FIX 2 - true per-year denominator built only from years that actually have
            documents (no fill_value=1 imputation), drop zero-denominator years.

Usage:
    python src/04_analysis/temporal_analysis.py --journal ALL

Outputs:
    outputs/tables/temporal_trends_ALL.csv                 (alias of primary2013)
    outputs/tables/temporal_trends_ALL_primary2013.csv
    outputs/tables/temporal_trends_ALL_sens2011.csv
    outputs/tables/temporal_trends_ALL_cohortSpineESJ.csv
    outputs/tables/temporal_trends_ALL_withinjournal.csv
    outputs/tables/temporal_trends_ALL_fullrange.csv
    outputs/tables/temporal_trends_ALL_fourjournal2004.csv
    outputs/tables/topics_over_time_ALL.csv
"""

import argparse
from datetime import datetime
import json
import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats
from statsmodels.stats.multitest import multipletests
from loguru import logger
from bertopic import BERTopic

OUTPUT_TABLES = Path("outputs/tables")
OUTPUT_FIGURES = Path("outputs/figures")
for d in [OUTPUT_TABLES, OUTPUT_FIGURES]:
    d.mkdir(parents=True, exist_ok=True)

CURRENT_YEAR = datetime.now().year

# Sort order shared by every layer (Emerging -> Hot -> Stable -> Cold).
TREND_ORDER = {"Emerging": 0, "Hot": 1, "Stable": 2, "Cold": 3}

# Fixed-cohort layer: journals present from the start of the pooled corpus.
COHORT_SPINE_ESJ = ["SPINE", "EUR_SPINE"]

# Four-journal layer: all four are present from 2004 (JNS Spine entry).
COHORT_FOUR_JOURNAL = ["SPINE", "EUR_SPINE", "SPINE_J", "JNS_SPINE"]

# ── Trend Classification ───────────────────────────────────────────────────────

def classify_trend(slope: float, p_adj: float, years: np.ndarray, counts: np.ndarray) -> str:
    """
    Classify a topic's temporal trend using FDR-adjusted p-values.

    Rules (all use BH-adjusted p-value at α=0.05):
    - Emerging: significant positive slope AND ≥60% of documents in last 10 years
    - Hot:      significant positive slope
    - Cold:     significant negative slope
    - Stable:   no significant trend
    """
    alpha = 0.05
    recent_counts = counts[years >= years.max() - 9]
    recent_pct = recent_counts.sum() / counts.sum() if counts.sum() > 0 else 0

    if p_adj < alpha and slope > 0 and recent_pct >= 0.6:
        return "Emerging"
    elif p_adj < alpha and slope > 0:
        return "Hot"
    elif p_adj < alpha and slope < 0:
        return "Cold"
    else:
        return "Stable"


def compute_topic_trends(
    df: pd.DataFrame,
    min_year: int = None,
    max_year: int = None,
) -> pd.DataFrame:
    """Compute linear trend statistics for each topic.

    FIX 1 (data-derived window): ``min_year``/``max_year`` default to the data
    range. The partial current year is dropped from the regression (kept in the
    corpus/model, just not regressed) because it under-counts every topic.

    FIX 2 (true denominator): the x-axis is built from the years that ACTUALLY
    contain documents within [min_year, max_year]; the per-year denominator is
    the real document count for those years (no fill_value=1 imputation), so
    every denominator is >= 1 by construction and empty years are simply absent.

    Returns an empty DataFrame when fewer than 5 populated years are available
    (too few points for a meaningful slope) — the caller is expected to warn.
    """
    if df.empty:
        return pd.DataFrame()

    # FIX 1: derive window from the data, then drop the incomplete current year.
    if min_year is None:
        min_year = int(df["year"].min())
    if max_year is None:
        max_year = int(df["year"].max())
    if max_year >= CURRENT_YEAR:
        max_year = CURRENT_YEAR - 1

    # FIX 2: build the regression x-axis from years that actually have documents.
    sub = df[(df["year"] >= min_year) & (df["year"] <= max_year)]
    years_present = np.array(sorted(sub["year"].unique()), dtype=int)
    total_per_year = sub.groupby("year").size().reindex(years_present)  # all >= 1 by construction

    # GUARD: too few populated years for a meaningful slope.
    if len(years_present) < 5:
        return pd.DataFrame()

    results = []

    topic_ids = sorted(sub["topic_id"].unique())
    topic_ids = [t for t in topic_ids if t != -1]

    for topic_id in topic_ids:
        topic_docs = sub[sub["topic_id"] == topic_id]

        counts = (
            topic_docs.groupby("year").size()
            .reindex(years_present, fill_value=0)
            .values.astype(float)
        )

        # Normalize to proportion of total publications per (populated) year.
        proportions = counts / total_per_year.values * 100

        slope, intercept, r_value, p_value, std_err = stats.linregress(years_present, proportions)

        # Robustness checks (no new dependency — scipy.stats already imported).
        theil_slope = stats.theilslopes(proportions, years_present)[0]
        tau, mk_p = stats.kendalltau(years_present, proportions)
        robust_concordant = bool(
            (np.sign(theil_slope) == np.sign(slope))
            and (np.sign(tau) == np.sign(slope))
        )

        results.append({
            "topic_id": topic_id,
            "n_documents": len(topic_docs),
            "slope": round(slope, 6),
            # Effect size: percentage-points per decade. Report next to p_adj,
            # since statistical significance tracks topic size, not effect size.
            "slope_pp_per_decade": round(slope * 10, 4),
            "intercept": round(intercept, 4),
            "r_squared": round(r_value**2, 4),
            "p_value": round(p_value, 6),
            # Robustness: OLS / Theil–Sen / Mann–Kendall direction agreement.
            "theil_slope": round(theil_slope, 6),
            "kendall_tau": round(tau, 4),
            "mk_p": round(mk_p, 6),
            "robust_concordant": robust_concordant,
            "mean_pct": round(proportions.mean(), 4),
            "peak_year": int(years_present[np.argmax(counts)]),
            "peak_count": int(counts.max()),
            "recent_5yr_pct": round(proportions[-5:].mean(), 4),
            "early_5yr_pct": round(proportions[:5].mean(), 4),
            # stash arrays for classify_trend after FDR correction
            "_years_present": years_present,
            "_counts": counts,
        })

    if not results:
        return pd.DataFrame()

    df_trends = pd.DataFrame(results)

    # Apply Benjamini-Hochberg FDR correction across all topics in this family.
    reject, p_adj, _, _ = multipletests(df_trends["p_value"], method="fdr_bh")
    df_trends["p_adj"] = p_adj.round(6)

    # Classify using adjusted p-values
    df_trends["trend_class"] = df_trends.apply(
        lambda row: classify_trend(
            row["slope"], row["p_adj"],
            row["_years_present"], row["_counts"]
        ),
        axis=1,
    )
    df_trends = df_trends.drop(columns=["_years_present", "_counts"])

    return df_trends


def _merge_labels(df_trends: pd.DataFrame, topic_info: pd.DataFrame, llm_labels: dict | None) -> pd.DataFrame:
    """Merge BERTopic topic labels (and LLM labels if present) onto a trends frame.

    Reuses the original single-journal merge: topic_info[["Topic","Name","Count"]]
    -> topic_id / topic_name / topic_count, plus optional llm_label.
    """
    topic_labels = topic_info[["Topic", "Name", "Count"]].rename(
        columns={"Topic": "topic_id", "Name": "topic_name", "Count": "topic_count"}
    )
    df_trends = df_trends.merge(topic_labels, on="topic_id", how="left")

    if llm_labels:
        df_trends["llm_label"] = df_trends["topic_id"].map(
            {int(k): v for k, v in llm_labels.items()}
        )
    return df_trends


def _sort_by_trend(df_trends: pd.DataFrame) -> pd.DataFrame:
    """Sort by trend class then descending slope (reuses the original trend_order)."""
    df = df_trends.copy()
    df["trend_order"] = df["trend_class"].map(TREND_ORDER)
    df = df.sort_values(["trend_order", "slope"], ascending=[True, False])
    return df.drop(columns=["trend_order"])


def _run_layer(
    doc_topics: pd.DataFrame,
    topic_info: pd.DataFrame,
    llm_labels: dict | None,
    *,
    name: str,
    suffix: str,
    df_subset: pd.DataFrame,
    min_year: int = None,
    max_year: int = None,
    also_canonical: bool = False,
) -> pd.DataFrame | None:
    """Compute one trend layer (a single BH-FDR test family) and write its CSV.

    Returns the written DataFrame, or None if the subset/result was empty
    (in which case a warning is logged and the layer is skipped).
    """
    if df_subset is None or df_subset.empty:
        logger.warning(f"[{name}] empty document subset — skipping ({suffix}).")
        return None

    df_trends = compute_topic_trends(df_subset, min_year=min_year, max_year=max_year)
    if df_trends.empty:
        logger.warning(
            f"[{name}] compute_topic_trends returned empty "
            f"(fewer than 5 populated years in window) — skipping ({suffix})."
        )
        return None

    df_trends = _merge_labels(df_trends, topic_info, llm_labels)
    df_trends = _sort_by_trend(df_trends)
    df_trends["analysis"] = name

    out_path = OUTPUT_TABLES / f"temporal_trends_ALL_{suffix}.csv"
    df_trends.to_csv(out_path, index=False)
    logger.success(f"[{name}] temporal trends saved: {out_path} ({len(df_trends)} topics)")

    if also_canonical:
        # Downstream contract: generate_figures.py / generate_tables.py read this
        # canonical filename and expect a `trend_class` column.
        canonical_path = OUTPUT_TABLES / "temporal_trends_ALL.csv"
        df_trends.to_csv(canonical_path, index=False)
        logger.success(f"[{name}] canonical alias saved: {canonical_path}")

    return df_trends


def _run_withinjournal_layer(
    doc_topics: pd.DataFrame,
    topic_info: pd.DataFrame,
    llm_labels: dict | None,
    *,
    name: str,
    suffix: str,
) -> pd.DataFrame | None:
    """WITHIN-JOURNAL layer: each journal over its own span.

    BH-FDR is applied WITHIN each journal's topic set (each journal is its own
    test family), results are stacked into one frame with a ``journal_key``
    column. Journals with <5 populated years are skipped (the compute guard
    returns empty) with a warning. A topic is a real field trend if consistently
    signed across journals; a composition artifact if pooled-significant but flat
    within journals.
    """
    frames = []
    for journal_key, jdf in doc_topics.groupby("journal_key"):
        df_trends = compute_topic_trends(jdf, min_year=None, max_year=None)
        if df_trends.empty:
            logger.warning(
                f"[{name}] journal '{journal_key}': fewer than 5 populated years "
                "or no topics — skipping this journal."
            )
            continue
        df_trends.insert(0, "journal_key", journal_key)
        frames.append(df_trends)

    if not frames:
        logger.warning(f"[{name}] no journal produced trends — skipping ({suffix}).")
        return None

    stacked = pd.concat(frames, ignore_index=True)
    stacked = _merge_labels(stacked, topic_info, llm_labels)
    stacked = _sort_by_trend(stacked)
    stacked["analysis"] = name

    out_path = OUTPUT_TABLES / f"temporal_trends_ALL_{suffix}.csv"
    stacked.to_csv(out_path, index=False)
    logger.success(
        f"[{name}] within-journal trends saved: {out_path} "
        f"({stacked['journal_key'].nunique()} journals, {len(stacked)} rows)"
    )
    return stacked


def run_temporal_analysis(journal: str = "ALL"):
    # Load data
    doc_topics = pd.read_csv(OUTPUT_TABLES / f"doc_topics_{journal}.csv")
    topic_info = pd.read_csv(OUTPUT_TABLES / f"topic_info_{journal}.csv")

    # Merge document text back in only if not already present in doc_topics CSV.
    # If document is already there (saved by run_bertopic.py), a merge would create
    # document_x / document_y columns, breaking the column lookup below.
    corpus_path = Path("data/processed") / f"corpus_clean_{journal}.csv"
    if "document" not in doc_topics.columns and corpus_path.exists():
        corpus = pd.read_csv(corpus_path, usecols=["doc_id", "document"])
        doc_topics = doc_topics.merge(corpus, on="doc_id", how="left")

    model = BERTopic.load(f"outputs/models/bertopic_model_{journal}")

    logger.info(f"Running temporal analysis for {journal}: {len(doc_topics)} documents")

    # Load LLM labels once (if available); passed down to each layer.
    llm_labels = None
    llm_path = OUTPUT_TABLES / f"topic_labels_llm_{journal}.json"
    if llm_path.exists():
        llm_labels = json.loads(llm_path.read_text())

    last_complete = CURRENT_YEAR - 1

    # ── BERTopic topics-over-time (unchanged) ──────────────────────────────────
    if "document" in doc_topics.columns:
        text_col = doc_topics["document"].tolist()
    else:
        text_col = doc_topics["title"].tolist()

    timestamps = doc_topics["year"].tolist()
    # BERTopic.load() does NOT persist per-document topic assignments (model.topics_).
    # Pass them explicitly from the saved doc_topics CSV so the call succeeds.
    saved_topics = doc_topics["topic_id"].tolist()

    try:
        topics_over_time = model.topics_over_time(
            text_col,
            timestamps,
            topics=saved_topics,
            nr_bins=10,
            evolution_tuning=True,
            global_tuning=True,
        )
        tot_path = OUTPUT_TABLES / f"topics_over_time_{journal}.csv"
        topics_over_time.to_csv(tot_path, index=False)
        logger.success(f"Topics over time saved: {tot_path}")
    except Exception as e:
        logger.warning(f"topics_over_time failed (non-fatal): {e}")
        topics_over_time = None

    # ── Layered trend runs ─────────────────────────────────────────────────────
    # Each layer is a SEPARATE BH-FDR test family. The two journal-stratified
    # layers (cohort, within-journal) require the journal_key column.
    has_journal_key = "journal_key" in doc_topics.columns
    if not has_journal_key:
        logger.error(
            "Column 'journal_key' is missing from doc_topics — cannot run the "
            "fixed-cohort (cohortSpineESJ), within-journal or four-journal layers. Re-run "
            "src/01_data_collection/fetch_pubmed.py, which tags each record with "
            "journal_key, then rebuild doc_topics. Producing layers 1, 2 and 5 only."
        )

    # 1. PRIMARY — ALL journals, 2013 -> last-complete. Formal classification.
    #    This is the canonical source for generate_figures / generate_tables.
    primary = _run_layer(
        doc_topics, topic_info, llm_labels,
        name="primary_2013_lastcomplete",
        suffix="primary2013",
        df_subset=doc_topics,
        min_year=2013,
        max_year=None,
        also_canonical=True,
    )

    # 2. SENSITIVITY (entry) — ALL journals, 2011 -> last-complete.
    _run_layer(
        doc_topics, topic_info, llm_labels,
        name="sens_2011",
        suffix="sens2011",
        df_subset=doc_topics,
        min_year=2011,
        max_year=None,
    )

    # 3. SENSITIVITY (fixed cohort) — {SPINE, EUR_SPINE} over the FULL window.
    #    Composition cannot shift from journal entry in a fixed cohort, so
    #    surviving trends are real.
    if has_journal_key:
        cohort_subset = doc_topics[doc_topics["journal_key"].isin(COHORT_SPINE_ESJ)]
        _run_layer(
            doc_topics, topic_info, llm_labels,
            name="cohort_SpineESJ",
            suffix="cohortSpineESJ",
            df_subset=cohort_subset,
            min_year=None,
            max_year=None,
        )
    else:
        logger.warning("Skipping cohort_SpineESJ layer (no journal_key column).")

    # 4. WITHIN-JOURNAL — each journal over its own span; BH-FDR within journal.
    if has_journal_key:
        _run_withinjournal_layer(
            doc_topics, topic_info, llm_labels,
            name="withinjournal",
            suffix="withinjournal",
        )
    else:
        logger.warning("Skipping withinjournal layer (no journal_key column).")

    # 5. FULL-RANGE DESCRIPTIVE — ALL journals, min-year -> last-complete.
    #    Descriptive only; NOT a classification source.
    fullrange = _run_layer(
        doc_topics, topic_info, llm_labels,
        name="fullrange_descriptive",
        suffix="fullrange",
        df_subset=doc_topics,
        min_year=None,
        max_year=None,
    )
    if fullrange is not None:
        fullrange["descriptive_only"] = True
        fullrange.to_csv(OUTPUT_TABLES / "temporal_trends_ALL_fullrange.csv", index=False)

    # 6. SENSITIVITY (four journals) — the shared window that opens in 2004 once
    #    GLOBAL_SPINE and SPINE_DEF are excluded, 2004 -> last-complete.
    if has_journal_key:
        _run_layer(
            doc_topics, topic_info, llm_labels,
            name="four_journal_2004",
            suffix="fourjournal2004",
            df_subset=doc_topics[doc_topics["journal_key"].isin(COHORT_FOUR_JOURNAL)],
            min_year=2004,
            max_year=None,
        )
    else:
        logger.warning("Skipping four_journal_2004 layer (no journal_key column).")

    # ── Summary log (PRIMARY spec) ─────────────────────────────────────────────
    if primary is not None:
        logger.info("\n" + "="*60)
        logger.info(f"TEMPORAL TREND SUMMARY — PRIMARY (2013–{last_complete})")
        logger.info("="*60)
        for trend_class in ["Emerging", "Hot", "Stable", "Cold"]:
            subset = primary[primary["trend_class"] == trend_class]
            logger.info(f"\n{trend_class} Topics ({len(subset)}):")
            for _, row in subset.iterrows():
                label = row.get("llm_label") or row.get("topic_name", f"Topic {row['topic_id']}")
                logger.info(
                    f"  [{row['topic_id']}] {label} | n={row['n_documents']} | "
                    f"slope={row['slope']:.4f} | p={row['p_value']:.4f}"
                )
    else:
        logger.warning("PRIMARY layer produced no results; no summary to report.")

    return primary, topics_over_time


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", default="ALL")
    args = parser.parse_args()
    run_temporal_analysis(args.journal)
