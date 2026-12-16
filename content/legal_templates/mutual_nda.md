---
key: mutual_nda
name: "Mutual NDA"
one_liner: "Two-way confidentiality for partners and pilots."
group: ndas
kind: nda
jurisdictions: [NG, US-DE]
order: 20
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: party_a, label: "Your company", required: true, source: profile.name}
  - {key: party_b, label: "Other party", required: true}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: purpose, label: "Purpose of sharing", type: longtext, required: true}
  - {key: term_years, label: "Confidentiality period (years)", default: "2"}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Parties

This Mutual Non-Disclosure Agreement is made on {{effective_date}} between {{party_a}} and {{party_b}}. Each may share information with the other. The one sharing is the "Disclosing Party" and the one receiving is the "Receiving Party".

## Purpose

The parties will share confidential information solely for the following purpose: {{purpose}}. Neither party may use the other's information for any other purpose.

## Confidential Information

"Confidential Information" means any non-public information a party shares in any form, including business plans, financials, customer and supplier details, product designs, source code and know-how, whether or not it is marked confidential.

## Obligations of Each Party

Each Receiving Party will: keep the other's Confidential Information secret using at least the care it uses for its own confidential material; share it only with people who need to know it for the purpose above and who are bound by equivalent duties; and not copy it except as the purpose requires.

## Exclusions

These duties do not apply to information that: is or becomes public through no fault of the Receiving Party; was already known to the Receiving Party without a duty of confidence; is received lawfully from a third party; is developed independently without using the other's information; or must be disclosed by law, in which case the Receiving Party will give the Disclosing Party prompt notice where allowed.

## No Licence or Commitment

Nothing in this agreement gives either party a licence to the other's intellectual property, or obliges either party to enter into any further deal.

## Term

This agreement covers information shared from the effective date. The duties of confidentiality continue for {{term_years}} years after the effective date.

## Return or Destruction

On request, a party will promptly return or destroy the other's Confidential Information and confirm in writing that it has done so.

## Remedies

Each party acknowledges that a breach may cause harm that money alone cannot repair, and that the other may seek an injunction in addition to any other remedy.

## Governing Law

This agreement is governed by the laws of {{governing_law}}, and its courts have jurisdiction over any dispute.

## Signatures

Signed for {{party_a}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________

Signed for {{party_b}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________
