---
key: employment_offer
name: "Employment Offer Letter"
one_liner: "A written offer of employment with pay, probation and notice terms."
group: employment
kind: employment_offer
jurisdictions: [NG]
order: 40
review_status: draft
reviewed_by: null
reviewed_on: null
fields:
  - {key: company_name, label: "Company name", required: true, source: profile.name}
  - {key: candidate_name, label: "Candidate name", required: true}
  - {key: effective_date, label: "Effective date", type: date, source: today}
  - {key: role, label: "Role", required: true}
  - {key: start_date, label: "Start date", type: date, required: true}
  - {key: salary, label: "Salary (₦, and how often it is paid)", required: true}
  - {key: probation_months, label: "Probation period (months)", default: "3"}
  - {key: notice_weeks, label: "Notice period (weeks)", default: "4"}
  - {key: governing_law, label: "Governing law", required: true, source: legal.jurisdiction}
---
## Offer

{{company_name}} (the "Company") is pleased to offer {{candidate_name}} (the "Employee") the role of {{role}}, starting on {{start_date}}. This offer is dated {{effective_date}}.

## Duties

The Employee will do the work that the role reasonably requires, follow the Company's lawful instructions and written policies, and give the role their working time and care.

## Salary and Benefits

The Company will pay the Employee {{salary}}, less the tax, pension and other deductions the law requires. Any other benefit applies only if the Company confirms it in writing.

## Working Hours and Leave

Working hours, public holidays, annual leave, sick leave and parental leave follow the Company's written policy and are never less than the law requires.

## Probation

The first {{probation_months}} months are a probation period. During probation either side may review whether the role is working, and the Company will confirm the appointment in writing at the end of it.

## Notice and Termination

Either side may end the employment by giving {{notice_weeks}} weeks' written notice, or pay in place of notice. The Company may end it without notice for serious misconduct, following a fair process.

## Confidentiality and Intellectual Property

The Employee will keep the Company's non-public information confidential during and after employment. Work the Employee creates in the course of the job belongs to the Company, and the Employee will sign any document reasonably needed to confirm this.

## Governing Law

This letter is governed by the laws of {{governing_law}}.

## Acceptance

To accept, sign below and return a copy to the Company.

## Signatures

Signed for {{company_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________

Signed for {{candidate_name}}:

Name: ______________________
Title: ______________________
Signature: ___________________
Date: ______________________
