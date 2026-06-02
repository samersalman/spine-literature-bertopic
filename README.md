# Pooled BERTopic Topic Modeling of the Spine Literature

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.20505178.svg)](https://doi.org/10.5281/zenodo.20505178)

Transformer-based topic modeling (BERTopic) of nearly five decades of the spine
surgery literature, pooled across **six spine journals**, with temporal trend
analysis and a traditional bibliometric comparison (VOSviewer).

> **Corpus:** 40,401 English abstracts, **1978–2026**, retrieved from PubMed by ISSN across
> *Spine (Phila Pa 1976)*, *European Spine Journal*, *The Spine Journal*,
> *Journal of Neurosurgery: Spine*, *Global Spine Journal*, and *Spine Deformity*.
> **Model:** PubMedBERT → UMAP → HDBSCAN → BERTopic → **37 topics, 0.0% noise**
> (c-NPMI 0.1204, topic diversity 0.7919).

---

## What this study does

1. Retrieves all qualifying English abstracts from six spine journals via PubMed/Entrez (by ISSN)
2. Embeds them with **PubMedBERT** (768-d, mean-pooled, L2-normalized)
3. Discovers latent research topics with **BERTopic** (UMAP + HDBSCAN + c-TF-IDF, KeyBERT/MMR representations)
4. Classifies each topic's trajectory — **Emerging / Stable / Cold** — by OLS slope on annual share with Benjamini–Hochberg FDR correction (primary window 2013–2025, when all six journals coexist)
5. Stratifies the pooled model **by journal** to expose editorial specialization
6. Compares BERTopic topics against **VOSviewer** keyword co-occurrence clusters
7. Renders publication figures (HTML + static PNG) and assembles a **Methods + Results manuscript** (`.docx`)

---

## Prerequisites

| Requirement | Notes |
|-------------|-------|
| Python 3.12 (venv) | Pinned deps need 3.12; on 3.9 use `files/requirements_py39.txt` |
| PubMed email | Register free at https://www.ncbi.nlm.nih.gov/account/ — set `PUBMED_EMAIL` in `.env` |
| ~20 GB disk | Model weights, embeddings, and all outputs |
| 16 GB RAM recommended | UMAP + HDBSCAN over ~40k documents |
| GPU optional | CPU works; embedding is the bottleneck (full pipeline ≈ 3–5 h on CPU) |

---

## Quick start

```bash
# 1. Create and activate the virtual environment
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install --upgrade pip
pip install -r files/requirements.txt

# 3. Add your PubMed email
cp files/.env.template .env       # then edit .env: PUBMED_EMAIL=your_email@institution.edu

# 4. Verify setup, then run the full pipeline
python src/00_verify_setup.py
bash run_pipeline.sh
```

Phase-by-phase commands and the exact PubMed queries live in `run_pipeline.sh` and
`files/study_config.yaml`. The pooled model uses the journal key **`ALL`**; the six
source journals carry the keys `SPINE`, `EUR_SPINE`, `SPINE_J`, `JNS_SPINE`,
`GLOBAL_SPINE`, and `SPINE_DEF`.

### Journal breakdown, figures, and manuscript

```bash
# Stratify the pooled model by journal (tables + fig8–fig10)
python src/04_analysis/journal_breakdown.py --journal ALL

# Interactive HTML figures (fig1–fig7)
python src/05_visualization/generate_figures.py --journal ALL

# Static PNG figures for Word (kaleido)
python src/05_visualization/render_figures_png_ALL.py

# Assemble the Methods + Results manuscript (.docx)
python src/07_manuscript/build_allspine_manuscript.py
```

---

## Project structure

```
.
├── README.md
├── run_pipeline.sh               One-command full execution
├── CITATION.cff                  "Cite this repository" metadata
├── files/
│   ├── PROTOCOL.md               Full study protocol (read first)
│   ├── study_config.yaml         All hyperparameters + PubMed queries
│   ├── .env.template             Copy to .env and add PUBMED_EMAIL
│   └── requirements*.txt         Pinned dependencies (3.12 / 3.9)
├── src/
│   ├── 00_verify_setup.py        Dependency + .env check
│   ├── 01_data_collection/       PubMed fetch + quality check
│   ├── 02_preprocessing/         Text cleaning
│   ├── 03_modeling/              Embed → BERTopic → (optional LLM labels)
│   ├── 04_analysis/              Temporal trends, validation, journal breakdown
│   ├── 05_visualization/         Figures (HTML + PNG) + tables
│   ├── 06_vosviewer/             VOSviewer comparison export
│   ├── 07_manuscript/            Manuscript build (prose, table/figure embed, styling)
│   └── utils/                    Shared coherence/evaluation helpers
├── data/        (git-ignored)    raw / processed / embeddings — regenerable
└── outputs/     (git-ignored)    models, figures, tables, reports, manuscript
```

---

## Reproducibility

- All scripts use `random_state=42`.
- Dependencies are pinned in `files/requirements.txt` (Python 3.12) / `files/requirements_py39.txt`.
- PubMed query strings and retrieval dates are logged to `data/raw/fetch_log_*.txt`.
- Grid-search results are saved before the final model fit.
- The model is saved with `serialization="safetensors"` for long-term compatibility.
- The coherence tokenizer matches the `CountVectorizer` pattern exactly (see `CLAUDE.md` / `PROTOCOL.md`).

---

## Data & code availability

All analysis code in this repository is released under the **MIT License**.

**No study data are distributed here.** The corpus consists of publicly available
PubMed bibliographic metadata (abstracts and bibliographic fields), which is **not**
redistributed in this repository. Every table and figure can be regenerated by running
`run_pipeline.sh` against PubMed using the queries and parameters in
`files/study_config.yaml`.

The code is permanently archived on **Zenodo**. Please cite the concept DOI
[`10.5281/zenodo.20505178`](https://doi.org/10.5281/zenodo.20505178), which always
resolves to the latest release (the v1.0.0 version DOI is
[`10.5281/zenodo.20505179`](https://doi.org/10.5281/zenodo.20505179)).

Repository: https://github.com/samersalman/spine-literature-bertopic

---

## Citation / contact

See `CITATION.cff` for citation metadata and `files/PROTOCOL.md` for the full study
protocol and design rationale.
