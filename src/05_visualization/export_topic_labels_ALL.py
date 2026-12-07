"""
Export canonical clinical topic labels to JSON for the figure pipeline.
=======================================================================
Single source of truth for the human-readable topic names is the
``CLINICAL_LABELS`` dict (topic_id 0-36) in ``src/utils/clinical_labels.py``.

This script imports that dict and writes it to

    outputs/tables/topic_labels_llm_ALL.json   ({"0": "...", ..., "36": "..."})

so that:
  * src/04_analysis/journal_breakdown.py's ``load_llm_labels()`` →
    ``build_label_resolver()`` resolves clean names for fig8/fig9/fig10
    automatically (it already reads this exact filename), and
  * src/05_visualization/generate_figures.py can attach clean names to the
    built-in viz (set_topic_labels) and the custom px plots.

Writing through this exporter (rather than hand-editing the JSON) keeps the
figure labels byte-for-byte identical to the tables.

Run from the project root with the venv active:
    python src/05_visualization/export_topic_labels_ALL.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # project root (two up from this file)
LABELS_DIR = ROOT / "src" / "utils"
OUTPUT_TABLES = ROOT / "outputs" / "tables"
JOURNAL = "ALL"


def _import_clinical_labels() -> dict[int, str]:
    """Import the canonical CLINICAL_LABELS dict from src/utils."""
    sys.path.insert(0, str(LABELS_DIR))
    from clinical_labels import CLINICAL_LABELS  # type: ignore
    return CLINICAL_LABELS


def export_topic_labels(journal: str = JOURNAL) -> Path:
    clinical = _import_clinical_labels()

    # String keys, all 37 ids, UTF-8, indented (downstream casts keys to int).
    payload = {str(tid): clinical[tid] for tid in sorted(clinical)}

    OUTPUT_TABLES.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_TABLES / f"topic_labels_llm_{journal}.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # --- Round-trip verification: reload and confirm equality with CLINICAL_LABELS.
    reloaded = json.loads(out_path.read_text(encoding="utf-8"))
    reloaded_int = {int(k): v for k, v in reloaded.items()}
    assert len(reloaded_int) == 37, f"expected 37 labels, got {len(reloaded_int)}"
    assert reloaded_int == clinical, "round-tripped JSON does not match CLINICAL_LABELS"

    print(f"Wrote {out_path}")
    print(f"  {len(reloaded_int)} entries; round-trip to CLINICAL_LABELS: OK")
    print(f"  e.g. 0  -> {reloaded_int[0]!r}")
    print(f"       28 -> {reloaded_int[28]!r}")
    return out_path


if __name__ == "__main__":
    export_topic_labels()
