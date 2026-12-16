---
key: contractor_ip_assignment
name: "Contractor IP Assignment"
one_liner: "Confirm the company owns what a contractor made for it."
group: ip_assignment
kind: ip_assignment
jurisdictions: [NG, US-DE]
order: 100
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: company_name, label: "Company name", required: true, source: profile.name}
  - {key: contractor_name, label: "Contractor name", required: true}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: project, label: "Project", type: longtext, required: true}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Parties

This IP Assignment is made on {{effective_date}} between {{contractor_name}} (the "Contractor") and {{company_name}} (the "Company").

## Assignment

The Contractor assigns to the Company all rights in the work the Contractor has made or will make for this project: {{project}}. This includes inventions, designs, code, content and documentation.

## Contractor Tools

The Contractor keeps rights in tools and know-how owned before the project. If any of these are built into the work, the Contractor gives the Company a permanent, royalty free licence to use them.

## Consideration

The Contractor makes this assignment in return for the fees paid or payable for the project and other value received.

## Further Assurances

The Contractor will sign any document and take any reasonable step needed to confirm or register the Company's ownership. Where the law does not allow a right to be transferred or waived, the Contractor gives the Company an exclusive licence to it.

## Promises

The Contractor confirms that the work is original, does not knowingly infringe anyone else's rights, and that anyone who helped make it has given the Contractor the rights needed for this assignment.

## Governing Law

This agreement is governed by the laws of {{governing_law}}.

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
