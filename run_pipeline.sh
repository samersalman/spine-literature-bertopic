#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# BERTopic Pooled Spine Literature — Six Journals — Full Pipeline
# Run from the project root with the venv active:
#   source venv/bin/activate
#   bash run_pipeline.sh [JOURNAL]
#
# Default journal: ALL
# Override:        bash run_pipeline.sh ARTHROSCOPY
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

JOURNAL="${1:-ALL}"
echo "=================================================="
echo " BERTopic Pooled Spine Literature (6 Journals, 1976–2026)"
echo " Journal: $JOURNAL"
echo " Started: $(date)"
echo "=================================================="

# ── Guard: .env file must exist and PUBMED_EMAIL must be filled ───────────────
if [ ! -f .env ]; then
    echo ""
    echo "ERROR: .env file not found."
    echo "  Copy .env.template to .env and fill in your PUBMED_EMAIL:"
    echo "    cp files/.env.template .env"
    echo ""
    exit 1
fi

if grep -q "your_email@institution.edu" .env; then
    echo ""
    echo "ERROR: PUBMED_EMAIL is still set to the placeholder in .env."
    echo "  Open .env and replace 'your_email@institution.edu' with your real address."
    echo ""
    exit 1
fi

if ! grep -q "PUBMED_EMAIL=." .env; then
    echo ""
    echo "ERROR: PUBMED_EMAIL is empty in .env. Add your email before running."
    echo ""
    exit 1
fi

# ── Phase 0: Verify setup ─────────────────────────────────────────────────────
echo ""
echo "── Phase 0: Verifying setup ──────────────────────────────────────────────"
python src/00_verify_setup.py

# ── Phase 1: Data collection ──────────────────────────────────────────────────
echo ""
echo "── Phase 1: Fetching abstracts from PubMed (this takes a while — pooled fetch across six journals, 1976–2026) ───────"
python src/01_data_collection/fetch_pubmed.py --journal "$JOURNAL" --start_year 1976 --end_year 2026
python src/01_data_collection/check_raw_data.py \
    --input "data/raw/pubmed_raw_${JOURNAL}_*.csv"

# ── Phase 2: Preprocessing ────────────────────────────────────────────────────
echo ""
echo "── Phase 2: Preprocessing corpus ────────────────────────────────────────"
python src/02_preprocessing/preprocess.py \
    --input "data/raw/pubmed_raw_${JOURNAL}_*.csv" \
    --journal "$JOURNAL"

# ── Phase 2b: VOSviewer export ────────────────────────────────────────────────
echo ""
echo "── Phase 2b: Exporting for VOSviewer comparison ─────────────────────────"
python src/06_vosviewer/export_for_vosviewer.py --journal "$JOURNAL"

# ── Phase 3: Embedding ────────────────────────────────────────────────────────
echo ""
echo "── Phase 3: Generating PubMedBERT embeddings (PubMedBERT, MPS-accelerated) ─────────────"
python src/03_modeling/embed.py \
    --input "data/processed/corpus_clean_${JOURNAL}.csv" \
    --model pubmedbert \
    --batch_size 64 \
    --journal "$JOURNAL"

# ── Phases 4–6: BERTopic modeling ────────────────────────────────────────────
echo ""
echo "── Phases 4-6: BERTopic modeling with hyperparameter grid search ────────"
python src/03_modeling/run_bertopic.py \
    --corpus "data/processed/corpus_clean_${JOURNAL}.csv" \
    --embeddings "data/embeddings/embeddings_pubmedbert_${JOURNAL}.npy" \
    --journal "$JOURNAL" \
    --grid_search \
    --reduce_outliers

# ── Phase 7: Temporal analysis ────────────────────────────────────────────────
echo ""
echo "── Phase 7: Temporal trend analysis (layered / BH-FDR corrected) ─────────────────"
python src/04_analysis/temporal_analysis.py --journal "$JOURNAL"

# ── Phase 7b: Per-journal breakdown ───────────────────────────────────────────
echo ""
echo "── Phase 7b: Per-journal topic stratification ───────────────────────────"
python src/04_analysis/journal_breakdown.py --journal "$JOURNAL"

# ── Phase 8: Validation ───────────────────────────────────────────────────────
echo ""
echo "── Phase 8: Validation metrics ──────────────────────────────────────────"
python src/04_analysis/validate.py --journal "$JOURNAL"

# ── Phase 9: Figures ──────────────────────────────────────────────────────────
echo ""
echo "── Phase 9: Generating interactive figures (fig8–fig10 are produced in Phase 7b) ──────────────────────────────"
python src/05_visualization/generate_figures.py --journal "$JOURNAL"

# ── Phase 10: Tables ──────────────────────────────────────────────────────────
echo ""
echo "── Phase 10: Generating publication tables ──────────────────────────────"
python src/05_visualization/generate_tables.py --journal "$JOURNAL"

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
echo "=================================================="
echo " Pipeline complete!  $(date)"
echo "=================================================="
echo ""
echo "Outputs:"
echo "  Figures   → outputs/figures/"
echo "  Tables    → outputs/tables/"
echo "  Reports   → outputs/reports/"
echo "  VOSviewer → outputs/vosviewer/"
echo "  Model     → outputs/models/bertopic_model_${JOURNAL}/"
echo ""
echo "Open any .html file in outputs/figures/ for interactive visualization."
