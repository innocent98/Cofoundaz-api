---
key: services_agreement
name: "Simple Services Agreement"
one_liner: "Scope, fee and liability for a service one business provides to another."
group: commercial
kind: services_agreement
jurisdictions: [NG, US-DE]
order: 80
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: provider_name, label: "Service provider", required: true, source: profile.name}
  - {key: client_name, label: "Client", required: true}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: services, label: "Services", type: longtext, required: true}
  - {key: fee, label: "Fee (amount and currency)", required: true}
  - {key: payment_terms, label: "Payment terms", default: "within 30 days of receiving an invoice"}
  - {key: term, label: "Term (for example 6 months)", required: true}
  - {key: liability_cap, label: "Liability cap", default: "the fees paid in the 12 months before the claim"}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Parties

This Services Agreement is made on {{effective_date}} between {{provider_name}} (the "Provider") and {{client_name}} (the "Client").

## Services

The Provider will supply the following services with reasonable skill and care: {{services}}. A change to the services needs the written agreement of both parties.

## Fees and Payment

The Client will pay {{fee}}. The Provider will invoice the Client and the Client will pay {{payment_terms}}. Each party pays its own taxes.

## Term and Termination

This agreement starts on the effective date and lasts for {{term}}. Either party may end it with 30 days' written notice, or at once if the other breaks a material term and does not put it right within 14 days of written notice. The Client will pay for services performed up to the end date.

## Intellectual Property

Once paid for, the work made specifically for the Client under this agreement belongs to the Client. The Provider keeps what it owned before and its general tools and know-how, and gives the Client a licence to use any of these that are built into the work.

## Confidentiality

Each party will keep the other's non-public information confidential and use it only for this agreement. This duty continues after the agreement ends.

## Liability

Neither party is liable for indirect or consequential losses. Each party's total liability under this agreement is limited to {{liability_cap}}, except for breach of confidentiality, fraud or anything the law does not allow to be limited.

## Governing Law

This agreement is governed by the laws of {{governing_law}}, and its courts have jurisdiction over any dispute.

## Signatures

Signed for {{provider_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________

Signed for {{client_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________
