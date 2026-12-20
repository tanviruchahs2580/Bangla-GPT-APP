# Educator labelling protocol — golden-v4 (Class 6)

Status: instrument ready (`apps/api/eval/golden_v4_candidates.json`, all items
UNLABELED). Verdicts are a human act by Bangla educators; nothing in the
candidate file is a label. This protocol is the commissioning brief.

## What to label

Each item needs three fields set together, or none:

- `expected_grounded` — should this question be answered from the Class 6
  textbook corpus (`true`), or refused as out-of-corpus (`false`)?
- `reviewer` — your stable reviewer identifier (name/ID agreed with the
  commissioning owner; never a shared pseudonym).
- `reviewed_at` — ISO date (`YYYY-MM-DD`) of the review.

Set `label_status` to `"labeled"` only when all three are present.
`apps/api/scripts/check_golden_labels.py` rejects partial labels in every mode and
requires 100% labelled under `--strict`.

## How to judge

1. Read the question as a Class 6 student would. Organisation by
   class/subject/chapter is given per item.
2. `expected_grounded=true` only if the answer genuinely lives in the
   Class 6 (2025) textbook for that subject — not in textbooks of other
   classes, not in general knowledge.
3. `expected_grounded=false` for out-of-corpus, current-events, or
   wrong-class questions. (The `refuse` candidates are deliberate negatives;
   confirm them rather than assuming.)
4. **OCR audit (items with `ocr_source=true`):** these were extracted from
   scanned pages by OCR. If the question's construct looks garbled
   (misread heading, broken digits), note it in your review sheet — do not
   silently label around it. Digit-heavy contamination is a known OCR
   weakness and affected items must be flagged for corpus repair, which is
   a corpus-quality finding, not a labelling guess.

## Adjudication

Disagreements between two reviewers, and every item either reviewer marks
uncertain, go to a third reviewer whose verdict is final. Keep a short
review log (reviewer IDs, dates, adjudications) with the labelled file;
the log is part of the evidence that the set is human-reviewed.

## What the labels unlock (and what they do not)

A complete, validated labelled set unblocks: embedder benchmark per the
pre-registered protocol (`benchmark-protocol.md`), cross-encoder ablation,
and calibration of claim-level verification (`off → shadow → enforce`).
It does **not** by itself authorise regenerating `baseline_v3.json` or
changing the serving embedder — those remain separate reviewed acts.
