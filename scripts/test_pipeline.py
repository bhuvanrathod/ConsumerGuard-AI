"""
test_pipeline.py
----------------
Lightweight end-to-end pipeline test.

Runs three representative complaints through the full RAG pipeline and prints
the structured responses for manual review. Also asserts basic structural checks
so obvious failures surface immediately.

HOW TO RUN (after ingestion is complete):
    python scripts/test_pipeline.py

The script exits with code 0 on pass, 1 on any structural failure.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app import pipeline

# ---------------------------------------------------------------------------
# Test complaints — one per major category
# ---------------------------------------------------------------------------

TEST_CASES = [
    {
        "id": "defective_product",
        "complaint": (
            "I purchased a Samsung mobile phone from Flipkart for ₹25,000 three weeks ago. "
            "The phone's screen developed dead pixels within the first week of normal use. "
            "Flipkart refused to replace or refund it, saying only the manufacturer handles "
            "hardware defects. Samsung's service centre says this is not covered under warranty. "
            "What are my consumer rights and what steps should I take?"
        ),
        "expected_sections": [
            "## Complaint Category",
            "## Summary of Your Situation",
            "## Applicable Consumer Rights",
            "## Relevant Legal Provisions",
            "## Possible Violations",
            "## Recommended Actions",
            "## Evidence Checklist",
            "## Where to File a Complaint",
            "## Complaint Draft",
            "## Important Disclaimer",
        ],
    },
    {
        "id": "refund_dispute",
        "complaint": (
            "I ordered a laptop from Amazon India worth ₹65,000. The laptop arrived with a "
            "cracked screen. I raised a return request within 24 hours and uploaded photos, "
            "but Amazon rejected my return saying the damage is not covered by their return policy. "
            "Their customer support stopped responding after the third complaint. "
            "How do I get a refund?"
        ),
        "expected_sections": [
            "## Complaint Category",
            "## Recommended Actions",
            "## Where to File a Complaint",
            "## Important Disclaimer",
        ],
    },
    {
        "id": "misleading_advertisement",
        "complaint": (
            "A hair oil brand advertised on TV that their product will regrow hair within 30 days, "
            "guaranteed. I used it for 60 days with no results at all. The company refuses to "
            "honour their money-back guarantee and claims the advertisement was 'aspirational'. "
            "Is this illegal? What can I do?"
        ),
        "expected_sections": [
            "## Complaint Category",
            "## Relevant Legal Provisions",
            "## Recommended Actions",
            "## Important Disclaimer",
        ],
    },
]

# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

SEPARATOR = "=" * 70


def run_test(case: dict) -> bool:
    """Run a single test case. Returns True if structural checks pass."""
    test_id = case["id"]
    complaint = case["complaint"]
    expected_sections = case["expected_sections"]

    print(SEPARATOR)
    print(f"TEST: {test_id}")
    print(SEPARATOR)
    print(f"COMPLAINT:\n{complaint}\n")

    result = pipeline.run(complaint)
    answer = result["answer"]
    sources = result["sources"]

    print(f"SOURCES:\n  {sources}\n")
    print(f"ANSWER:\n{answer}\n")

    # --- Structural checks ---
    checks_passed = True

    if not answer or not answer.strip():
        print(f"  [FAIL] Answer is empty for test '{test_id}'")
        checks_passed = False

    if not sources:
        print(f"  [WARN] No sources returned for test '{test_id}'")
        # Not a hard failure — empty collection could mean PDFs not fetched yet

    for section in expected_sections:
        if section not in answer:
            print(f"  [FAIL] Missing expected section '{section}' in answer for '{test_id}'")
            checks_passed = False

    if checks_passed:
        print(f"  [PASS] All structural checks passed for '{test_id}'")

    return checks_passed


def main():
    overall_pass = True

    for case in TEST_CASES:
        passed = run_test(case)
        if not passed:
            overall_pass = False

    print(SEPARATOR)
    if overall_pass:
        print("ALL TESTS PASSED")
    else:
        print("SOME TESTS FAILED — review the output above")
    print(SEPARATOR)

    sys.exit(0 if overall_pass else 1)


if __name__ == "__main__":
    main()
