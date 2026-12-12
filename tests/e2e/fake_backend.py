"""
Backend for browser tests: real API, database and retrieval on throwaway data,
with Gemini replaced by a predictable stand-in.

  python tests/e2e/fake_backend.py <work-dir> <port>

A complaint or question containing "SIMULATE-QUOTA" fails once with a quota
error, so the retry path can be exercised.
"""

import os
import shutil
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

work, port = Path(sys.argv[1]).resolve(), int(sys.argv[2])
shutil.copytree(PROJECT_ROOT / "data" / "raw", work / "raw")
shutil.copytree(PROJECT_ROOT / "data" / "chroma_db", work / "chroma_db")
os.environ.update(
    CONSUMERGUARD_DB_PATH=str(work / "e2e.db"),
    CONSUMERGUARD_CHROMA_DIR=str(work / "chroma_db"),
    CONSUMERGUARD_RAW_DIR=str(work / "raw"),
    CONSUMERGUARD_UPLOADS_PATH=str(work / "uploaded_documents.json"),
    JWT_SECRET_KEY="e2e-only-secret",
    GEMINI_API_KEY="e2e-key-not-real",
)

import uvicorn

import app.llm
from backend import crud
from backend.database import SessionLocal
from backend.main import app as api_app

ANSWER = """## Complaint Category
Defective Product. The phone stopped working soon after purchase.

## Summary of Your Situation
You bought a smartphone online for ₹25,000. It failed after 10 days and the seller has refused help.

## Applicable Consumer Rights
- You may seek redressal for goods with a defect. [Source 1]

## Relevant Legal Provisions
- The Consumer Protection Act, 2019 addresses defective goods. [Source 1]
- A reference that was never retrieved: Section 999.

## Possible Violations
The refusal **may** amount to a deficiency, if the defect is proven.

## Recommended Actions
1. Send a written complaint to the seller.
2. Call the National Consumer Helpline on 1915.

## Evidence Checklist
- Invoice and payment proof
- Photos or video of the fault

## Where to File a Complaint
The District Consumer Commission, for consideration up to ₹50 lakh.

## Complaint Draft
To [Seller name],
I bought a smartphone on [date] and it stopped working.

## Important Disclaimer
---
*This information is provided for general guidance only and does not constitute legal advice.*
---"""

_failed_once: set = set()


def fake_generate(prompt: str) -> str:
    time.sleep(1.5)  # long enough for the loading state to be visible
    marker = "SIMULATE-QUOTA"
    follow_up = "FOLLOW-UP QUESTION:" in prompt
    current = prompt.split("FOLLOW-UP QUESTION:")[-1] if follow_up else prompt
    if marker in current and follow_up not in _failed_once:
        _failed_once.add(follow_up)
        raise RuntimeError("429 RESOURCE_EXHAUSTED")
    if follow_up:
        question = current.strip().splitlines()[0]
        return f"Stand-in reply to: **{question}** [Source 1]\n\n*This is informational guidance only, not legal advice.*"
    return ANSWER


app.llm.generate = fake_generate

if __name__ == "__main__":
    from backend.database import init_db

    init_db()
    session = SessionLocal()
    crud.create_user(session, "admin@example.com", "Site Admin", "admin-pass-123", is_admin=True)
    session.close()
    uvicorn.run(api_app, host="127.0.0.1", port=port, log_level="warning")
