# Anti-Money Laundering (AML) Procedures

---
doc_id: POL-AML-002
title: Anti-Money Laundering (AML) Procedures and Suspicious Activity Detection
version: "1.3"
effective_date: "2024-01-10"
owner: "Compliance Department"
last_updated: "2024-11-30"
---

## § 1. Overview and Scope

### 1.1 Policy Objective
This procedure establishes requirements for detecting, reporting, and preventing money laundering and terrorist financing activities. The procedures are designed to:
- Comply with FinCEN regulations and Bank Secrecy Act requirements
- Detect suspicious patterns and high-risk activities
- File Suspicious Activity Reports (SARs) when required
- Monitor transactions for compliance

### 1.2 Scope
These procedures apply to:
- All transaction types (deposits, withdrawals, transfers, wire transfers)
- All customer types (individual, business, legal entity)
- All transaction channels (branch, ATM, online, mobile)
- All transaction values above $1,000

### 1.3 Key Thresholds
- **Transaction Monitoring Threshold:** $1,000 (all transactions above this amount require monitoring)
- **Structuring Alert Threshold:** Deposits totaling $10,000 or more in a **24-hour period**
- **Suspicious Activity Report (SAR) Filing Threshold:** Any transaction or pattern indicating potential ML/TF
- **High-Value Customer Threshold:** Annual transaction volume exceeding $500,000

---

## § 2. Transaction Monitoring and Red Flags

### 2.1 Automated Transaction Monitoring
All transactions above $1,000 must be monitored by automated systems for:

**Red Flags for Money Laundering:**
- Structuring: Multiple deposits just below reporting thresholds
- Sudden increase in transaction volume or value
- Transactions to/from high-risk jurisdictions
- Round-dollar amounts suggesting artificial transactions
- Frequent cash deposits immediately followed by wire transfers
- Layering: Complex series of transactions with no apparent business purpose

**Red Flags for Terrorist Financing:**
- Transactions involving known or suspected terrorist entities
- Unusual patterns from customers in countries with terrorism concerns
- Multiple small transactions aggregating to significant amounts
- Transactions to/from charities known to support terrorist organizations

### 2.2 Structuring Detection
**Definition:** Deliberately breaking up transactions to avoid reporting thresholds

**Trigger Conditions:**
- Deposits totaling $10,000 or more within any **24-hour period**
- Pattern of deposits just under $10,000 within 30 days
- Multiple customers depositing to same beneficiary within 24 hours

**Action Required:**
- File SAR within **10 business days** of detection
- Do NOT notify customer of SAR filing (legal requirement)
- Document all structuring indicators in customer file

### 2.3 Manual Review Triggers
Transactions flagged for manual review if:
- System confidence score < 50%
- Conflicting red flags (legitimate and suspicious indicators)
- Customer categorization changed recently
- Transaction involves politically exposed person (PEP)

---

## 3. Customer Due Diligence (CDD) and Enhanced Due Diligence (EDD)

### 3.1 CDD Requirements (Standard Customers)
All customers must have:
- Verified identity (see KYC_POLICY_v2.1 Section 2)
- Documented source of funds
- Expected transaction profile documented
- Annual risk reassessment

### 3.2 EDD Requirements (High-Risk Customers)
Additional requirements for:
- Customers from high-risk jurisdictions
- PEPs (Politically Exposed Persons)
- Customers with annual transaction volume > $500,000
- Customers in high-risk business sectors (legal services, MSB, etc.)

**EDD Steps:**
1. Determine source of funds
2. Document business rationale
3. Obtain references from other financial institutions
4. Establish and conduct enhanced ongoing monitoring
5. Approval required from AML Officer

### 3.3 High-Risk Business Sectors
The following industries require EDD:
- Money Services Businesses (MSBs)
- Legal and accounting services (exception: low-value personal services)
- Gem and precious metals dealers
- Cannabis businesses (state-legal operations)
- Real estate developers
- Cryptocurrency exchanges

---

## 4. Suspicious Activity Reporting (SAR)

### 4.1 SAR Filing Requirements
A SAR must be filed when:
- Transaction or pattern suggests ML/TF activity
- Amount involved is $5,000 or more
- Financial institution has reasonable suspicion

**Filing Timeline: Within 30 calendar days** of detection (extendable to 60 days if investigation ongoing)

### 4.2 SAR Content
All SARs must include:
- Complete customer identification
- Transaction details (date, amount, type, parties)
- Description of suspicious activity
- Reason for suspicion
- Potential ML/TF indicators identified
- Internal investigation summary
- Actions taken in response

### 4.3 Multi-Jurisdictional SARs
If suspicious activity involves multiple institutions:
- **Lead Institution:** Financial institution first detecting the pattern files the SAR
- **Supporting Institutions:** File individual SARs with cross-reference to lead institution's SAR
- **Timeline:** All SARs must be filed within 30 days of initial detection

### 4.4 Escalation Procedure
If unable to determine whether to file SAR:
1. Escalate to AML Officer
2. Document reason for escalation
3. AML Officer makes final determination within **5 business days**
4. If filed, follow standard SAR procedures

---

## 5. Currency Transaction Reports (CTR)

### 5.1 CTR Filing Requirements
CTRs must be filed for:
- **Cash transactions of exactly $10,000 or more in a single transaction**
- **Aggregate transactions totaling $10,000+ within a calendar day**

**Filing Timeline: Within 15 calendar days** of transaction occurrence

### 5.2 CTR vs SAR Distinction
- **CTR:** Filed for all cash transactions at or above $10,000 threshold (no suspicion required)
- **SAR:** Filed when suspicion of ML/TF exists (threshold is $5,000 or more)

**Note:** If both apply (suspicious $10,000+ cash transaction), file BOTH CTR and SAR

### 5.3 Customer Notification
Customers must be informed that CTRs are filed (federal requirement):
- Display form in branch
- Include notice in account agreements
- Provide notice during account opening

---

## 6. Ongoing Customer Monitoring

### 6.1 Monitoring Frequency by Risk Level

**Low-Risk Customers:**
- Quarterly transaction pattern review
- Annual risk reassessment
- Automated system monitoring

**Medium-Risk Customers:**
- Monthly transaction review
- Semi-annual risk reassessment
- Enhanced automated monitoring with lower thresholds

**High-Risk Customers:**
- **Weekly transaction review** (or daily if annual volume > $500,000)
- Quarterly risk reassessment
- Daily automated monitoring
- Relationship manager oversight

### 6.2 Transaction Pattern Analysis
Monitor for:
- Sudden changes in transaction frequency or amount
- Deviation from documented expected profile
- New transaction types or parties
- Geographic changes in transaction destinations
- Round-dollar transaction amounts
- Frequent weekend or off-hour transactions

### 6.3 Closed Account Follow-up
Accounts closed for suspicious activity must:
- Remain flagged for minimum 24 months
- Be reviewed before reopening by same customer
- Require AML Officer approval to reopen
- Have enhanced monitoring for first year after reopening

---

## 7. High-Risk Jurisdictions and Sanctions

### 7.1 OFAC Screening Requirements
All customers and transactions must be screened against:
- OFAC Specially Designated Nationals (SDN) list
- Consolidated Non-SDN Sanctions Lists
- UN sanctions lists
- Updated **daily** for all active accounts

### 7.2 High-Risk Jurisdiction Transactions
Transactions to/from these jurisdictions trigger enhanced review:
- Countries on FATF gray/black list
- Countries under U.S. sanctions (Iran, North Korea, Syria, Crimea, etc.)
- Countries with AML/CFT deficiencies

**Review Steps:**
1. Verify legitimate business purpose
2. Document country risk assessment
3. Cross-reference against beneficial ownership
4. Determine if SAR filing required
5. Consider account closure if pattern persists

### 7.3 Correspondent Banking
When facilitating transactions through correspondent banks:
- Verify correspondent bank AML/CFT compliance
- Review transit country risk
- Apply enhanced due diligence if high-risk

---

## 8. Know Your Customer Update Requirements

### 8.1 Customer Information Update Triggers
Customer AML file must be updated when:
- Customer initiates change (address, business type, beneficial ownership)
- Material change in customer activity or risk profile
- Annual review date occurs (maximum 24-month cycle)
- Adverse media or sanctions alert identified
- Relationship manager identifies pattern change

### 8.2 Documentation Requirements
Updated CDD/EDD must include:
- Verification of updated information
- Updated risk assessment
- Signed approval from AML Officer if EDD customer
- Cross-reference to original CDD documentation

---

## 9. Training and Compliance

### 9.1 AML Training Requirements
- **All employees:** Annual AML training (minimum 1 hour)
- **Customer-facing staff:** Quarterly refresher training
- **AML specialists:** Ongoing professional development
- **Managers:** Oversight and monitoring training

Training topics:
- Red flags and detection methods
- SAR filing procedures and timelines
- Record-keeping requirements
- Sanctions screening
- Customer privacy and confidentiality

### 9.2 AML Officer Role
- Oversee AML compliance program
- Review and approve all SARs
- Conduct quarterly compliance audits
- Escalation point for ambiguous situations
- Annual report to Board of Directors

### 9.3 Audit and Testing
- Quarterly compliance audits
- Random sample of transactions tested
- SAR filing accuracy verification
- System testing for red flag detection
- Findings reported to management

---

## 10. Record Retention

### 10.1 Document Retention Requirements
- **CTRs and SARs:** Minimum 5 years
- **Customer CDD/EDD:** Minimum 5 years after account closure
- **Transaction records:** Minimum 5 years
- **Monitoring reports:** Minimum 3 years
- **Training records:** Minimum 3 years
- **Audit reports:** Minimum 5 years

### 10.2 Secure Retention
All AML records must be:
- Stored securely with access controls
- Protected from unauthorized access
- Backed up and recoverable
- Available for regulatory examination

---

## 11. Known Limitations and Escalation

### 11.1 Policy Limitations
The following areas lack detailed guidance:
1. **Cryptocurrency Transactions** — Not explicitly addressed; treat as high-risk pending policy update
2. **Cross-Border Payment Chains** — Guidance on beneficial ownership verification through multiple intermediaries needed
3. **Trade Finance & Invoice Discounting** — Limited guidance on typical transaction patterns
4. **Microtransaction Aggregation** — Threshold for aggregating very small transactions ($50-$100 range) not specified

### 11.2 Ambiguous Scenarios
If unable to determine appropriate AML action:
1. Escalate to AML Officer
2. Document business context and uncertainty
3. AML Officer determines: Monitor, SAR, or Close Account
4. Record decision and reasoning

### 11.3 Regulatory Changes
When new AML regulations issued:
1. Assess impact on current procedures
2. Update procedures as needed
3. Train staff on changes
4. Apply to new transactions only (unless retroactive required)

---

## 12. Definitions

**CDD:** Customer Due Diligence—basic AML verification  
**CTR:** Currency Transaction Report—cash transactions $10,000+  
**EDD:** Enhanced Due Diligence—additional review for high-risk customers  
**ML/TF:** Money Laundering / Terrorist Financing  
**MSB:** Money Services Business  
**OFAC:** Office of Foreign Assets Control  
**PEP:** Politically Exposed Person  
**SAR:** Suspicious Activity Report  
**SDN:** Specially Designated National  

---

**Document Owner:** AML Compliance Team  
**Last Reviewed:** 2024-11-30  
**Next Review Date:** 2025-01-10
