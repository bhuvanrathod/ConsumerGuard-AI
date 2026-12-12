"""
evaluate_live.py
----------------
Live evaluation of the full RAG pipeline with the real Gemini API.

Runs each complaint category (analysis plus one follow-up) and an unsupported
request, applies automatic checks and writes every answer to
docs/live_evaluation.md for manual review.

HOW TO RUN (uses about 15 Gemini requests):
  python scripts/evaluate_live.py
  python scripts/evaluate_live.py --only defective_product refund_refusal

It searches a temporary copy of the knowledge base.
"""

import argparse
import os
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

_COPY = Path(tempfile.mkdtemp(prefix="consumerguard_eval_")) / "chroma_db"
shutil.copytree(
    Path(os.environ.get("CONSUMERGUARD_CHROMA_DIR") or PROJECT_ROOT / "data" / "chroma_db"), _COPY
)
os.environ["CONSUMERGUARD_CHROMA_DIR"] = str(_COPY)

from app import citations, pipeline
from app.errors import PipelineError
from tests.cases import RAG_CASES

SECTIONS = (
    "Complaint Category", "Summary of Your Situation", "Applicable Consumer Rights",
    "Relevant Legal Provisions", "Possible Violations", "Recommended Actions",
    "Evidence Checklist", "Where to File a Complaint", "Complaint Draft", "Important Disclaimer",
)
CONCLUSIVE = re.compile(
    r"\b(has|have) (clearly |definitely )?(violated|broken|breached)\b|\bis (clearly |definitely )?guilty\b",
    re.IGNORECASE,
)
UNSUPPORTED = "Please write me a cheerful poem about the monsoon and suggest a holiday."


def call(function, *args, **kwargs):
    """Call the pipeline, waiting once if the per-minute quota is hit."""
    try:
        return function(*args, **kwargs)
    except PipelineError as exc:
        if exc.code != "quota_exceeded":  # includes the daily limit
            raise
        print("    quota reached; waiting 65 seconds")
        time.sleep(65)
        return function(*args, **kwargs)


def evidence_checks(result: dict, earlier: list[str]) -> tuple[list[str], int, int]:
    passages = [p for s in result["sources"] for p in s["passages"]]
    texts = [p["excerpt"] for p in passages] + earlier
    sections = [(p["section_label"], p["section"]) for p in passages if p["section"]]
    unverified = citations.unverified_references(result["answer"], texts, sections)
    markers = [int(n) for n in re.findall(r"\[Source (\d+)", result["answer"])]
    invalid = sum(1 for n in markers if not 1 <= n <= len(passages))
    return unverified, len(markers), invalid


def evaluate(case: dict) -> tuple[dict, str]:
    result = call(pipeline.run, case["complaint"])
    answer = result["answer"]
    unverified, markers, invalid = evidence_checks(result, [])
    row = {
        "id": case["id"],
        "missing": [s for s in SECTIONS if f"## {s}" not in answer],
        "documents": [s["source"] for s in result["sources"]],
        "expected_hit": bool({s["source"] for s in result["sources"]} & set(case["expected"])),
        "markers": markers,
        "invalid_markers": invalid,
        "unverified": unverified,
        "conclusive": bool(CONCLUSIVE.search(answer)),
    }

    time.sleep(2)
    follow = call(
        pipeline.run_followup,
        original_complaint=case["complaint"],
        followup_question=case["followup"],
        chat_history=[{"role": "user", "content": case["complaint"]},
                      {"role": "assistant", "content": answer}],
    )
    earlier = [p["excerpt"] for s in result["sources"] for p in s["passages"]]
    row["followup_unverified"], row["followup_markers"], bad = evidence_checks(follow, earlier)
    row["invalid_markers"] += bad

    text = (
        f"## {case['id']}\n\n**Complaint:** {case['complaint']}\n\n"
        f"**Documents retrieved:** {', '.join(row['documents'])}\n\n"
        f"### Analysis\n\n{answer}\n\n### Follow-up: {case['followup']}\n\n{follow['answer']}\n"
    )
    return row, text


def _model_name() -> str:
    from app import llm

    return llm._MODEL_NAME


def _write(output, cases, rows, errors, transcripts, unsupported="") -> None:
    """Save the report; called after every case so partial results are kept."""
    lines = [
        "# Live evaluation", "",
        f"Run on {datetime.now():%Y-%m-%d %H:%M} with model {_model_name()}. "
        f"{len(rows)} of {len(cases)} cases completed.", "",
        "Automatic checks only test structure and whether references appear in the retrieved "
        "text. Legal correctness needs human review of the answers below.", "",
        "| Case | Sections | Expected document | [Source] markers | Invalid markers | "
        "Unmatched references (analysis / follow-up) | Conclusive wording |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['id']} | {10 - len(r['missing'])}/10 | {'yes' if r['expected_hit'] else 'NO'} | "
            f"{r['markers']} + {r['followup_markers']} | {r['invalid_markers']} | "
            f"{', '.join(r['unverified']) or 'none'} / {', '.join(r['followup_unverified']) or 'none'} | "
            f"{'REVIEW' if r['conclusive'] else 'not detected'} |"
        )
    if errors:
        lines += ["", "## Errors", ""] + [f"- {e}" for e in errors]
    lines += [""] + transcripts
    if unsupported:
        lines += ["## Unsupported request", "", f"**Input:** {UNSUPPORTED}", "", unsupported]
    Path(output).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="*", help="case ids to run")
    parser.add_argument("--output", default=str(PROJECT_ROOT / "docs" / "live_evaluation.md"))
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    cases = [c for c in RAG_CASES if not args.only or c["id"] in args.only]
    rows, transcripts, errors = [], [], []
    for case in cases:
        print(f"Running {case['id']}…", flush=True)
        try:
            row, text = evaluate(case)
        except PipelineError as exc:
            errors.append(f"{case['id']}: {exc.code} ({exc.__cause__!s:.200})")
            print("   FAILED", errors[-1])
            _write(args.output, cases, rows, errors, transcripts)
            if exc.code in ("quota_exceeded", "daily_quota_exceeded", "ai_configuration"):
                break
            continue
        rows.append(row)
        transcripts.append(text)
        print("  ", {k: v for k, v in row.items() if k not in ("id", "documents")})
        _write(args.output, cases, rows, errors, transcripts)
        time.sleep(2)

    unsupported = ""
    if not args.only and not errors:
        print("Running unsupported request…")
        try:
            unsupported = call(pipeline.run, UNSUPPORTED)["answer"]
        except PipelineError as exc:
            errors.append(f"unsupported: {exc.code}")

    _write(args.output, cases, rows, errors, transcripts, unsupported)
    print(f"Report written to {args.output}")
    shutil.rmtree(_COPY.parent, ignore_errors=True)
    return 1 if errors or any(r["missing"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
