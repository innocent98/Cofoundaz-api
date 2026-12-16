---
key: safe
name: "SAFE (Simple Agreement for Future Equity)"
one_liner: "A plain-language SAFE-style agreement for an early investment."
group: fundraising
kind: safe
jurisdictions: [GENERAL]
order: 60
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: company_name, label: "Company name", required: true, source: profile.name}
  - {key: investor_name, label: "Investor name", required: true}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: purchase_amount, label: "Purchase amount (with currency)", required: true}
  - {key: valuation_cap, label: "Valuation cap (with currency)", required: true}
  - {key: discount_rate, label: "Discount", default: "none"}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Parties and Investment

On {{effective_date}}, {{investor_name}} (the "Investor") pays {{purchase_amount}} (the "Purchase Amount") to {{company_name}} (the "Company"). In return the Company grants the Investor the right to receive shares of the Company's capital stock on the terms below.

## Equity Financing

If the Company sells shares at a fixed price in a financing round led by new investors, this SAFE converts into shares of the same type sold in that round. The number of shares is the Purchase Amount divided by the conversion price, which is the lower of the round price and the price implied by the valuation cap below, reduced by any discount.

## Valuation Cap and Discount

Valuation cap: {{valuation_cap}}. Discount: {{discount_rate}}. The cap and the discount are alternatives; the Investor receives whichever gives the lower conversion price.

## Liquidity Event

If the Company is sold or merged before this SAFE converts, the Investor can choose to receive either the Purchase Amount back or the shares it would have converted into, as determined by the valuation cap, whichever is greater.

## Dissolution

If the Company winds up before this SAFE converts, the Investor is paid the Purchase Amount out of the Company's remaining assets after creditors are paid and before holders of common stock.

## Representations

The Company confirms that it is validly organised, that it has the authority to enter this agreement, and that doing so does not break any other agreement it is party to. The Investor confirms that it is investing for its own account and understands that the investment is risky and may be lost in full.

## No Shareholder Rights

This SAFE is not a share. Until it converts, the Investor has no voting rights and no right to dividends or to information beyond what the law requires.

## Termination

This agreement ends when this SAFE converts to shares, when the Investor is paid under the Liquidity Event or Dissolution terms, or when both parties agree in writing.

## Governing Law

This agreement is governed by the laws of {{governing_law}}.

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
