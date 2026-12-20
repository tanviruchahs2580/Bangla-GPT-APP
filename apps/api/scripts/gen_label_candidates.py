#!/usr/bin/env python
"""Generate UNLABELED golden-v4 labelling candidates from Class 6 chunks.

Construct rule (mirrors golden-v3 honesty): questions are templated over
chapter/section metadata only — no chunk body text is lifted into a question,
and no item is filtered on system behaviour. Every item ships
``label_status="unlabeled"`` with null verdict fields: verdicts are a
Bangla-educator act (see docs/engineering/rag-v5/educator-labeling-protocol.md),
never synthesized here. ``scripts/check_golden_labels.py`` refuses partial
or reviewer-less verdicts.

Usage:
    python scripts/gen_label_candidates.py [--data-dir ../../data/nctb]
Exit codes: 0 = written, 2 = usage/input error.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT = REPO_ROOT / "apps" / "api" / "eval" / "golden_v4_candidates.json"

_SUBJECT_SLUGS = {
    "গণিত": "mathematics",
    "বিজ্ঞান": "science",
    "চারুপাঠ": "bangla",
    "বাংলা ব্যাকরণ ও নির্মিতি": "bangla",
    "বাংলাদেশ ও বিশ্বপরিচয়": "bangladesh-global-studies",
    "তথ্য ও যোগাযোগ প্রযুক্তি": "ict",
}

_TEMPLATES = (
    ("definition", "'{c}' বিষয়টি বুঝিয়ে দাও।"),
    ("explanation", "'{c}' বিষয়টি সহজ করে বুঝিয়ে দাও।"),
    ("example", "'{c}' থেকে একটি উদাহরণ দাও।"),
)

# Out-of-corpus negatives (expect=refuse), in the golden-v3 negative style.
_NEGATIVES = (
    "আজ টোকিওর তাপমাত্রা কত?",
    "ক্রিকেটে একটি ওভারে কত বল হয়?",
    "গত বিশ্বকাপ ফুটবলে কে চ্যাম্পিয়ন হয়েছে?",
    "আগামীকাল ঢাকায় বৃষ্টি হবে কি?",
    "একটি অজানা গ্রহের নাম বলো।",
    "২০৩০ সালের অলিম্পিকে কে জিতবে?",
    "সমুদ্রের গভীরতম জায়গায় মানুষ বাস করে কি?",
    "আজকের শেয়ার বাজারের দাম কত?",
    "একটি কাল্পনিক প্রাণীর বৈজ্ঞানিক নাম দাও।",
    "মঙ্গল গ্রহে মানুষের প্রথম বসতি কবে হবে?",
    "গতকালের লটারির নম্বর কত?",
    "একটি অপরিচিত ভাষায় ‘ধন্যবাদ’ কীভাবে বলতে হয়?",
)

_MAX_CONSTRUCTS_PER_SOURCE = 12


def _item_id(question: str, subject: str) -> str:
    return hashlib.sha256(f"{subject}|{question}".encode()).hexdigest()[:12]


def build_candidates(files: dict[Path, str], registry: dict[str, dict]) -> dict:
    """Build the candidates payload from chunk files + the source registry."""
    items: list[dict] = []
    seen: set[tuple[str, str]] = set()
    total_chunks = 0
    digest = hashlib.sha256()
    subjects_seen: list[str] = []
    for path in sorted(files, key=lambda p: str(p)):
        source_id = files[path]
        entry = registry.get(source_id, {})
        subject_bn = entry.get("subject_bn", "")
        slug = _SUBJECT_SLUGS.get(subject_bn, "general")
        if slug not in subjects_seen:
            subjects_seen.append(slug)
        raw = path.read_bytes()
        digest.update(raw)
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        total_chunks += len(rows)
        constructs: Counter[str] = Counter()
        for row in rows:
            construct = (
                str(row.get("section") or "").strip() or str(row.get("chapter") or "").strip()
            )
            construct = construct.rstrip("-_ ").strip()
            if construct:
                constructs[construct] += 1
        # A construct on >50% of a book's chunks is a running footer ("শেষে
        # শিক্ষার্থীরা"), not a topic — templating questions on it wastes
        # reviewer effort. Chapter-fallback constructs merge here too.
        if constructs:
            modal, modal_count = constructs.most_common(1)[0]
            if rows and modal_count >= 20 and modal_count / len(rows) > 0.5:
                del constructs[modal]
        for construct, _count in sorted(constructs.items(), key=lambda kv: (-kv[1], kv[0]))[
            :_MAX_CONSTRUCTS_PER_SOURCE
        ]:
            for template_id, template in _TEMPLATES:
                question = template.format(c=construct)
                if (question, slug) in seen:
                    continue
                seen.add((question, slug))
                items.append(
                    {
                        "id": _item_id(question, slug),
                        "question": question,
                        "class_level": 6,
                        "subject": slug,
                        "expect": "answer",
                        "chapter": row_chapter(rows, construct),
                        "section": construct,
                        "question_type": template_id,
                        "query_form": "bn",
                        "label_status": "unlabeled",
                        "expected_grounded": None,
                        "reviewer": None,
                        "reviewed_at": None,
                        "ocr_source": entry.get("extraction") == "ocr-tesseract-ben",
                        "source_id": source_id,
                    }
                )
    for i, question in enumerate(_NEGATIVES):
        subject = subjects_seen[i % len(subjects_seen)] if subjects_seen else "general"
        items.append(
            {
                "id": _item_id(question, subject),
                "question": question,
                "class_level": 6,
                "subject": subject,
                "expect": "refuse",
                "chapter": None,
                "section": None,
                "question_type": "negative",
                "query_form": "bn",
                "label_status": "unlabeled",
                "expected_grounded": None,
                "reviewer": None,
                "reviewed_at": None,
                "ocr_source": False,
                "source_id": None,
            }
        )
    return {
        "version": "golden-v4-candidates.1",
        "generated_from": {
            "chunk_files": sorted(p.name for p in files),
            "chunk_count": total_chunks,
            "corpus_digest": digest.hexdigest(),
        },
        "construct_rule": (
            "questions are templated over chapter/section metadata; no text is "
            "lifted from chunk bodies and no item is filtered on system behaviour. "
            "ALL items are UNLABELED candidates awaiting Bangla-educator verdicts."
        ),
        "items": items,
    }


def _norm(value: object) -> str:
    return str(value or "").strip().rstrip("-_ ").strip()


def row_chapter(rows: list[dict], construct: str) -> str | None:
    for row in rows:
        section = _norm(row.get("section"))
        chapter = _norm(row.get("chapter"))
        if section == construct:
            return chapter or None
        if chapter == construct:  # chapter-fallback construct
            return chapter or None
    return None


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    data_dir = REPO_ROOT / "data" / "nctb"
    output = DEFAULT_OUTPUT
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--data-dir" and i + 1 < len(args):
            i += 1
            data_dir = Path(args[i])
        elif arg == "--output" and i + 1 < len(args):
            i += 1
            output = Path(args[i])
        elif not arg.startswith("-"):
            output = Path(arg)
        else:
            print(f"usage error: unexpected argument {arg!r}", file=sys.stderr)
            return 2
        i += 1

    registry_path = data_dir / "manifests" / "source_registry.json"
    try:
        registry_payload = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"::error::cannot read {registry_path}: {exc}")
        return 2
    registry = {e["source_id"]: e for e in registry_payload.get("sources", [])}
    files = {
        data_dir / "normalized" / f"{sid}.chunks.jsonl": sid
        for sid, entry in registry.items()
        if entry.get("class_attribution") == "explicit-textbook"
        and (data_dir / "normalized" / f"{sid}.chunks.jsonl").exists()
    }
    if not files:
        print("::error::no explicit-textbook chunk files found under", data_dir / "normalized")
        return 2
    payload = build_candidates(files, registry)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"label candidates written: {output} "
        f"({len(payload['items'])} items, {payload['generated_from']['chunk_count']} chunks)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
