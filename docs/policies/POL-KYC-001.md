---
doc_id: POL-KYC-001
title: Identity Verification and KYC Data Update Procedure
version: "2.4"
effective_date: "2026-01-15"
owner: Compliance and Anti-Money Laundering Department
---

# § 1. Scope and Frequency of KYC Reviews
1.1. The Bank verifies customer identity (KYC) when establishing a relationship and periodically: every 36 months for RETAIL, 24 months for AFFLUENT, and 12 months for SME customers.
1.2. If an identity document expires in the records system, the account receives `KYC_EXPIRED` status 14 calendar days after the second notification is sent.

# § 2. Exceptions in the KYC Renewal Process
2.1. A customer temporarily abroad may submit a declaration requesting an extension of up to 30 days to update their document, provided there have been no AML alerts in the past 12 months.
2.2. Discrepancies between identity card data and the PESEL register caused by an uncompleted branch form field are not subject to manual interpretation; they require correction in the source CRM system.

# § 3. Restrictions and Escalations
3.1. For `KYC_EXPIRED` status, outgoing transactions above 5,000 PLN are suspended until identity is confirmed.
3.2. Each case involving a politically exposed person (PEP) requires approval by a senior AML analyst (HITL escalation).
