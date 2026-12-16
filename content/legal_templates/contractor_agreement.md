---
key: contractor_agreement
name: "Contractor Agreement"
one_liner: "An independent contractor agreement for freelancers and short engagements."
group: employment
kind: contractor_agreement
jurisdictions: [NG, US-DE]
order: 30
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: company_name, label: "Company name", required: true, source: profile.name}
  - {key: contractor_name, label: "Contractor name", required: true}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: services, label: "Services", type: longtext, required: true}
  - {key: fee, label: "Fee (amount and currency)", required: true}
  - {key: payment_terms, label: "Payment terms", default: "within 30 days of receiving an invoice"}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Parties

This Contractor Agreement is made on {{effective_date}} between {{company_name}} (the "Company") and {{contractor_name}} (the "Contractor").

## Services

The Contractor will provide the following services to the Company: {{services}}. The Contractor decides how and when the work is done, within any deadlines both parties agree in writing.

## Fees and Payment

The Company will pay the Contractor {{fee}}. The Contractor will invoice the Company and the Company will pay {{payment_terms}}. The Contractor is responsible for their own taxes and expenses unless agreed otherwise in writing.

## Independent Contractor

The Contractor is an independent contractor, not an employee, partner or agent of the Company. The Contractor has no authority to bind the Company and is not entitled to employee benefits.

## Intellectual Property

All work product created for the Company under this agreement belongs to the Company once the Contractor is paid for it. The Contractor assigns to the Company all rights in that work product and will sign any document reasonably needed to confirm this. The Contractor keeps rights in tools and know-how they owned before this agreement.

## Confidentiality

The Contractor will keep the Company's non-public information confidential and use it only to do the services. This duty continues after the agreement ends.

## Term and Termination

This agreement starts on the effective date and continues until the services are complete. Either party may end it with 14 days' written notice. The Company will pay for services performed up to the end date.

## Liability

Neither party is liable for indirect or consequential losses. The Contractor's total liability under this agreement is limited to the fees paid in the 12 months before the claim, except for breach of confidentiality or fraud.

## Governing Law

This agreement is governed by the laws of {{governing_law}}, and its courts have jurisdiction over any dispute.

## Signatures

Signed for {{company_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________

Signed for {{contractor_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________
