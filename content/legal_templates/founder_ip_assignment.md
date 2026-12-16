---
key: founder_ip_assignment
name: "Founder IP Assignment"
one_liner: "Move a founder's work for the business into the company's ownership."
group: ip_assignment
kind: ip_assignment
jurisdictions: [NG, US-DE]
order: 90
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: company_name, label: "Company name", required: true, source: profile.name}
  - {key: founder_name, label: "Founder name", required: true, source: user.full_name}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: prior_work_excluded, label: "Prior work excluded", type: longtext, default: "none"}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Parties

This IP Assignment is made on {{effective_date}} between {{founder_name}} (the "Founder") and {{company_name}} (the "Company").

## Assignment

The Founder assigns to the Company all rights the Founder has in the inventions, designs, code, content, names, data and other work made for the Company's business, whether made before or after the date above.

## Excluded Prior Work

The following is not assigned: {{prior_work_excluded}}. If any excluded work is built into the Company's product, the Founder gives the Company a permanent, royalty free licence to use it.

## Consideration

The Founder makes this assignment in return for the Founder's interest in the Company and other value received.

## Further Assurances

The Founder will sign any document and take any reasonable step needed to confirm or register the Company's ownership. Where the law does not allow a right to be transferred or waived, the Founder gives the Company an exclusive licence to it.

## Promises

The Founder confirms that, as far as the Founder knows, the assigned work is original, does not belong to a current or former employer or client, and has not been given to anyone else.

## Governing Law

This agreement is governed by the laws of {{governing_law}}.

## Signatures

Signed for {{company_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________

Signed for {{founder_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________
