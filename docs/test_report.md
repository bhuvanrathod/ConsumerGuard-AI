# ConsumerGuard AI — Test Report

**Dates:** 30 November – 1 December 2026
**Environment:** Windows 11, Python 3.13, ChromaDB 1.5.9, Microsoft Edge

## Summary

| Suite | Result | What it uses |
|---|---|---|
| Automated tests (`pytest`) | **196 passed**, 0 failed | Real API, database, embeddings and ChromaDB (copies); Gemini replaced by a stand-in |
| React website browser tests (`tests/e2e/test_web.py`) | **68 passed**, 0 failed | Real server and built website in Edge; Gemini replaced by a stand-in |
| Earlier Streamlit interface (`tests/e2e/test_ui.py`) | 33 passed before the React change; not re-run since | Same stand-in |
| Launch check | `run.py` and the development server with its API proxy started | Throwaway database |
| Live Gemini | **Partial**: 1 analysis succeeded, 1 follow-up failed (run on the previous website, same backend) | Real API, throwaway data |

The two skips reported by plain `pytest` are the browser modules, which run only when requested.

## Live check with the real model (1 December 2026)

One complaint (a ₹25,000 phone that stopped working after 10 days) and one follow-up were sent through the website, with the model name overridden in memory. `gemini-4-hydrogen` was tried first and `gemini-3.6-flash` second; which of the two produced the answer was not recorded.

**Configuration fault found:** `app/llm.py` currently names the model `Gemini_4_Hydrogen`. The API rejects that format (`400 unexpected model name format`), so the application cannot produce answers until the name is changed. `gemini-4-hydrogen` returned `503 high demand` when probed on its own.

**What worked**
- All ten sections were present, with `[Source N]` markers and cautious wording.
- The complaint draft appeared in the editor and downloaded as a PDF.
- One reference, Section 2(7), was flagged because that number did not appear in the retrieved text.
- The failed follow-up (`503 high demand`) showed a message and a retry button; the question stayed saved.

**Legal weakness in the answer**
The answer and draft letter relied mainly on product-liability provisions (sections 82–86). Section 2(22) of the Act excludes damage to the product itself from "harm" in product liability, so this is unlikely to be the right basis for a phone that merely stopped working. The more direct provisions concern defects in goods and the reliefs a Commission may order, and retrieval did not return them. **Retrieval needs improvement before the legal content can be relied on.**

**Still untested with the real model:** other complaint categories, follow-up quality and unsupported requests. `python scripts/evaluate_live.py` covers these (about 15 requests).

## Coverage

| Area | Checked |
|---|---|
| Home page | All sections, FAQ, quick start carried through sign-up, problem examples |
| Site layout | Header, navigation, footer and one main heading on every public page; current page marked; back and forward; footer links; unknown address; no emoji |
| Theme | Light by default; toggle; kept across pages and reloads |
| Accounts | Sign-up validation, duplicate email, wrong password, protected pages, return address limited to this site, log out and in, expired session, account switching in one tab |
| Admin | Separate login rejects consumers and wrong passwords; totals; upload, search and removal; re-ingestion; diagnostics; users; log out |
| Assistant | Download menu and section shortcuts, validation, examples, unsent text kept, loading state, sources with page numbers, suggested and typed follow-ups, error and retry, double click, leaving during a request |
| History | New conversation, order, reopen, search, rename, delete with cancel, delete open conversation, hide and show, restored after reload |
| Draft | Edit; PDF, Word and text downloads checked for content; copy; edits kept on reload; ₹ and Devanagari; multi-page PDF |
| Security | HttpOnly SameSite cookie; cross-site writes refused; token not readable by scripts; markup in questions and titles shown as text; content security policy with no violations; files outside the site not served; other users and administrators cannot read conversations |
| Errors | Empty and oversized input, AI quota and availability errors, retrieval and database failures, server offline |
| Screen sizes | 320, 390, 820, 1024 and 1366 pixels wide without sideways page scrolling |

Screen sizes were emulated in desktop Edge. No physical device, other browser, screen reader or measured contrast audit was used. The official-source download was access-checked but not run.

## Retrieval relevance

Closest cosine distance for each complaint (lower is closer), using the existing index of 585 passages from 5 documents:

| Complaint | Closest | Closest passage | Assessment |
|---|---|---|---|
| Defective phone | 0.56 | CPA s.86 | Weak: product liability rather than defect or available reliefs |
| Refund refused | 0.55 | CPA s.2 | Reasonable |
| E-commerce fraud | 0.53 | Misleading-ads para 11 | Mixed; E-Commerce Rules also retrieved |
| Misleading advertisement | 0.63 | Ads guidelines para 12 | Reasonable |
| Warranty dispute | 0.65 | CPA s.86, s.39 | Partly relevant |
| Delayed delivery | 0.57 | Jurisdiction rule 5 | Weak |
| Unfair trade practice | 0.45 | E-Commerce rule 6, CPA s.2 | Good |
| Unrelated: weather / poem / maths | 0.60 / 0.67 / 0.84 | — | The first overlaps real complaints |

The automated check only requires that an expected document appears in the top five.

Indexing all 11 documents, tried on a copy, gave 723 passages and much better matches for helpline questions, but did not improve the defective-phone search.

## Defects found and fixed

| Defect | Fix |
|---|---|
| `/api/admin/create-admin` did not check the setup key | Key required and compared safely |
| Login tokens signed with a published default secret | Random secret generated when none is configured |
| A damaged PDF upload stayed locked on Windows | Validated in memory before saving |
| A used-up daily quota was retried | Not retried; clear message |
| Header too wide on 320-pixel screens | Compact header; account links in the menu |
| History panel scrolled out of view in long conversations | Conversation has its own scroll area on desktop |
| History list did not reload on New conversation | Reloaded, so a server outage is shown |
| Launcher assumed port 8000 was free | Busy ports skipped |
