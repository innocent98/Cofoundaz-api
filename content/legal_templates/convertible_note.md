---
key: convertible_note
name: "Convertible Note"
one_liner: "A short loan that converts into shares at the next priced round."
group: fundraising
kind: convertible_note
jurisdictions: [GENERAL]
order: 70
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: company_name, label: "Company name", required: true, source: profile.name}
  - {key: investor_name, label: "Investor name", required: true}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: principal, label: "Principal (with currency)", required: true}
  - {key: interest_rate, label: "Yearly interest rate (%)", required: true}
  - {key: maturity_months, label: "Maturity (months)", default: "24"}
  - {key: valuation_cap, label: "Valuation cap (with currency)", required: true}
  - {key: discount_rate, label: "Discount", default: "none"}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Parties and Loan

On {{effective_date}}, {{investor_name}} (the "Investor") lends {{principal}} (the "Principal") to {{company_name}} (the "Company") on the terms below.

## Interest

Simple interest of {{interest_rate}} percent a year builds up on the Principal from the date the money is received until it is repaid or converted. It is not compounded.

## Maturity

This note matures {{maturity_months}} months after the date above. If it has not converted by then, the Investor may ask for the Principal and interest to be repaid, or both parties may agree in writing to extend it.

## Conversion

If the Company sells shares at a fixed price in a financing round led by new investors, the Principal and interest convert into shares of the same type sold in that round. The conversion price is the lower of the round price reduced by any discount and the price implied by the valuation cap. Valuation cap: {{valuation_cap}}. Discount: {{discount_rate}}.

## Change of Control

If the Company is sold or merged before this note converts or is repaid, the Investor can choose to be repaid the Principal and interest, or to convert at the price implied by the valuation cap.

## Repayment and Default

If the Company becomes insolvent or winds up, or breaks a material term of this note and does not put it right within 30 days of written notice, the Principal and interest become due at once.

## Representations

The Company confirms that it is validly organised, that it has the authority to enter this note, and that doing so does not break any other agreement it is party to. The Investor confirms that it is investing for its own account and understands that the investment is risky and may be lost in full.

## Governing Law

This note is governed by the laws of {{governing_law}}.

## Signatures

Signed for {{company_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________

Signed for {{investor_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________
