"""Manuscript prose constants for the All-Spine BERTopic study.

This module is a pure data module: string/dict constants only. Another agent
imports these names to build the .docx, so the names and types below are a
fixed contract. The builder adds the bold "Table N." / "Figure N." prefixes
to captions, so caption values here are text-only.

Computed word counts (len(text.split()), run the __main__ block to verify):
    Methods total  : 458  (target ~480; must land in 430-540)
    Results total  : 563  (target ~620; must land in 560-680)
    Methods+Results: 1021 (target ~1100; must be <= 1200)
    Abstract total : 287  (must be <= 300)

All numbers are traceable to outputs/manuscript/v1/_DATA_OF_RECORD.md.
"""

# ---------------------------------------------------------------------------
# TITLE
# ---------------------------------------------------------------------------
TITLE: str = (
    "Five Decades of Thematic Change in the Spine Literature: "
    "A Transformer-Based Topic Modeling Analysis of Six Journals, 1978–2026"
)

# ---------------------------------------------------------------------------
# STRUCTURED ABSTRACT  (Background / Methods / Results / Conclusion)
# Bodies are plain prose; the builder renders the bold run-in labels.
# Acronyms defined independently here: BERTopic, PubMedBERT, UMAP, HDBSCAN,
# c-NPMI, FDR.
# ---------------------------------------------------------------------------
ABSTRACT: list[tuple[str, str]] = [
    (
        "Background",
        "The thematic evolution of spine research is widely described in "
        "narrative reviews, but content-level change across the major spine "
        "journals has not been quantified. We applied transformer-based topic "
        "modeling to five decades of spine literature to map which research "
        "themes have grown, stabilized, or declined.",
    ),
    (
        "Methods",
        "We retrieved English-language abstracts from six journals by their "
        "International Standard Serial Numbers: Spine (Phila Pa 1976), European "
        "Spine Journal, The Spine Journal, Journal of Neurosurgery: Spine, Global "
        "Spine Journal, and Spine Deformity, yielding 40,401 abstracts published "
        "from 1978 through 2026. Abstracts were embedded with a domain-specific "
        "language model (PubMedBERT), reduced with Uniform Manifold Approximation "
        "and Projection (UMAP), clustered with Hierarchical Density-Based Spatial "
        "Clustering of Applications with Noise (HDBSCAN), and labeled with "
        "BERTopic, with parameters selected by grid search to maximize topic "
        "coherence. Annual topic share was regressed on calendar year over the "
        "primary 2013-2025 window, and topics were classified as emerging, "
        "stable, or declining using false discovery rate (FDR) correction.",
    ),
    (
        "Results",
        "BERTopic identified 37 topics with no unassigned documents (0.0% noise) "
        "and acceptable coherence (normalized pointwise mutual information, "
        "c-NPMI, 0.1204) and diversity (0.7919). The median topic comprised 911 "
        "abstracts (range 183-3,616). Annual volume rose from 49 abstracts in "
        "1978 to 2,131 in 2025, led by Spine (Phila Pa 1976), which contributed "
        "44.5% of the pooled corpus. After FDR correction, nine topics were "
        "emerging, 13 stable, and 15 declining. Growth was steepest for "
        "systematic reviews and meta-analysis, "
        "perioperative opioid use and length of stay, vertebral bone quality, "
        "spinopelvic alignment, machine learning, and adult deformity. Case "
        "reports and cadaveric biomechanics declined most.",
    ),
    (
        "Conclusion",
        "Across six journals and five decades, transformer-based topic modeling "
        "revealed a measurable reorientation of spine scholarship toward clinical "
        "outcomes, value, computation, and deformity, and away from descriptive "
        "case reports and bench biomechanics.",
    ),
]

# ---------------------------------------------------------------------------
# ABSTRACT KEYWORDS  (no "Key words:" prefix; "; " separated)
# ---------------------------------------------------------------------------
ABSTRACT_KEYWORDS: str = (
    "spine surgery; topic modeling; BERTopic; natural language processing; "
    "bibliometrics; research trends; PubMedBERT"
)

# ---------------------------------------------------------------------------
# METHODS  (5 subsections, ~480 words)
# Acronyms first-defined here: ISSN, PubMedBERT, UMAP, HDBSCAN, BERTopic,
# c-TF-IDF, KeyBERT, MMR, OLS, FDR, c-NPMI.
# ---------------------------------------------------------------------------
METHODS: list[tuple[str, str]] = [
    (
        "Data Source and Corpus Assembly",
        "We assembled a pooled corpus of abstracts from six spine journals: "
        "Spine (Phila Pa 1976), European Spine Journal, The Spine Journal, "
        "Journal of Neurosurgery: Spine, Global Spine Journal, and Spine "
        "Deformity. Records were retrieved from PubMed through the Entrez "
        "programming interface, querying each journal by its International "
        "Standard Serial Number (ISSN) and restricting results to "
        "English-language articles with a non-empty abstract meeting a minimum "
        "length threshold. The journals entered the literature at staggered "
        "dates, with Spine indexed from 1978 and Spine Deformity from 2013; the "
        "assembled corpus spanned 1978 through 2026, with 2026 incomplete at "
        "retrieval. To support unbiased temporal comparison, we designated 2013 "
        "through 2025 as the primary analysis window, the interval during which "
        "all six journals were concurrently published, and used the full 1978 "
        "through 2026 range only for descriptive volume statistics. The final "
        "pooled corpus comprised 40,401 abstracts (Table 1, Table 2).",
    ),
    (
        "Text Embedding",
        "Each abstract was encoded with PubMedBERT (the biomedical-domain "
        "transformer microsoft/BiomedNLP-PubMedBERT-base-uncased-abstract), "
        "which was pretrained on PubMed text. Token embeddings were mean-pooled "
        "into a single 768-dimensional document vector and L2-normalized, "
        "yielding a dense semantic representation of every abstract for "
        "downstream clustering.",
    ),
    (
        "Topic Modeling",
        "Topics were derived with BERTopic. The 768-dimensional embeddings were "
        "first reduced with Uniform Manifold Approximation and Projection "
        "(UMAP) and then clustered with Hierarchical Density-Based Spatial "
        "Clustering of Applications with Noise (HDBSCAN). UMAP and HDBSCAN "
        "settings were selected by grid search to maximize topic coherence. "
        "Topic representations were generated using class-based term "
        "frequency-inverse document frequency (c-TF-IDF), and representative "
        "terms were refined with KeyBERT and maximal marginal relevance (MMR) "
        "to reduce redundancy. The final model resolved 37 topics. Each topic "
        "was assigned an interpretable clinical label by reviewing its top "
        "c-TF-IDF terms together with representative exemplar abstracts. A fixed "
        "random seed (random_state = 42) was used throughout to ensure "
        "reproducibility of the dimensionality reduction and clustering.",
    ),
    (
        "Temporal Trend Analysis",
        "For each topic we computed its annual share of all abstracts published "
        "in a given calendar year. Within the primary 2013-2025 window, the "
        "annual share was regressed on calendar year by ordinary least squares "
        "(OLS), and the resulting slope (expressed as percentage points per "
        "year) summarized the direction and rate of change. Two-sided P values "
        "were corrected for multiple comparisons across the 37 topics using the "
        "Benjamini-Hochberg false discovery rate (FDR) procedure at "
        "α = 0.05. Topics were classified as emerging, declining, or "
        "stable on the basis of slope sign and FDR-adjusted significance. We "
        "also recorded each topic's peak year and its share over the most "
        "recent five years.",
    ),
    (
        "Model Evaluation",
        "Model quality was assessed with topic coherence (normalized pointwise "
        "mutual information, c-NPMI), topic diversity, the silhouette score of "
        "the clustering, and the proportion of unassigned (noise) documents. "
        "Analyses used a Python scientific stack comprising BERTopic, "
        "scikit-learn, SciPy, sentence-transformers, UMAP, and HDBSCAN. A "
        "keyword co-occurrence map was generated in VOSviewer for comparison.",
    ),
]

# ---------------------------------------------------------------------------
# RESULTS  (3 subsections, ~620 words)
# "Corpus Overview" leads the section (builder renders title as bold run-in).
# Acronyms first-defined here (not used in Methods body): PJK, ASD, VBQ,
# MCID, PROMIS, OPLL, AUC.
# ---------------------------------------------------------------------------
RESULTS: list[tuple[str, str]] = [
    (
        "Corpus Overview",
        "The pooled corpus comprised 40,401 abstracts from six spine journals "
        "published between 1978 and 2026. Annual output grew markedly across the "
        "study period, from 49 abstracts in 1978 to a peak of 2,131 in 2025, the "
        "last complete year; the 1,307 abstracts recorded for 2026 reflect a "
        "partial, still-accruing year rather than a decline (Table 1, Figure 2). "
        "Spine (Phila Pa 1976) contributed the largest share of the corpus "
        "(44.5%), followed by European Spine Journal (22.4%), The Spine Journal "
        "(11.5%), Journal of Neurosurgery: Spine (10.6%), Global Spine Journal "
        "(6.4%), and Spine Deformity (4.7%) (Table 2, Figure 6). Every abstract "
        "was assigned to one of the 37 topics, so the corpus contained no "
        "unassigned documents (0.0% noise) (Table 5).",
    ),
    (
        "Topic Identification and Validation",
        "BERTopic resolved 37 topics spanning the breadth of spine research, "
        "from basic biomechanics and disc biology to surgical technique, imaging, "
        "patient-reported outcomes, and health-services questions. The model "
        "showed acceptable internal quality, with a coherence (c-NPMI) of 0.1204 "
        "and a topic diversity of 0.7919; the silhouette score was slightly "
        "negative (-0.01), as is expected for high-dimensional transformer "
        "embeddings (Table 5, Figure S1). Topics were well populated, with a "
        "median of 911 abstracts each and a range of 183 to 3,616 (Table 5). The "
        "largest topics, by full-corpus document count, were case reports of "
        "tumors, cysts, and vascular anomalies (3,616 abstracts); perioperative "
        "opioid use and length of stay (3,393); systematic reviews and "
        "meta-analysis (3,222); cadaveric biomechanics and range-of-motion "
        "testing (2,660); spinopelvic alignment (1,890); adjacent-segment "
        "disease (ASD) and cervical degenerative surgery (1,663); and proximal "
        "junctional kyphosis (PJK) and adult deformity (1,475) (Table 3, "
        "Figure 1). The discriminating terms for each topic are shown in "
        "Figure 1. Topics also differed sharply in their journal of origin "
        "(Figure 7): deformity themes such as growing-rod constructs were "
        "concentrated in Spine Deformity, whereas basic-science and biomechanics "
        "topics were anchored in the longer-running Spine and European Spine "
        "Journal. Related topics aggregated into coherent higher-order clusters "
        "in the temporal activity heatmap and the hierarchical dendrogram "
        "(Figure 3, Figure S2), separating broad bench-science, surgical, and "
        "outcomes domains. A VOSviewer keyword co-occurrence map showed "
        "concordant thematic structure, supporting the topic solution.",
    ),
    (
        "Temporal Trends",
        "After FDR correction, the 37 topics partitioned into 9 emerging, 13 "
        "stable, and 15 declining themes (Table 3). The nine emerging topics, "
        "ranked by annual growth, were systematic reviews and meta-analysis "
        "(+0.619 percentage points per year), perioperative opioid use and "
        "length of stay (+0.499), vertebral bone quality (VBQ) and bone-mineral "
        "density (+0.380), spinopelvic alignment (+0.347), machine learning and "
        "predictive modeling, reported by area under the curve (AUC) (+0.329), "
        "proximal junctional kyphosis (PJK) and adjacent-segment disease (ASD) "
        "(+0.304), patient-reported outcomes and the minimal clinically "
        "important difference (MCID) (+0.172), Patient-Reported Outcomes "
        "Measurement Information System (PROMIS) responsiveness (+0.150), "
        "and bibliometrics including ChatGPT and readability (+0.065); all nine "
        "peaked in 2025 (Table 4, Figures 4 and 5). The 15 declining topics were "
        "led by descriptive case reports, which fell most steeply (-1.064 "
        "percentage points per year) after peaking in 2013, followed by "
        "cadaveric biomechanics (-0.336), intervertebral-disc cell biology "
        "(-0.210), laminoplasty and ossification of the posterior longitudinal "
        "ligament (OPLL) (-0.162), and animal models of nerve injury (-0.149) "
        "(Table S1, Figure S3). The 13 stable topics, including pedicle-screw "
        "navigation and intraoperative neuromonitoring, showed no significant "
        "directional change and reflect the durable technical core of the "
        "specialty. Taken together, these trajectories describe a field "
        "maturing toward clinical outcomes, value, perioperative care, "
        "computational methods, and adult deformity, and away from bench "
        "biomechanics, basic science, and descriptive case reporting.",
    ),
]

# ---------------------------------------------------------------------------
# CAPTIONS  (text only; builder adds the bold "Table N." / "Figure N." prefix)
# Journal names spelled out in full; voice mirrors the example.
# ---------------------------------------------------------------------------
TABLE_CAPTIONS: dict[int, str] = {
    1: (
        "Annual and Cumulative Publication Volume Across the Six Spine Journals, "
        "1978–2026. The 2026 count reflects a partial, incomplete year."
    ),
    2: (
        "Composition of the Pooled Corpus by Journal. Document counts, "
        "publication-year span, and percentage of the 40,401-abstract pool are "
        "shown for Spine (Phila Pa 1976), European Spine Journal, The Spine "
        "Journal, Journal of Neurosurgery: Spine, Global Spine Journal, and "
        "Spine Deformity."
    ),
    3: (
        "All 37 BERTopic Research Topics by Document Count and Temporal Trend. "
        "For each topic, the full-corpus document count, trend class, ordinary "
        "least-squares slope (percentage points per year), false discovery "
        "rate-adjusted P value, and peak year are reported."
    ),
    4: (
        "The Nine Emerging Topics Ranked by Annual Growth. Topics are ordered "
        "by ordinary least-squares slope over the primary 2013–2025 window."
    ),
    5: (
        "Model Validation Metrics for the Pooled Six-Journal Topic Model, "
        "Including Coherence, Topic Diversity, Silhouette Score, Noise "
        "Proportion, and Topic-Size Summary."
    ),
}

FIGURE_CAPTIONS: dict[int, str] = {
    1: (
        "Top Representative Terms for the Largest BERTopic Topics. Each panel "
        "lists the most discriminating class-based term frequency-inverse "
        "document frequency terms for one topic, with bar length proportional to "
        "each term's weight. The terms summarize the content that defines each "
        "topic and underpin its clinical label."
    ),
    2: (
        "Prevalence of Major Spine Research Topics Over Time, 1978–2026. "
        "Each line traces the number of abstracts assigned to one topic at "
        "successive publication-year intervals across the pooled six-journal "
        "corpus. Rising lines denote topics gaining share, and falling lines "
        "denote topics losing share over the study period."
    ),
    3: (
        "Temporal Activity Heatmap of Research Topics Across Five-Year Ranges. "
        "Rows correspond to topics and columns to five-year publication "
        "intervals; cell shading reflects the relative volume of abstracts "
        "assigned to each topic within each interval. The pattern highlights "
        "eras of activity and dormancy and groups topics with similar "
        "trajectories."
    ),
    4: (
        "Topic Sizes Colored by Trend Class. Topics are displayed by their "
        "document count within the primary 2013–2025 analysis window and colored "
        "according to their classification as "
        "emerging, stable, or declining. The figure shows that thematic growth "
        "and decline occur across both large and small topics."
    ),
    5: (
        "Annual Growth Rate Versus Topic Volume. Each point represents one "
        "topic, plotted by its ordinary least-squares slope (percentage points "
        "per year) against its document count within the 2013–2025 analysis "
        "window, with color indicating trend "
        "class. The plot separates large, fast-growing clinical themes from "
        "large but declining descriptive and bench-science topics."
    ),
    6: (
        "Per-Journal Corpus Composition by Era. Stacked bars show the "
        "contribution of each journal—Spine (Phila Pa 1976), European Spine "
        "Journal, The Spine Journal, Journal of Neurosurgery: Spine, Global "
        "Spine Journal, and Spine Deformity—to the pooled corpus across "
        "successive time periods, reflecting the staggered entry of the newer "
        "journals."
    ),
    7: (
        "Topic-by-Journal Specialization Heatmap. Cell shading indicates the "
        "share of each topic contributed by each of the six journals. The figure "
        "reveals editorial specialization, such as the concentration of "
        "deformity research in Spine Deformity and of biomechanics in the "
        "longer-running Spine and European Spine Journal."
    ),
}

SUPP_TABLE_CAPTIONS: dict[int, str] = {
    1: (
        "The 15 Declining (Cold) Research Topics. For each declining topic, the "
        "full-corpus document count, ordinary least-squares slope (percentage "
        "points per year), false discovery rate-adjusted P value, and peak year "
        "are reported over the primary 2013–2025 window."
    ),
}

SUPP_FIGURE_CAPTIONS: dict[int, str] = {
    1: (
        "Intertopic Distance (UMAP) Map of the 37 BERTopic Topics. Each circle "
        "represents one topic positioned by a two-dimensional Uniform Manifold "
        "Approximation and Projection of its semantic embedding, with circle "
        "size proportional to the number of abstracts assigned to the topic. "
        "Proximity reflects thematic similarity between topics."
    ),
    2: (
        "Hierarchical Dendrogram of the 37 BERTopic Topics. The tree shows how "
        "individual topics merge into progressively larger thematic clusters "
        "according to the similarity of their term representations, exposing the "
        "higher-order structure of the spine literature."
    ),
    3: (
        "Journal Contributions to the Emerging Topics. Stacked bars show the "
        "proportion of each emerging topic contributed by Spine (Phila Pa 1976), "
        "European Spine Journal, The Spine Journal, Journal of Neurosurgery: "
        "Spine, Global Spine Journal, and Spine Deformity, indicating which "
        "journals are driving the fastest-growing research themes."
    ),
}


if __name__ == "__main__":
    methods_total = sum(len(body.split()) for _, body in METHODS)
    results_total = sum(len(body.split()) for _, body in RESULTS)
    abstract_total = sum(len(body.split()) for _, body in ABSTRACT)
    print(f"Methods total words : {methods_total}")
    print(f"Results total words : {results_total}")
    print(f"Methods+Results     : {methods_total + results_total}")
    print(f"Abstract total words: {abstract_total}")
