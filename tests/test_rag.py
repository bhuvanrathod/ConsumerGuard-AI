"""
Retrieval, citation locations and prompt grounding.

These use the real embedding model and a copy of the real knowledge base, but no
Gemini calls. Response wording is checked by scripts/evaluate_live.py.
"""

from datetime import date

import pytest

from app import citations, pipeline, prompt_builder, retriever
from tests.cases import CPA, RAG_CASES


@pytest.mark.parametrize("case", RAG_CASES, ids=[c["id"] for c in RAG_CASES])
def test_retrieval_finds_an_expected_document(case):
    chunks = retriever.retrieve(case["complaint"], k=5)
    assert len(chunks) == 5
    assert {c["source"] for c in chunks} & set(case["expected"])
    assert min(c["distance"] for c in chunks) <= citations.WEAK_DISTANCE


@pytest.mark.parametrize("case", RAG_CASES, ids=[c["id"] for c in RAG_CASES])
def test_followup_retrieval_mixes_question_and_complaint(case):
    merged = pipeline._retrieve_for_followup(case["complaint"], case["followup"], 5)
    texts = [c["text"] for c in merged]
    assert len(texts) == 5 == len(set(texts))
    assert retriever.retrieve(case["followup"], k=1)[0]["text"] in texts


def test_unrelated_text_is_far_from_the_knowledge_base():
    chunks = retriever.retrieve("How do I solve a quadratic equation?", k=5)
    assert min(c["distance"] for c in chunks) > citations.WEAK_DISTANCE


def test_documents_not_yet_in_force_are_excluded():
    assert retriever._is_in_force({"effective_date": "2020-01-01"})
    assert not retriever._is_in_force({"effective_date": "2999-01-01"})
    for chunk in retriever.retrieve("e-commerce amendment rules 2026", k=10):
        assert not chunk["effective_date"] or date.fromisoformat(chunk["effective_date"]) <= date.today()


def _passage(filename, phrase):
    stored = retriever._get_collection().get(where={"source": filename})["documents"]
    return next(t for t in stored if phrase in " ".join(t.split()))


@pytest.mark.parametrize("phrase,page,section", [
    ("unless it is filed within two years", 28, "69"),
    ('"consumer rights" includes', 3, "2"),
])
def test_known_provisions_get_correct_page_and_section(phrase, page, section):
    location = citations.locate(CPA, _passage(CPA, phrase))
    assert location["page"] == page
    assert location["section_label"] == "Section"
    bounds = [int(x) for x in location["section"].split("–")]
    assert bounds[0] <= int(section) <= bounds[-1]


@pytest.mark.parametrize("filename,label,last", [
    (CPA, "Section", 107),
    ("ecommerce_rules_2020.pdf", "Rule", 8),
    ("consumer_protection_jurisdiction_rules_2021.pdf", "Rule", 5),
    ("commission_procedure_regulations_2020.pdf", "Regulation", 26),
    ("ccpa_misleading_ads_guidelines_2022.pdf", "Paragraph", 15),
])
def test_heading_runs_cover_each_document(filename, label, last):
    _, _, headings, found_label = citations._index(filename)
    assert found_label == label
    assert [number for _, number in headings] == list(range(1, last + 1))


def test_no_location_is_invented():
    assert citations.locate(CPA, "text that is not in the document") == {
        "page": None, "section": None, "section_label": None,
    }
    assert citations.locate("missing.pdf", "anything")["page"] is None
    assert citations.locate("ecommerce_rules_2021_amendment.pdf", "RULES")["section"] is None
    assert citations.locate("../../.env", "GEMINI")["page"] is None


def test_citation_check_accepts_supported_references():
    evidence = ['(47) "unfair trade practice" means', "as provided in section 35 of the Act"]
    sections = [("Section", "2"), ("Rule", "4–5"), ("Section", "67–69")]
    answer = "Section 2(47), Section 35, Rule 4(5) of the Rules, 2020 and Section 69."
    evidence.append("(5) Every entity shall")
    assert citations.unverified_references(answer, evidence, sections) == []


def test_citation_check_flags_unsupported_references():
    missing = citations.unverified_references(
        "See Section 999, Rule 69 and Section 2(99).",
        ["plain text"], [("Section", "2"), ("Section", "69")],
    )
    assert missing == ["Section 999", "Rule 69", "Section 2(99)"]


@pytest.mark.parametrize("message,retryable", [
    ("503 UNAVAILABLE", True),
    ("429 RESOURCE_EXHAUSTED GenerateRequestsPerMinute", True),
    ("429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel-FreeTier", False),
    ("404 NOT_FOUND", False),
])
def test_only_temporary_ai_errors_are_retried(message, retryable):
    from app import llm

    assert llm._is_retryable(Exception(message)) is retryable


def test_prompt_requires_grounding_and_all_sections():
    chunks = pipeline._retrieve(RAG_CASES[0]["complaint"], 3)
    prompt = prompt_builder.build_prompt(RAG_CASES[0]["complaint"], chunks)
    for heading in (
        "Complaint Category", "Summary of Your Situation", "Applicable Consumer Rights",
        "Relevant Legal Provisions", "Possible Violations", "Recommended Actions",
        "Where to File a Complaint", "Important Disclaimer",
    ):
        assert f"## {heading}" in prompt
    for chunk in chunks:
        assert chunk["text"].strip() in prompt
    assert "PDF page: " in prompt and "[Source N]" in prompt
    assert "Never state that a violation is conclusively established" in prompt
