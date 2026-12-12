# ConsumerGuard AI — Implementation Plan

## Top-Level Overview

**Goal:** Build a Retrieval-Augmented Generation (RAG) application that accepts Indian consumer complaints in natural language, retrieves relevant legal context from a local knowledge base, and uses the Gemini API to generate structured, legally-grounded responses.

**Scope:**
- A local knowledge base of Indian consumer protection laws and complaint procedures stored in ChromaDB.
- An embedding pipeline using Sentence Transformers to convert documents and queries into vectors.
- A Gemini API integration with a carefully engineered prompt that structures the final answer.
- A Streamlit frontend where users enter complaints and receive responses.

**Non-Goals:**
- No user authentication or login system.
- No persistent conversation history across sessions.
- No live web scraping of government websites.
- No deployment to cloud infrastructure.
- No invention of legal provisions — all knowledge base content must be real, verified source material.

**Approach:** Greenfield project. All files will be created from scratch following a simple, beginner-friendly structure.

---

## Architecture and Data Flow

### Two Phases

**Phase 1 — Knowledge Base Ingestion (run once, offline)**
1. Place PDF/text documents in `data/raw/`.
2. `scripts/ingest.py` reads and chunks every document.
3. Each chunk is embedded with Sentence Transformers.
4. Embeddings + metadata are stored in ChromaDB (persisted to `data/chroma_db/`).

**Phase 2 — Query and Answer (runtime, via Streamlit)**
1. User types a complaint in the Streamlit UI.
2. The complaint is embedded with the same Sentence Transformers model.
3. ChromaDB returns the top-K most semantically similar chunks.
4. Retrieved chunks + the complaint are assembled into a structured prompt.
5. The prompt is sent to the Gemini API.
6. The structured response is displayed in the Streamlit UI along with source references.

---

## Proposed Folder Structure

```
ConsumerGuard-Ai/
├── .env                        # Gemini API key (never commit)
├── .env.example                # Template showing required env vars
├── .gitignore                  # Excludes .env, chroma_db, __pycache__
├── requirements.txt            # All Python dependencies
├── README.md                   # Setup and usage instructions
│
├── data/
│   ├── raw/                    # Source PDFs and text files for the knowledge base
│   └── chroma_db/              # Persisted ChromaDB vector store (auto-created)
│
├── scripts/
│   └── ingest.py               # One-time script: chunk docs → embed → store in ChromaDB
│
├── app/
│   ├── __init__.py
│   ├── embedder.py             # Loads Sentence Transformers model, exposes embed()
│   ├── retriever.py            # Connects to ChromaDB, exposes retrieve(query, k)
│   ├── llm.py                  # Calls Gemini API, exposes generate(prompt)
│   ├── prompt_builder.py       # Assembles the final prompt from complaint + context
│   └── pipeline.py             # Orchestrates embedder → retriever → prompt → llm
│
├── frontend/
│   └── streamlit_app.py        # Streamlit UI — single entry point
│
└── plans/
    └── implementation_plan.md  # This file
```

---

## Dependencies and Requirements

**File:** `requirements.txt`

| Package | Purpose |
|---|---|
| `streamlit` | Frontend UI |
| `chromadb` | Vector database |
| `sentence-transformers` | Embedding model |
| `google-generativeai` | Gemini API client |
| `pymupdf` (imported as `fitz`) | PDF text extraction |
| `python-dotenv` | Load `.env` file into environment |
| `langchain-text-splitters` | Reliable recursive text chunking |

No other packages are needed. Keep the dependency list minimal.

---

## Sub-Tasks

---

### Sub-Task 1 — Project Scaffolding

**Status:** [x] complete

**Intent:**
Create the folder structure, configuration files, and dependency list so every subsequent sub-task has a stable, consistent project foundation to build on.

**Expected Outcomes:**
- All directories listed in the folder structure exist.
- `requirements.txt` lists all required packages with no extras.
- `.env.example` documents the `GEMINI_API_KEY` variable.
- `.gitignore` excludes `.env`, `data/chroma_db/`, and `__pycache__`.
- `README.md` contains setup instructions (install deps, add API key, run ingest, run app).

**Todo List:**
1. Create all directories: `data/raw/`, `data/chroma_db/`, `scripts/`, `app/`, `frontend/`, `plans/`.
2. Create `requirements.txt` with the packages listed in the Dependencies section.
3. Create `.env.example` with `GEMINI_API_KEY=your_key_here`.
4. Create `.gitignore`.
5. Create `app/__init__.py` as an empty file.
6. Create `README.md` with sections: Overview, Setup, Running the Ingestion Script, Running the App.

**Relevant Context:** Greenfield project — no existing files to preserve.

---

### Sub-Task 2 — Knowledge Base Content

**Status:** [x] complete

**Intent:**
Populate `data/raw/` with verified source documents covering Indian consumer protection law and complaint procedures. These documents are the sole factual basis for all answers the assistant gives. Quality here directly determines answer quality and legal accuracy.

**Expected Outcomes:**
- `data/raw/` contains at least the following document categories:
  1. Consumer Protection Act 2019 (or a reliable summary with section references).
  2. E-commerce Rules 2020 under CPA 2019.
  3. CCPA (Central Consumer Protection Authority) guidelines.
  4. National Consumer Helpline (NCH) complaint procedure.
  5. Consumer forum filing procedure (District, State, National).
  6. Common complaint category summaries: defective products, refund disputes, warranty, misleading ads.
- Each document is a `.pdf` or `.txt` file with a clear, descriptive filename.
- A `data/raw/README.md` lists every file, its source URL, and the date it was obtained.

**Todo List:**
1. Download or create text files for each document category listed above.
2. Name files clearly (e.g., `consumer_protection_act_2019.pdf`, `ecommerce_rules_2020.txt`).
3. Create `data/raw/README.md` with a table: Filename | Source | Date Obtained.
4. Do not include any invented or unverified content.

**Relevant Context:**
- The assistant must never invent legal provisions. Only content placed in `data/raw/` will be cited.
- If a full PDF is not available, a `.txt` file with accurate section-by-section summaries citing the official act is acceptable.

---

### Sub-Task 3 — Document Ingestion and Embedding Pipeline

**Status:** [x] complete

**Intent:**
Build `scripts/ingest.py` — the one-time script that reads every document in `data/raw/`, splits them into overlapping chunks, embeds each chunk, and stores the embeddings with metadata in ChromaDB.

**Expected Outcomes:**
- Running `python scripts/ingest.py` processes all files in `data/raw/` without errors.
- ChromaDB is persisted to `data/chroma_db/`.
- Each stored document has metadata: `source` (filename), `chunk_index` (integer).
- The script prints a summary: how many documents were processed and how many chunks were stored.
- Re-running the script does not create duplicate entries (use `upsert` or clear the collection first).

**Todo List:**
1. Create `app/embedder.py`:
   - Load `all-MiniLM-L6-v2` from Sentence Transformers (small, fast, good quality).
   - Expose a single function `embed(texts: list[str]) -> list[list[float]]`.
2. Create `scripts/ingest.py`:
   - Walk `data/raw/` and collect all `.pdf` and `.txt` files.
   - For `.pdf` files: use PyMuPDF (`fitz`) to extract text page by page.
   - For `.txt` files: read directly.
   - Use `RecursiveCharacterTextSplitter` from `langchain-text-splitters` with `chunk_size=500`, `chunk_overlap=50`.
   - Call `app/embedder.py` to embed all chunks in batches.
   - Connect to ChromaDB with `persist_directory="data/chroma_db"` and collection name `"consumer_laws"`.
   - Upsert all chunks with their embeddings and metadata.
   - Print a completion summary.

**Relevant Context:**
- `all-MiniLM-L6-v2` produces 384-dimensional embeddings. It is small enough to run on CPU without issues.
- Chunk size 500 / overlap 50 is a good starting point for legal text — large enough for context, small enough for precision.
- ChromaDB's `upsert` uses document IDs to avoid duplicates. Use `f"{filename}_chunk_{i}"` as the ID.

---

### Sub-Task 4 — Retrieval Module

**Status:** [x] complete

**Intent:**
Build `app/retriever.py` so the runtime pipeline can query ChromaDB and get back the most relevant text chunks for any given user complaint.

**Expected Outcomes:**
- `retrieve(query: str, k: int = 5)` returns a list of dicts, each containing `text`, `source`, and `distance`.
- The function embeds the query using `app/embedder.py` and queries ChromaDB with that embedding.
- The module connects to the already-persisted `data/chroma_db/` (read-only at runtime — does not re-ingest).

**Todo List:**
1. Create `app/retriever.py`.
2. On module load, connect to `data/chroma_db/` and open the `"consumer_laws"` collection.
3. Implement `retrieve(query, k=5)`:
   - Embed the query using `embedder.embed([query])`.
   - Call `collection.query(query_embeddings=..., n_results=k, include=["documents","metadatas","distances"])`.
   - Return a list of `{"text": ..., "source": ..., "distance": ...}` dicts.
4. Handle the case where the collection is empty or the DB directory does not exist — raise a clear `RuntimeError` with a message telling the user to run `ingest.py` first.

**Relevant Context:**
- ChromaDB distances are cosine distances (0 = identical, 2 = opposite). Lower is more relevant.
- `k=5` is a sensible default; the Streamlit UI can expose this as a slider later if needed.

---

### Sub-Task 5 — Prompt Engineering

**Status:** [x] complete

**Intent:**
Build `app/prompt_builder.py` to assemble the structured prompt that is sent to Gemini. The prompt design determines the quality, structure, safety, and honesty of every answer the assistant gives. This is the most important engineering decision in the project.

**Expected Outcomes:**
- `build_prompt(complaint: str, context_chunks: list[dict]) -> str` returns a complete, ready-to-send prompt string.
- The prompt instructs Gemini to produce a response with exactly these sections:
  1. **Complaint Category** — classified category (defective product / refund dispute / warranty / misleading advertisement / e-commerce complaint / other).
  2. **Summary of Your Situation** — brief neutral restatement of the complaint.
  3. **Relevant Legal Provisions** — specific laws/sections from the retrieved context only.
  4. **Recommended Actions** — step-by-step actions the consumer can take.
  5. **Evidence Checklist** — documents and records the consumer should gather.
  6. **Escalation Path** — where to escalate if initial steps fail (NCH → District Forum → State Commission → National Commission).
  7. **Complaint Draft** — a customizable formal complaint letter template.
  8. **Important Disclaimer** — standard disclaimer distinguishing informational guidance from legal advice.
- The prompt explicitly instructs the model: if the retrieved context does not contain enough information to answer confidently, say so rather than guessing.
- The prompt includes the retrieved chunks verbatim as a `CONTEXT` block so the model grounds its answer in real source material.

**Todo List:**
1. Create `app/prompt_builder.py`.
2. Write the system instruction block (role, rules, output format).
3. Write the context injection block (loop over `context_chunks`, include text and source filename).
4. Write the user complaint block.
5. Write the output format instructions listing the eight required sections.
6. Implement `build_prompt(complaint, context_chunks) -> str` that assembles these blocks.
7. Add a guard: if `context_chunks` is empty, inject a note telling the model the knowledge base returned no results and it must acknowledge this limitation.

**Relevant Context:**
- The retrieved chunks are from verified Indian legal documents. The prompt must tell the model to cite only what is in the context, not its training knowledge.
- Section headers in the output should use markdown (`##`) so Streamlit can render them cleanly.

---

### Sub-Task 6 — Gemini API Integration

**Status:** [x] complete

**Intent:**
Build `app/llm.py` to call the Gemini API with the assembled prompt and return the response text. Keep this module thin — it does one thing.

**Expected Outcomes:**
- `generate(prompt: str) -> str` calls Gemini and returns the model's text response.
- The API key is loaded from the `.env` file via `python-dotenv`. It is never hardcoded.
- If the API key is missing from the environment, the function raises a clear `ValueError`.
- The module uses `google-generativeai` and targets `gemini-1.5-flash` (fast, low cost, sufficient for this use case).
- Basic error handling: if the API call fails, re-raise with a human-readable message.

**Todo List:**
1. Create `app/llm.py`.
2. At module load: call `load_dotenv()` and read `GEMINI_API_KEY` from `os.environ`. Raise `ValueError` if missing.
3. Configure the `google.generativeai` client with the API key.
4. Implement `generate(prompt: str) -> str`:
   - Create a `GenerativeModel("gemini-1.5-flash")` instance.
   - Call `model.generate_content(prompt)`.
   - Return `response.text`.
5. Wrap the API call in a try/except and re-raise with a descriptive message on failure.

**Relevant Context:**
- `gemini-1.5-flash` has a large context window (1M tokens) so the full prompt with legal chunks will fit comfortably.
- The `.env` file must have the line `GEMINI_API_KEY=<actual_key>`. The `.env.example` shows the variable name without a real key.

---

### Sub-Task 7 — Pipeline Orchestration

**Status:** [x] complete

**Intent:**
Build `app/pipeline.py` to wire together the retriever, prompt builder, and LLM into a single callable function that the Streamlit frontend can call with one line.

**Expected Outcomes:**
- `run(complaint: str) -> dict` returns `{"answer": str, "sources": list[str]}`.
- Internally: retrieve top-5 chunks → build prompt → call LLM → extract unique source filenames → return.
- The Streamlit app only imports and calls `pipeline.run()`. All complexity is hidden.

**Todo List:**
1. Create `app/pipeline.py`.
2. Import `retriever`, `prompt_builder`, `llm`.
3. Implement `run(complaint: str) -> dict`:
   - Call `retriever.retrieve(complaint, k=5)`.
   - Call `prompt_builder.build_prompt(complaint, chunks)`.
   - Call `llm.generate(prompt)`.
   - Extract unique source filenames from the chunks metadata.
   - Return `{"answer": answer_text, "sources": unique_sources}`.

**Relevant Context:**
- Keeping the pipeline in one place makes it easy to adjust `k`, swap the LLM, or add logging later without touching the UI.

---

### Sub-Task 8 — Streamlit Frontend

**Status:** [x] complete

**Intent:**
Build `frontend/streamlit_app.py` — the user-facing interface. It must be clean, beginner-readable, and present the structured response clearly.

**Expected Outcomes:**
- Running `streamlit run frontend/streamlit_app.py` opens the app in a browser.
- The page has: a title, a brief description, a large text area for the complaint, and a submit button.
- After submission, a spinner is shown while the pipeline runs.
- The response is displayed with markdown rendering (section headers, bullet points).
- Below the response, a collapsible "Sources" section lists the filenames of retrieved documents.
- If an error occurs (e.g., ChromaDB not initialized), a clear error message is shown instead of a stack trace.
- A sidebar contains a brief "How to use" guide and a disclaimer note.

**Todo List:**
1. Create `frontend/streamlit_app.py`.
2. Set page config: title "ConsumerGuard AI", wide layout.
3. Add sidebar with usage instructions and disclaimer.
4. Add main area: title, description, `st.text_area` for complaint input, submit button.
5. On submit: validate input is not empty, call `pipeline.run(complaint)` inside `st.spinner`.
6. Display `result["answer"]` using `st.markdown`.
7. Display `result["sources"]` in a `st.expander("Sources")`.
8. Wrap pipeline call in try/except; display `st.error` on failure.

**Relevant Context:**
- `st.markdown` renders the `##` section headers and bullet points that the prompt engineering produces.
- Keep the UI minimal — no extra widgets beyond what is needed for the core flow.

---

### Sub-Task 9 — Testing and Evaluation

**Status:** [x] complete

**Intent:**
Write a lightweight test script that validates the full pipeline end-to-end and documents evaluation criteria so the developer knows when the system is working correctly.

**Expected Outcomes:**
- `scripts/test_pipeline.py` runs without errors after ingestion is complete.
- It tests three representative complaints (one per category) and prints the response for manual review.
- It checks that: the response is non-empty, the sources list is non-empty, and the response contains at least one of the expected section headers.
- A `docs/evaluation_criteria.md` document lists what a "good" response looks like for each complaint category.

**Todo List:**
1. Create `scripts/test_pipeline.py` with three hardcoded test complaints.
2. For each: call `pipeline.run()`, print the answer and sources, assert basic structural checks.
3. Create `docs/evaluation_criteria.md` with evaluation criteria per category:
   - Defective product: mentions Section 2(34) CPA 2019, recommends NCH or District Forum.
   - Refund dispute: mentions e-commerce rules, recommends written complaint to seller first.
   - Warranty: mentions manufacturer liability, evidence checklist includes warranty card.
   - Misleading advertisement: mentions CCPA, recommends filing with CCPA or ASCI.
   - E-commerce: mentions E-commerce Rules 2020, platform grievance officer step.

**Relevant Context:**
- These are manual review tests, not automated unit tests. The goal is to give the developer a checklist to judge response quality.
- Automated assertion is limited to structure (non-empty answer, sources present, section headers present).

---

## Key Design Decisions

| Decision | Choice | Reason |
|---|---|---|
| Embedding model | `all-MiniLM-L6-v2` | Small, fast, CPU-friendly, 384-dim, good semantic quality |
| LLM | `gemini-1.5-flash` | Free tier available, large context window, fast |
| Vector DB | ChromaDB (local) | No server needed, persistent, beginner-friendly |
| Chunk size | 500 chars / 50 overlap | Balances legal context completeness with retrieval precision |
| Top-K retrieval | 5 | Enough context without overwhelming the prompt |
| Text splitter | `RecursiveCharacterTextSplitter` | Respects paragraph/sentence boundaries in legal text |
| Frontend | Streamlit | Single-file UI, no HTML/CSS knowledge required |

---

## Safety and Honesty Constraints

These constraints must be enforced in the prompt template (Sub-Task 5) and cannot be overridden:

1. **No invented law:** The model is instructed to cite only what appears in the retrieved context.
2. **Acknowledge insufficient context:** If retrieval returns weak results, the model must say so.
3. **Disclaimer on every response:** Every answer ends with a disclaimer distinguishing information from legal advice.
4. **No hardcoded API keys:** The `.env` pattern must be used. The `.env` file must be in `.gitignore`.
