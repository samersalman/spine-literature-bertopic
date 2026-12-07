"""
Canonical human-readable topic names (topic_id 0-36).

Single source of truth for every topic label used in tables and figures.
"""

from __future__ import annotations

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
