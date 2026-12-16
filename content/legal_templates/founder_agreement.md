---
key: founder_agreement
name: "Founder Agreement"
one_liner: "Roles, equity, vesting and decision rules between two co-founders."
group: none
kind: founder_agreement
jurisdictions: [NG, US-DE]
order: 50
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: company_name, label: "Company name", required: true, source: profile.name}
  - {key: founder_one, label: "First founder", required: true, source: user.full_name}
  - {key: founder_two, label: "Second founder", required: true}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: equity_split, label: "Equity split (for example 50% / 50%)", required: true}
  - {key: vesting_years, label: "Vesting period (years)", default: "4"}
  - {key: cliff_months, label: "Cliff (months)", default: "12"}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Parties

This Founder Agreement is made on {{effective_date}} between {{founder_one}} and {{founder_two}} (the "Founders") about {{company_name}} (the "Company").

## Roles and Commitment

{{founder_one}} and {{founder_two}} will each work on the Company full time unless they agree otherwise in writing. Each Founder's role and responsibilities are set out in a schedule the Founders keep up to date together.

## Equity

The Founders will hold the Company's shares in the following split: {{equity_split}}. Any change to this split needs the written agreement of both Founders.

## Vesting

Each Founder's shares vest monthly over {{vesting_years}} years, with nothing vesting until a cliff of {{cliff_months}} months has passed. If a Founder leaves before their shares have vested, the Company may buy back the unvested shares at their original price.

## Intellectual Property

Each Founder assigns to the Company all intellectual property they create for the Company's business, now or in future, and will sign any document needed to confirm this.

## Decision Making

Day to day decisions in a Founder's own area are theirs to make. Decisions about raising money, issuing shares, selling the Company, taking on debt above an agreed limit, or changing this agreement need both Founders' consent.

## Leaving the Company

A Founder who wants to leave will give at least 60 days' written notice and help hand over their work. A Founder who is removed or leaves keeps only the shares that have vested by the date they leave.

## Confidentiality

Each Founder will keep the Company's non-public information confidential, during and after their time with the Company, and will not compete with the Company's business while they are a Founder.

## Disputes

The Founders will first try to settle any dispute by talking it through, and then by mediation, before starting court proceedings.

## Governing Law

This agreement is governed by the laws of {{governing_law}}.

## Signatures

Signed for {{founder_one}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________

Signed for {{founder_two}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________
