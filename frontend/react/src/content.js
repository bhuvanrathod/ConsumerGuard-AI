/* Site text.

   Legal statements come from documents in data/raw/:
     - Consumer Protection Act, 2019: sections 2(9), 34(2), 35 and 69
     - Jurisdiction Rules, 2021: rules 3 to 5 (pecuniary limits)
     - Consumer Protection (E-Commerce) Rules, 2020: grievance officer timelines
   Update them if those documents change. */

export const CATEGORIES = [
  ["Defective product", "Goods that stop working, arrive damaged or are not as promised.",
    "I purchased a smartphone online for ₹25,000. After 10 days, it stopped working. The seller refuses to replace or repair it. What are my rights?"],
  ["Refund refused", "A return is accepted or due, but the money does not come back.",
    "I returned a pair of shoes within the return window but the online store has refused to refund my ₹4,500 for over a month. What can I do?"],
  ["Delayed delivery", "A promised date passes and the business keeps postponing.",
    "I paid ₹18,000 for furniture that was promised in two weeks. It has been two months, the seller keeps postponing delivery and will not return my money."],
  ["Warranty dispute", "A repair or replacement is denied during the warranty period.",
    "My washing machine broke down in the eighth month of a two year warranty and the service centre refuses to repair it free of charge."],
  ["Online shopping", "Problems with an online seller or marketplace.",
    "A shopping website took ₹12,000 for a camera, sent a different item and the seller details on the site turned out to be false."],
  ["Misleading advertisement", "A claim in an advertisement that the product does not meet.",
    "A hair oil advertisement guaranteed new hair growth in 30 days. I used it for 60 days with no result and the company says the claim was only aspirational."],
];

export const STEPS = [
  ["Describe the problem", "Say what you bought, when, how much you paid and how the business responded."],
  ["Review the analysis", "Read the explanation and open the legal passages behind each answer."],
  ["Ask follow-up questions", "Check refunds, replacements, documents to keep or how to escalate."],
  ["Download your draft", "Edit the complaint letter and download it as a PDF or Word file."],
];

export const RIGHTS = [
  ["Safety", "To be protected against the marketing of goods, products or services that are hazardous to life and property."],
  ["Information", "To be informed about the quality, quantity, potency, purity, standard and price, to protect against unfair trade practices."],
  ["Choice", "To be assured, wherever possible, of access to a variety of goods, products or services at competitive prices."],
  ["Being heard", "To be heard, and to be assured that consumer interests receive due consideration at appropriate forums."],
  ["Redressal", "To seek redressal against unfair trade practices, restrictive trade practices or unscrupulous exploitation."],
  ["Awareness", "To consumer awareness."],
];

export const FAQ = [
  ["Is this legal advice?",
    "No. ConsumerGuard AI gives educational information. For advice about your situation, consult a qualified consumer lawyer or the National Consumer Helpline."],
  ["Where do the answers come from?",
    "The assistant searches a set of consumer protection documents and gives the closest passages to an AI model. You can open those passages under each answer and check them."],
  ["Does it file my complaint?",
    "No. It helps you understand your options and prepare a draft. You file with the business, the National Consumer Helpline or a Consumer Commission yourself."],
  ["Who can see my conversations?",
    "Only your account. Administrators see account details and totals, not what you wrote. Your complaint text is sent to Google's Gemini API to generate answers, so leave out ID numbers and bank details."],
  ["Is there a time limit for filing?",
    "A complaint to a Consumer Commission must ordinarily be filed within two years of the cause of action (Section 69, Consumer Protection Act, 2019)."],
];

export const EVIDENCE = [
  ["Defective product or warranty", "Invoice, warranty card, photos or video of the defect, job sheets from the service centre, and your written complaints."],
  ["Refund or return refused", "Order and payment proof, the return or refund policy as shown when you bought, pickup receipt, and replies from the seller."],
  ["Online purchase or suspected fraud", "Order page and seller details, screenshots of the listing, bank or UPI transaction reference, and all chats and emails. For payment fraud also report to your bank and the police cyber crime channel promptly."],
  ["Misleading advertisement", "A copy or recording of the advertisement, where and when you saw it, proof of purchase, and notes of what actually happened."],
  ["Delayed or missing delivery", "Order confirmation with the promised date, tracking history, payment proof and your follow-up messages."],
];

export const COMMISSIONS = [
  ["Up to ₹50 lakh", "District Commission"],
  ["Above ₹50 lakh, up to ₹2 crore", "State Commission"],
  ["Above ₹2 crore", "National Commission"],
];

export const HELPLINE_URL = "https://consumerhelpline.gov.in";
export const AFFAIRS_URL = "https://consumeraffairs.gov.in";
