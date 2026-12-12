# data/raw — Knowledge Base Source Registry

This directory contains all source documents for the ConsumerGuard AI knowledge base.

**Governing rule:** Only documents listed in this registry and in `data/source_manifest.json`
may be used in the knowledge base. Do not add documents without updating both files.

---

## Official PDFs (downloaded or added manually)

These files are downloaded from official Indian government sources. Run
`python scripts/fetch_sources.py` to populate them. They will not be present
in this directory until that script is run.

| Local Filename | Document Title | Issuing Authority | Gazette Reference | Official Source Page |
|---|---|---|---|---|
| `cpa_2019_consumer_protection_act.pdf` | Consumer Protection Act, 2019 | Ministry of Law and Justice | Act No. 35 of 2019 | [India Code](https://www.indiacode.nic.in/indiacode/handle/123456789/16103) |
| `ecommerce_rules_2020.pdf` | Consumer Protection (E-Commerce) Rules, 2020 | Dept. of Consumer Affairs | G.S.R. 462(E), 23 Jul 2020 | [DCA Rules page](https://consumeraffairs.gov.in/acts-rules-regulations/rules) |
| `ecommerce_rules_2021_amendment.pdf` | Consumer Protection (E-Commerce) (Amendment) Rules, 2021 | Dept. of Consumer Affairs | G.S.R. 328(E), 17 May 2021 | [DCA Rules page](https://consumeraffairs.gov.in/acts-rules-regulations/rules) |
| `ecommerce_rules_2026_amendment.pdf` | Consumer Protection (E-Commerce) Amendment Rules, 2026 | Dept. of Consumer Affairs | G.S.R. 789(E), 9 Sep 2026 | [DCA Rules page](https://consumeraffairs.gov.in/acts-rules-regulations/rules) |
| `ccpa_misleading_ads_guidelines_2022.pdf` | Guidelines for Prevention of Misleading Advertisements, 2022 | CCPA / Dept. of Consumer Affairs | Under Section 18(2)(l) CPA 2019 | [DCA CCPA page](https://consumeraffairs.gov.in/ccpa) |
| `commission_procedure_regulations_2020.pdf` | Consumer Protection (Consumer Commission Procedure) Regulations, 2020 | NCDRC | F. No. A-105/CCPR/NCDRC/2020, 24 Jul 2020 | [DCA Regulations page](https://consumeraffairs.gov.in/acts-rules-regulations/regulations) |
| `a1930-03.pdf` | Sale of Goods Act, 1930 | Government of India | Act No. 3 of 1930 | [India Code](https://www.indiacode.nic.in/) |
| `Advisory-2.pdf` | Advisory on seller information displayed by marketplace e-commerce entities, 2021 | CCPA / Dept. of Consumer Affairs | F. No. J-25/59/2021-CCPA, 1 Oct 2021 | [CCPA guidelines and advisories](https://ccpa.doca.gov.in/guidelines) |
| `Book_on_Legal_Metrology_Packaged_Commodities_Rules,2011_with_all_amendments_whatsnews.pdf` | Legal Metrology (Packaged Commodities) Rules, 2011, consolidated with amendments | Dept. of Consumer Affairs | G.S.R. 202(E), 7 Mar 2011 | [DCA Rules page](https://consumeraffairs.gov.in/acts-rules-regulations/rules) |
| `The Consumer Protection (Consumer Disputes Redressal Commissions) Rules, 2020 & The Consumer Protection (General) Rules, 2020.pdf` | Consumer Disputes Redressal Commissions Rules and General Rules, 2020 | Ministry of Consumer Affairs | G.S.R. 448(E) and 449(E), 15 Jul 2020 | [West Bengal Consumer Affairs Acts and Rules](https://www.wbconsumers.gov.in/HtmlPages/con_Actrules.aspx) |
| `Mediation Rules_1732703912.pdf` | Consumer Protection (Mediation) Rules, 2020 | Dept. of Consumer Affairs | G.S.R. 450(E), 15 Jul 2020 | [DCA Rules page](https://consumeraffairs.gov.in/acts-rules-regulations/rules) |
| `guidelines-to-prevent.pdf` | CCPA service-charge guidelines for hotels and restaurants, 2022 | CCPA | F. No. J-25/57/2022-CCPA, 4 Jul 2022 | [CCPA guidelines and advisories](https://ccpa.doca.gov.in/guidelines) |
| `The Guidelines for Prevention and Regulation of Dark Patterns, 2023_1732707717.pdf` | Guidelines for Prevention and Regulation of Dark Patterns, 2023 | CCPA | Notification dated 30 Nov 2023 | [DCA CCPA page](https://consumeraffairs.gov.in/ccpa) |

> **Note on E-Commerce Amendment Rules 2026:** Published 9 September 2026 but
> comes into force on **1 January 2027**. Do not use it as authority for
> complaints arising before that date.

Ingestion includes only files registered in `data/source_manifest.json` or in
the admin upload index. Other PDFs left in this folder are ignored until their
source and content are verified. Exact duplicate downloads, third-party
commentary, and PDFs with no extractable text are not registered. For a scanned
PDF, obtain a searchable official copy or OCR it before adding it to the
knowledge base.

---

## Supplementary TXT Reference Files (created manually)

These files were created because no standalone downloadable PDF exists for these
topics. Each file is clearly labelled as a supplementary reference — not an
official government document. All legal provisions referenced inside them cite
their source section and Act by number.

| Local Filename | Topics Covered | Primary Sources Referenced |
|---|---|---|
| `ccpa_powers_and_functions_supplementary.txt` | CCPA establishment, powers, penalty provisions, complaint filing with CCPA, key CPA definitions | Sections 20, 21, 86–99, 2(7), 2(10), 2(11), 2(28), 2(47) of CPA 2019 |
| `nch_complaint_procedure_supplementary.txt` | NCH helpline (1915), online complaint registration, INGRAM platform, escalation options | [consumerhelpline.gov.in](https://consumerhelpline.gov.in/), DCA communications |
| `consumer_commission_filing_guide_supplementary.txt` | Three-tier commission system, pecuniary jurisdiction, limitation period, documents required, court fees, filing steps, appeal procedure, escalation path | Sections 2(6), 34–43, 47–50, 58–61, 69, 71, 72 of CPA 2019; Commission Procedure Regulations 2020 |

---

## Fetch Log

After running `scripts/fetch_sources.py`, a `fetch_log.json` file will appear
in this directory. It records the SHA-256 hash, retrieval timestamp, download
status, and PDF URL for every downloaded file. The fetch script uses this to
detect unchanged documents and skip re-downloading them.

---

## Verification Checklist

Before using any downloaded PDF in the knowledge base, manually verify:

- [ ] The PDF opens correctly and displays the expected document title.
- [ ] The gazette reference or Act number on the first page matches the manifest.
- [ ] The document is not a blank page, login redirect, or error page.
- [ ] For the 2026 E-Commerce Amendment: confirm you are aware it is not in force until 2027-01-01.

---

## What to Do If a PDF Download Fails

1. Open the `source_page` URL listed in `data/source_manifest.json` in your browser.
2. Manually download the PDF from that page.
3. Save it to `data/raw/` using the exact `local_filename` from the manifest.
4. Update `data/raw/fetch_log.json` with a manual entry if needed, or just re-run
   `fetch_sources.py` — if the file is already on disk with the correct content,
   the hash check will mark it as unchanged.
