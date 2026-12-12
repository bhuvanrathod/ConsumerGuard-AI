<<<<<<< HEAD
# ConsumerGuard AI

An assistant for Indian consumer complaints. Describe a dispute in plain language and get a structured explanation of your options, with the legal passages it was based on.

A React website served by FastAPI, with SQLite, ChromaDB, Sentence Transformers (`all-MiniLM-L6-v2`) and Google's Gemini API.

> ConsumerGuard AI provides educational legal information. It is **not** a substitute for professional legal advice, and an answer based on one person's description does not establish that any law has been broken.

---

## Features

| Area | What it does |
|---|---|
| Website | Information bar, header with navigation, footer, light and dark theme toggle, layouts for desktop, tablet and phone |
| Home page | Quick-start complaint box, common problem examples, how it works, consumer rights, frequently asked questions |
| Accounts | Sign up, log in, log out, account page, 24-hour sessions, hashed passwords |
| Complaint analysis | Category, summary, applicable rights, legal provisions, possible violations, actions, evidence checklist, where to file, complaint draft, disclaimer |
| Follow-up questions | Suggested and typed questions that keep the original complaint and recent messages as context |
| Chat history | Per user, grouped by date, search, rename, delete with confirmation, restored after refresh or login; new conversation |
| Complaint draft | Edit in the page, download as PDF, Word or text, or copy |
| Evidence and citations | Retrieved passages with document, authority, effective date, official link, PDF page and section where they can be determined; unmatched section references are flagged |
| Administration | Separate admin login; dashboard with totals, documents (upload and removal), maintenance (re-ingest, source download), retrieval diagnostics and users |

Administrators can see account details and totals, never the content of users' conversations.

---

## Architecture

```mermaid
flowchart LR
    U["React website<br/>frontend/react/"] <-->|"pages, assets and JSON<br/>HttpOnly session cookie"| A["FastAPI server<br/>backend/main.py"]
    A <--> D[("SQLite<br/>users, conversations, messages")]
    A --> X["Draft export<br/>backend/exports.py"]
    A --> P["RAG pipeline<br/>app/pipeline.py"]
    P --> E["Embedding<br/>all-MiniLM-L6-v2"]
    E --> C[("ChromaDB<br/>consumer_laws")]
    C -->|top passages| L["Page and section lookup<br/>app/citations.py"]
    L --> B["Prompt builder<br/>app/prompt_builder.py"]
    B --> G["Gemini API<br/>app/llm.py"]
    G -->|answer + sources| A
    R["data/raw<br/>PDF and TXT"] -->|"scripts/ingest.py<br/>or admin upload"| C
    R --> L
```

One complaint, step by step:

1. The website sends the complaint to `POST /api/chat/analyse`.
2. The server saves the conversation and the user's message, so they survive an AI or network failure.
3. The complaint is embedded and the five closest passages are retrieved. Documents not yet in force are excluded.
4. Each passage is located in its source file to find the page and section.
5. Gemini receives the passages with numbered source markers and instructions to rely only on them.
6. The answer and its sources are saved and displayed.

For follow-ups, retrieval combines a search on the question alone with a search on the question plus the original complaint.

---

## Setup

Tested on Windows 11 with Python 3.13. All commands run from the project folder.

### 1. Create a virtual environment

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
```

If PowerShell blocks activation, call the interpreter directly, as in `.venv\Scripts\python.exe run.py`.

The older `venv` folder was created on a different computer and does not run elsewhere. Use `.venv`.

### 2. Install

```powershell
pip install -r requirements.txt
```

This downloads PyTorch, so allow some time. The embedding model is downloaded on first use. The website is already built, so Node.js is only needed to change it.

### 3. Configure

```powershell
copy .env.example .env
```

Set `GEMINI_API_KEY` in `.env`. Skip this step if `.env` already holds your key. The model is set by `_MODEL_NAME` in `app/llm.py`; use an API model ID such as `gemini-3.6-flash` (lower case, with hyphens).

| Variable | Required | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | Yes | Gemini API key |
| `JWT_SECRET_KEY` | No | Signs login tokens. If unset, a random one is stored in `data/.jwt_secret` |
| `ADMIN_SETUP_KEY` | No | Enables `POST /api/admin/create-admin`; send it as the `X-Admin-Setup-Key` header |

### 4. Knowledge base

A ChromaDB index is included in `data/chroma_db`. To build or rebuild it from `data/raw`:

```powershell
python scripts/fetch_sources.py   # optional: download official PDFs
python scripts/ingest.py          # stop the app first
```

While the app is running, use **Admin dashboard → Maintenance** instead. It backs up the index first.

### 5. Create an administrator

```powershell
python scripts/create_admin.py
```

It asks for an email, name and hidden password. It can also promote an existing account. There is no default administrator password.

---

## Run

```powershell
python run.py
```

Open the address it prints (normally http://localhost:8000). The administrator login is at `/admin/login`. The first start can take about a minute. A busy port is skipped automatically. Press Ctrl+C to stop.

The same without the launcher:

```powershell
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

API documentation is at `/docs`. The database `data/consumeguard.db` is created on first start.

The earlier Streamlit interface is still available with `python run.py --streamlit`.

---

## Changing the website

The source is in `frontend/react/src`. The server delivers the built copy in `frontend/react/dist`, so **rebuild after every change**. Needs Node.js 20.19 or newer (tested with 24).

```powershell
cd frontend\react
npm install
npm run build        # writes dist/, then restart or reload the app
npm run dev          # live preview at the address it prints; run the backend on port 8000 as well
```

| Folder in `src` | Contents |
|---|---|
| `layout/` | Site header and footer, admin dashboard frame |
| `pages/` | Home, legal sources, guidance, about, sign up and log in, account, `admin/` pages |
| `assistant/` | Chat history, new complaint, conversation, draft downloads and their shared state |
| `components/` | Buttons, dialogs, menus, notices, theme toggle |
| `styles/` | Design tokens and page styles |
| `content.js` | Site text, including legal figures |

---

## Tests

```powershell
pip install -r requirements-dev.txt
python -m pytest                          # API, retrieval, citations, admin, downloads
$env:CONSUMERGUARD_E2E = "1"
python -m pytest tests/e2e/test_web.py    # website in Microsoft Edge
python -m pytest tests/e2e/test_ui.py     # earlier Streamlit interface
python scripts/evaluate_live.py           # real Gemini calls, about 15 requests
```

All but the last use throwaway copies of the data and a stand-in for Gemini. Results are in [docs/test_report.md](docs/test_report.md).

---

## Project structure

```
app/             RAG pipeline: embedder, retriever, citations, prompts, Gemini, errors
backend/         FastAPI app, authentication, database, exports, knowledge base, page serving
frontend/react/  the website: src/ (React source), dist/ (built site that is served)
frontend/web/    an earlier plain JavaScript version, no longer used
frontend/        also the earlier Streamlit interface (streamlit_app.py, ui/)
scripts/         fetch_sources, ingest, create_admin, test_pipeline, evaluate_live
tests/           automated tests; tests/e2e for browser tests
data/            source documents, manifest, ChromaDB index and backups
docs/            test report and evaluation criteria
run.py           starts the server
```

The website loads nothing from other servers. It uses React, React Router, react-markdown and remark-gfm (MIT), Lucide icons (ISC) and the Inter font (SIL Open Font License), all bundled into the build.

---

## Known limitations

**Legal content and retrieval**
- The included index holds 5 of the 11 documents in `data/raw`. Missing: the National Consumer Helpline, commission filing and CCPA summaries, and the e-commerce corrigendum, 2021 amendment and 2026 amendment. Re-ingest to add them.
- Retrieval precision is moderate. Long complaint descriptions do not always surface the most relevant provision.
- An unrelated question can score as close as a real complaint. The "no closely matching passage" warning only catches clearly unrelated text.
- Section numbers are detected from numbering in the source text; amendment documents get none. Page numbers are positions in the PDF file, not printed Gazette page numbers.
- The citation check confirms that a number appears in the retrieved text, not that the answer explains it correctly.
- The supplementary `.txt` files are summaries, not official publications, and contain some garbled punctuation. The Hindi halves of the Gazette PDFs extract poorly and can take up retrieval results.
- Pecuniary limits printed in the 2019 Act were revised by the 2021 Jurisdiction Rules.

**AI service**
- The free tier allowed 20 requests per day for `gemini-3.6-flash` when tested. A temporary service error is retried up to three times, and retries may count against the limit.
- Complaint text is sent to Google's Gemini API. Do not include sensitive personal data.
- AI output can be incomplete or wrong.

**Security and operation (suitable for a local demonstration, not public hosting)**
- No HTTPS, login rate limiting, email verification or password reset.
- Logging out clears the session cookie but does not revoke the token before its 24-hour expiry.
- One server process is assumed.
- An unsent draft is kept only in the current browser tab.
=======
# ConsumerGuard-AI
ConsumerGuard AI is an AI-powered consumer rights assistant that uses RAG, ChromaDB, and Gemini to help users understand Indian consumer protection laws, analyse complaints, find relevant legal information, and explore possible solutions through an interactive platform.
>>>>>>> 946ff6592edd8dce6462025d4955e4fc405a4f1d
