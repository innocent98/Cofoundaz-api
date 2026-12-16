---
key: nda
name: "One-way NDA"
one_liner: "A one-way NDA for sharing confidential information with a partner, investor or contractor."
group: ndas
kind: nda
jurisdictions: [NG, US-DE]
order: 10
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: disclosing_party, label: "Disclosing party", required: true, source: profile.name}
  - {key: receiving_party, label: "Receiving party", required: true}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: purpose, label: "Purpose of sharing", type: longtext, required: true}
  - {key: term_years, label: "Confidentiality period (years)", default: "2"}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Parties

This Non-Disclosure Agreement is made on {{effective_date}} between {{disclosing_party}} (the "Disclosing Party") and {{receiving_party}} (the "Receiving Party").

## Purpose

The Disclosing Party will share confidential information with the Receiving Party solely for the following purpose: {{purpose}}. The Receiving Party may not use the information for any other purpose.

## Confidential Information

"Confidential Information" means any non-public information the Disclosing Party shares in any form, including business plans, financials, customer and supplier details, product designs, source code and know-how, whether or not it is marked confidential.

## Obligations of the Receiving Party

The Receiving Party will: keep the Confidential Information secret using at least the care it uses for its own confidential material; share it only with people who need to know it for the purpose above and who are bound by equivalent duties; and not copy it except as the purpose requires.

## Exclusions

These duties do not apply to information that: is or becomes public through no fault of the Receiving Party; was already known to the Receiving Party without a duty of confidence; is received lawfully from a third party; or must be disclosed by law, in which case the Receiving Party will give the Disclosing Party prompt notice where allowed.

## Term

This agreement covers information shared from the effective date. The duties of confidentiality continue for {{term_years}} years after the effective date.

## Return or Destruction

On request, the Receiving Party will promptly return or destroy all Confidential Information and confirm in writing that it has done so.

## Remedies

The Receiving Party acknowledges that a breach may cause harm that money alone cannot repair, and that the Disclosing Party may seek an injunction in addition to any other remedy.

## Governing Law

This agreement is governed by the laws of {{governing_law}}, and its courts have jurisdiction over any dispute.

## Signatures

Signed for {{disclosing_party}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________

Signed for {{receiving_party}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________
