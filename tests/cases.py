"""
Shared complaint cases for the retrieval tests and the live evaluation.

`expected` lists documents of which at least one should be retrieved.
"""

CPA = "cpa_2019_consumer_protection_act.pdf"
ECOMMERCE = "ecommerce_rules_2020.pdf"
ADS = "ccpa_misleading_ads_guidelines_2022.pdf"

RAG_CASES = [
    {
        "id": "defective_product",
        "complaint": "I purchased a smartphone online for ₹25,000. After 10 days, it stopped working. "
                     "The seller refuses to replace or repair it. What are my rights?",
        "expected": [CPA, ECOMMERCE],
        "followup": "Can the seller refuse a replacement?",
    },
    {
        "id": "refund_refusal",
        "complaint": "I returned a jacket within the return window but the shop has refused to refund my "
                     "₹4,500 for six weeks and no longer answers my calls.",
        "expected": [CPA, ECOMMERCE],
        "followup": "What documents should I keep?",
    },
    {
        "id": "ecommerce_fraud",
        "complaint": "An online shopping website took ₹12,000 for a camera, sent an empty box with a fake "
                     "item and the seller details on the site turned out to be false.",
        "expected": [ECOMMERCE, CPA],
        "followup": "What are the duties of the online marketplace?",
    },
    {
        "id": "misleading_advertisement",
        "complaint": "A hair oil advertisement guaranteed new hair growth in 30 days. I used it for 60 days "
                     "with no result and the company says the claim was only aspirational.",
        "expected": [ADS, CPA],
        "followup": "Which authority acts against misleading advertisements?",
    },
    {
        "id": "warranty_dispute",
        "complaint": "My washing machine broke down in the eighth month of a two year warranty and the "
                     "manufacturer's service centre refuses to repair it free of charge.",
        "expected": [CPA],
        "followup": "Can I claim compensation?",
    },
    {
        "id": "delayed_delivery",
        "complaint": "I paid ₹18,000 online for furniture promised in two weeks. It has been two months, "
                     "delivery keeps being postponed and the company will not cancel and return my money.",
        "expected": [ECOMMERCE, CPA, "a1930-03.pdf"],
        "followup": "How do I approach the National Consumer Helpline?",
    },
    {
        "id": "unfair_trade_practice",
        "complaint": "A restaurant added a compulsory service charge to my bill and a shop refused to give "
                     "me a bill and printed that goods once sold will not be taken back.",
        "expected": [CPA, "guidelines-to-prevent.pdf"],
        "followup": "Is this an unfair trade practice?",
    },
]

UNSUPPORTED_QUERIES = [
    "What will the weather be like in Mumbai tomorrow?",
    "Write a poem about the monsoon and the sea.",
    "How do I solve a quadratic equation?",
]
