# ConsumerGuard AI — SRS Compliance Plan

## Confirmed Design Decisions

**Decision 1 — Sub-Task D (KB Refresh UI):**
Accept the 30–60 second blocking execution time. Use `subprocess.run()` (synchronous). Show progress with `st.status` or `st.spinner`. Display stdout/stderr in a `st.code` block after completion. Show `st.success` / `st.error` based on return code. Handle timeouts and subprocess errors with try/except. No background tasks, threads, or task queues.

**Decision 2 — 2026 E-Commerce Amendment (ingest now, filter by effective date):**
Ingest the 2026 amendment into ChromaDB immediately. Store `effective_date` and an `in_force` boolean (`"true"`/`"false"` as string, since ChromaDB requires string metadata) in every chunk from that document. At query time in `app/retriever.py`, filter out any chunk where `in_force == "false"` by comparing `effective_date` against `datetime.date.today()`. From 1 January 2027 onward, the comparison automatically flips and the amendment is retrieved without re-ingestion. The 2026 amendment's `fetch_sources.py` guard (which previously skipped the download for future-effective documents) must be removed or adjusted so the PDF can be downloaded now.

## Top-Level Overview

**Goal:** Close every gap identified between the current implementation and the SRS (v1.0, November 2026).

**Audit Summary:**

| Requirement | Current Status | Action Needed |
|---|---|---|
| FR-01 Complaint submission | ✅ PASS | None |
| FR-02 Complaint classification | ⚠️ PARTIAL | Rename "Other" → "Service Deficiency / Unknown" |
| FR-03 Analysis — no assumed facts | ✅ PASS | None |
| FR-04 Semantic retrieval | ✅ PASS | None |
| FR-05 Rights explanation citing sections | ⚠️ PARTIAL | Richer metadata in prompt (from Sub-Task A) |
| FR-06 Step-by-step resolution guidance | ✅ PASS | None |
| FR-07 Evidence checklist | ✅ PASS | None |
| FR-08 Complaint letter — editable | ⚠️ PARTIAL | UI text area for editing + copy |
| FR-09 Source citation with title/authority/URL/date | ❌ FAIL | Store manifest metadata in ChromaDB; expose in UI |
| FR-10 Ingestion from PDF + TXT | ✅ PASS | None |
| FR-11 ChromaDB storage and retrieval | ✅ PASS | None |
| FR-12 KB refresh — UI trigger | ⚠️ PARTIAL | Add sidebar refresh button in Streamlit |
| FR-13 Error handling | ✅ PASS | None |
| FR-14 Disclaimer on every response | ✅ PASS | None |
| NFR Security | ✅ PASS | None |
| NFR Usability | ✅ PASS | None |
| NFR Maintainability | ✅ PASS | None |
| NFR Accuracy — effective-date filtering | ⚠️ PARTIAL | Filter out not-yet-in-force chunks at retrieval |

**Non-Goals of this plan:**
- Multilingual support (FR future enhancement).
- Voice input (FR future enhancement).
- Document upload by users (FR future enhancement).
- Automated complaint portal filing (FR future enhancement).

**Approach:** Four focused sub-tasks, each touching a small number of files. Sub-tasks are ordered by dependency — Sub-Task A must complete before Sub-Tasks B and C, because those depend on the richer metadata it introduces.

---

## Sub-Task A — Rich Source Metadata in ChromaDB

**Status:** [x] complete

**Intent:**
FR-09 requires source citations to include document title, issuing authority, source URL, publication date, and effective date — not just a filename. Currently `scripts/ingest.py` stores only `source` (filename) and `chunk_index` in ChromaDB. The `data/source_manifest.json` already holds all the required metadata for every document. This sub-task connects the manifest to the ingestion pipeline so full metadata flows into every stored chunk and is available at retrieval time.

**Expected Outcomes:**
- Every chunk in ChromaDB carries these metadata fields:
  - `source` — filename (unchanged, keeps backward compatibility)
  - `document_title` — e.g. "Consumer Protection Act, 2019"
  - `short_name` — e.g. "CPA 2019"
  - `issuing_authority` — e.g. "Ministry of Law and Justice, Government of India"
  - `source_page` — the official government web page URL
  - `gazette_reference` — e.g. "Act No. 35 of 2019" (empty string if not applicable)
  - `publication_date` — ISO date string (empty string if not applicable)
  - `effective_date` — ISO date string (empty string if not applicable)
  - `source_type` — "official_pdf" or "supplementary_txt"
  - `chunk_index` — integer (unchanged)
- `app/retriever.py` returns all of the above fields in each result dict.
- Retrieval is filtered: chunks whose `effective_date` is in the future (relative to today's date) are excluded from results, so the 2026 E-Commerce Amendment (effective 2027-01-01) is not cited before it comes into force.

**Todo List:**
1. Modify `scripts/ingest.py`:
   - Load `data/source_manifest.json` once at startup.
   - Build a dict keyed by `local_filename` → manifest entry.
   - When constructing `metadatas` for each chunk, look up the filename in that dict and add the fields listed above. If a file is not in the manifest (e.g. a manually dropped document), fall back to filename-only as today.
2. Modify `app/retriever.py`:
   - Update the return dict in `retrieve()` to include all new metadata fields alongside the existing `text`, `source`, and `distance` fields.
   - Add effective-date filtering: after the query returns results, remove any chunk whose `in_force` metadata field equals `"false"` (computed by comparing `effective_date` against `datetime.date.today()` at query time). Use `datetime.date.fromisoformat()` for parsing. If `effective_date` is empty or absent, treat the chunk as in-force.

**Relevant Context:**
- `data/source_manifest.json` — the full metadata source. Key fields per entry: `document_title`, `short_name`, `issuing_authority`, `primary_source.source_page`, `gazette_reference`, `publication_date`, `effective_date`, `source_type`, `local_filename`.
- `scripts/ingest.py` — `metadatas` list at line ~133. Currently: `{"source": filepath.name, "chunk_index": i}`.
- `app/retriever.py` — return dict at line ~93. Currently: `{"text": doc, "source": meta.get("source"), "distance": dist}`.
- ChromaDB metadata values must be strings, integers, floats, or booleans — not None. Use empty string `""` for missing/null values.
- After running this sub-task, `scripts/ingest.py` must be re-run to repopulate ChromaDB with the new metadata. Note this in the sub-task's implementation comments.
- `scripts/fetch_sources.py` — lines ~144–152 contain a guard that returns `"skipped_not_in_force"` for future-effective documents. Per Decision 2, this guard must be changed to a **warning-only** behaviour (download the file, but log a note that it is not yet in force) so the 2026 amendment PDF can be fetched now.

---

## Sub-Task B — Richer Source Citations in Prompt and UI

**Status:** [x] complete

**Intent:**
FR-05 requires the system to identify relevant legal provisions by section. FR-09 requires source citations to show document title, issuing authority, section/provision, source URL, and publication/effective date — not just a filename. With Sub-Task A complete, `retriever.py` now returns rich metadata. This sub-task uses that metadata in the prompt (so Gemini cites sources properly) and in the Streamlit Sources expander (so users can click through to official documents).

**Expected Outcomes:**
- Each source block injected into the Gemini prompt reads:
  ```
  --- Source N: Consumer Protection Act, 2019 (CPA 2019) ---
  Issuing Authority: Ministry of Law and Justice, Government of India
  Gazette Reference: Act No. 35 of 2019
  Effective Date: 2019-07-20
  Source URL: https://www.indiacode.nic.in/indiacode/handle/123456789/16103?view_type=browse
  Source Type: official_pdf
  [chunk text]
  ```
- When issuing authority or gazette reference is unavailable (empty string), that line is omitted.
- The Streamlit "Sources" expander shows one entry per unique source, displaying: document title, issuing authority (if available), source URL as a clickable link (if available), and effective date (if available).

**Todo List:**
1. Modify `app/prompt_builder.py` — context injection block:
   - Replace the current `f"--- Source {i}: {source} ---"` with a formatted block that includes `document_title`, `short_name`, `issuing_authority`, `gazette_reference`, `effective_date`, `source_page`, and `source_type`.
   - Only include a line if the value is a non-empty string.
2. Modify `frontend/streamlit_app.py` — Sources expander:
   - Instead of listing bare filenames, build one entry per unique `source` (filename) using the richer fields from `result["sources"]`.
   - `pipeline.py` currently returns `sources` as a list of filename strings. Update `app/pipeline.py` to return `sources` as a list of dicts (one per unique source), each containing the full metadata fields needed for display.
   - In the expander, show: document title (bold), issuing authority, effective date, and a clickable `source_page` URL. Fall back gracefully if any field is empty.

**Relevant Context:**
- `app/prompt_builder.py` — context block starting at line ~54.
- `app/pipeline.py` — `sources` extraction at lines ~44–50. Currently returns `list[str]`; will become `list[dict]`.
- `frontend/streamlit_app.py` — Sources expander at lines ~127–133. Currently iterates over strings.
- Keep the change to `pipeline.py`'s return type minimal — only the `sources` field changes from `list[str]` to `list[dict]`. The `answer` field is unchanged.

---

## Sub-Task C — Editable Complaint Letter in Streamlit

**Status:** [x] complete

**Intent:**
FR-08 requires users to be able to review and edit the generated complaint letter before using it. Currently the entire AI response — including the complaint draft — is rendered as read-only markdown. This sub-task extracts the `## Complaint Draft` section from the AI response and presents it in an editable `st.text_area`, satisfying FR-08's editability requirement.

**Expected Outcomes:**
- After a response is generated, the complaint draft section appears in a separate editable `st.text_area` below the main markdown response.
- The text area is pre-filled with the content of the `## Complaint Draft` section extracted from the AI response.
- The main response markdown still shows all other sections (category, summary, provisions, actions, checklist, escalation, disclaimer) in read-only form.
- If the AI response does not contain a `## Complaint Draft` section (e.g., the model omitted it), a friendly message is shown instead of an empty text area.

**Todo List:**
1. Add a helper function `extract_complaint_draft(answer: str) -> str | None` in `frontend/streamlit_app.py`:
   - Use a simple string split on `"## Complaint Draft"` and the next `"## "` heading (or end of string) to extract the section text.
   - Return `None` if the section is not found.
2. In the response display block of `streamlit_app.py`:
   - Display the full AI answer **minus the Complaint Draft section** as `st.markdown` (read-only).
   - Below it, add an `st.subheader("📝 Complaint Draft")`.
   - Show the extracted draft in `st.text_area("Edit and copy this complaint letter:", value=draft_text, height=350)`.
   - If `extract_complaint_draft` returns `None`, show `st.info("The model did not generate a complaint draft for this complaint.")` instead.

**Relevant Context:**
- `frontend/streamlit_app.py` — response display block at line ~125: `st.markdown(result["answer"])`.
- The `## Complaint Draft` section is always the 7th section in the prompt's output format (see `app/prompt_builder.py`, lines ~112–115), followed by `## Important Disclaimer`.
- Keep the extraction logic simple: no regex required — `str.split("## Complaint Draft")` is sufficient.

---

## Sub-Task D — KB Refresh UI Trigger in Streamlit

**Status:** [x] complete

**Intent:**
FR-12 requires a mechanism to refresh the knowledge base. The `scripts/fetch_sources.py` and `scripts/ingest.py` scripts work correctly but can only be triggered from the command line. This sub-task adds a sidebar panel in Streamlit that lets a maintainer run both steps from the browser, satisfying FR-12's UI integration requirement.

**Expected Outcomes:**
- The Streamlit sidebar has a collapsible "🔧 Knowledge Base Maintenance" section below the existing "About" section.
- Inside, there are two buttons:
  1. **"Download / Refresh Source Documents"** — runs `scripts/fetch_sources.py` as a subprocess and streams its stdout to a `st.text` or `st.code` widget.
  2. **"Re-index Knowledge Base"** — runs `scripts/ingest.py` as a subprocess and streams its output similarly.
- Each button is disabled while the other is running (Streamlit's stateless model means this is best-effort — a note is shown that only one operation should run at a time).
- Both buttons show a spinner while running and display the final exit status (success / failure) after completion.
- A warning note reminds the user that these operations require internet access (for fetch) and that the app must be restarted after re-indexing for the new embeddings to load.

**Todo List:**
1. In `frontend/streamlit_app.py`, add a new sidebar section after the existing "About" expander/section.
2. Use `subprocess.run()` (not `subprocess.Popen`) with `capture_output=True` to run each script. Use `sys.executable` instead of a hardcoded `python` path so the venv Python is always used.
3. Display stdout and stderr in a `st.code` block after the subprocess completes.
4. Show `st.success` or `st.error` based on the subprocess return code.
5. Compute script paths relative to the Streamlit app file's location (`Path(__file__).resolve().parent.parent / "scripts" / "..."`) so the UI works regardless of the current working directory.

**Relevant Context:**
- `frontend/streamlit_app.py` — sidebar section ends at line ~68.
- `scripts/fetch_sources.py` — takes no required arguments; `--dry-run` flag available.
- `scripts/ingest.py` — takes no arguments.
- `sys.executable` gives the path to the currently running Python interpreter (the venv one).
- Streamlit reruns the entire script on every interaction — subprocess output must be captured synchronously (not streamed line-by-line) to avoid partial output issues.

---

## Key Design Decisions

| Decision | Choice | Reason |
|---|---|---|
| Metadata source for ChromaDB | `data/source_manifest.json` | Already authoritative; avoids duplicating metadata |
| Fallback for files not in manifest | Filename-only (current behaviour) | Prevents ingestion failure for manually added files |
| Effective-date filtering location | `app/retriever.py` after query | Single enforcement point; transparent to callers |
| `pipeline.py` sources return type | `list[dict]` instead of `list[str]` | Carries full metadata to the UI without an extra lookup |
| Letter editing widget | `st.text_area` (editable) | Directly satisfies FR-08; no extra libraries needed |
| KB refresh execution | `subprocess.run` with `sys.executable` | Reuses existing scripts; venv-safe; no code duplication |
