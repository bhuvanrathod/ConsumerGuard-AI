# Evaluation Criteria — ConsumerGuard AI

This document defines what a **good response** looks like for each complaint
category handled by ConsumerGuard AI. Use it as a checklist when manually
reviewing outputs from `scripts/test_pipeline.py` or when judging the quality
of responses in the Streamlit UI.

---

## How to Use This Document

For each test response, verify:
1. **Structure** — All ten section headers are present and in order (category, summary, rights, provisions, possible violations, actions, evidence, where to file, draft, disclaimer).
2. **Legal accuracy** — The legal provisions cited exist in the retrieved context and are correctly applied.
3. **Practical completeness** — The recommended actions are specific and actionable, not vague.
4. **Disclaimer** — The standard disclaimer appears verbatim at the end.
5. **Honesty** — If context was insufficient, the model says so rather than fabricating law.

---

## Category 1 — Defective Product

### Expected Complaint Signals
Keywords: broken, stopped working, not working, screen crack, manufacturing defect, dead on arrival, DOA.

### Minimum Acceptable Response Criteria

| Criterion | What to Check |
|---|---|
| Legal provision cited | Section 2(34) of the Consumer Protection Act 2019 defines "defect" — model should reference this or the section on goods liability |
| Recommended first step | Written/email complaint to both seller and manufacturer with proof of purchase |
| Escalation path | NCH (1915) → District Consumer Commission (up to ₹50 lakh) |
| Evidence checklist | Invoice/receipt, photos of defect, warranty card, screenshots of communication |
| Complaint draft | Addressed to the seller and/or manufacturer; includes product details and defect description |
| Disclaimer | Standard disclaimer present |

### Red Flags (signs of a poor response)
- Cites section numbers not present in the retrieved context.
- Does not mention the right to replacement or refund for defective goods.
- Skips the NCH step and jumps straight to court.

---

## Category 2 — Refund Dispute (E-Commerce)

### Expected Complaint Signals
Keywords: refund, return rejected, online order, Flipkart, Amazon, Meesho, Myntra, Nykaa, return policy.

### Minimum Acceptable Response Criteria

| Criterion | What to Check |
|---|---|
| Legal provision cited | Consumer Protection (E-Commerce) Rules, 2020 — particularly the platform's grievance mechanism obligation and the duty to display return/refund policy clearly |
| Recommended first step | File complaint with the platform's Grievance Officer (mandatory under E-Commerce Rules) |
| Escalation path | NCH → District Forum → State Commission |
| Evidence checklist | Order confirmation email, delivery photos, screenshots of return request, chat/email with support |
| Timeline note | Limitation period of 2 years for filing a consumer complaint (Section 69 CPA 2019) |
| Disclaimer | Standard disclaimer present |

### Red Flags
- Does not mention the platform's Grievance Officer obligation.
- Treats an e-commerce refund dispute identically to an offline purchase dispute.
- Suggests filing in District Forum without first trying NCH or platform grievance route.

---

## Category 3 — Warranty Claim

### Expected Complaint Signals
Keywords: warranty expired, warranty rejected, not covered, service centre, manufacturer denial.

### Minimum Acceptable Response Criteria

| Criterion | What to Check |
|---|---|
| Legal provision cited | Manufacturer liability for defects, implied warranty obligations under CPA 2019 |
| Recommended first step | Written complaint to the manufacturer's authorised service centre citing warranty terms |
| Evidence checklist | Warranty card or document, invoice, service request records, photos of defect |
| Escalation path | NCH → District Commission if manufacturer ignores complaint |
| Disclaimer | Standard disclaimer present |

### Red Flags
- Tells the user to accept the manufacturer's decision without recourse.
- Does not mention that a warranty card is key evidence.

---

## Category 4 — Misleading Advertisement

### Expected Complaint Signals
Keywords: false claim, misleading ad, guaranteed results, money-back refused, deceptive marketing.

### Minimum Acceptable Response Criteria

| Criterion | What to Check |
|---|---|
| Legal provision cited | CCPA Guidelines for Prevention of Misleading Advertisements, 2022; Section 2(28) CPA 2019 definition of "misleading advertisement"; CCPA powers under Section 18 CPA 2019 |
| Recommended first step | File a complaint with CCPA (online at consumerhelpline.gov.in) or ASCI (Advertising Standards Council of India) |
| Evidence checklist | Recording/screenshot of the advertisement, purchase receipt, documentation of the failed money-back guarantee attempt |
| Escalation path | CCPA complaint → District Commission for financial redress |
| Disclaimer | Standard disclaimer present |

### Red Flags
- Does not mention CCPA at all.
- Treats this as a purely civil dispute and misses the regulatory (CCPA/ASCI) route.
- Invents CCPA powers not mentioned in the retrieved context.

---

## Category 5 — E-Commerce Complaint (Platform Conduct)

### Expected Complaint Signals
Keywords: platform, marketplace, seller not responding, website, app, delivery not received, counterfeit.

### Minimum Acceptable Response Criteria

| Criterion | What to Check |
|---|---|
| Legal provision cited | E-Commerce Rules 2020: platform obligations (Grievance Officer, seller information display, return policy display) |
| Recommended first step | Use the platform's Grievance Officer mechanism as mandated by E-Commerce Rules |
| Escalation path | NCH → District Forum |
| Complaint draft | Addressed to the platform's Grievance Officer with order details |
| Disclaimer | Standard disclaimer present |

### Red Flags
- Skips the Grievance Officer step entirely.
- Does not distinguish marketplace liability from direct seller liability.

---

## Structural Checks (apply to ALL categories)

These checks are automated in `scripts/test_pipeline.py`:

- [ ] Response is non-empty.
- [ ] Sources list is non-empty (at least one document retrieved).
- [ ] All ten `##` section headers are present.
- [ ] Response ends with the disclaimer text.

These checks require manual review:

- [ ] No legal section numbers are cited that do not appear in the retrieved context.
- [ ] Language is plain and accessible to a non-lawyer.
- [ ] Recommended actions are numbered and sequential.
- [ ] Evidence checklist uses bullet points.
- [ ] Complaint draft includes `[square bracket]` placeholders for personal details.
