# Sample Banking Policy Documents

This directory contains example banking policy and procedure documents used for testing and development.

## Documents Included

### 1. KYC_Policy_v2.1.md
**Know Your Customer (KYC) Policy**
- Version: 2.1
- Effective Date: 2024-01-15
- Key Sections:
  - Identity Verification requirements
  - Customer Risk Assessment
  - Ongoing Monitoring procedures
  - Exception Handling

### 2. AML_Procedures_v1.3.md
**Anti-Money Laundering (AML) Procedures**
- Version: 1.3
- Effective Date: 2024-01-10
- Key Sections:
  - Suspicious Activity Reporting (SAR)
  - Transaction Monitoring Thresholds
  - Customer Due Diligence (CDD)
  - Enhanced Due Diligence (EDD)

### 3. Complaint_Handling_v3.0.md
**Customer Complaint Handling Procedures**
- Version: 3.0
- Effective Date: 2024-02-01
- Key Sections:
  - Complaint Reception and Registration
  - Response Timeline Requirements
  - Escalation Procedures
  - Closure and Follow-up

### 4. Credit_Limits_Policy_v1.5.md
**Credit Limit and Approval Policy**
- Version: 1.5
- Effective Date: 2024-01-20
- Key Sections:
  - Limit Setting by Customer Segment
  - Approval Workflow and Thresholds
  - Review and Adjustment Procedures
  - Risk-Based Pricing

## Document Metadata Format

Each document includes:
```yaml
doc_id: "DOCUMENT_ID_vX.Y"
title: "Document Title"
version: "X.Y"
effective_date: "YYYY-MM-DD"
sections:
  - section_id: "N.M"
    title: "Section Title"
    content: "..."
    subsections: [...]
```

## Adding New Documents

1. Create a new Markdown file with naming convention: `DocumentName_vX.Y.md`
2. Include the metadata block at the top
3. Use clear section numbering (1, 1.1, 1.1.1, etc.)
4. For each section, include:
   - Clear heading with section ID and title
   - Detailed content
   - Any exceptions or conditions

## Example Structure

```markdown
# Document Title

**doc_id:** DOCUMENT_ID_v1.0  
**Version:** 1.0  
**Effective Date:** 2024-01-01

## 1. Overview
[Content]

### 1.1 Scope
[Content]

### 1.2 Definitions
[Content]

## 2. Requirements
[Content]

### 2.1 Detailed Requirement
[Content]
```

## Testing and Ingestion

Documents in this directory are automatically indexed during ingestion:
```bash
python src/ingestion/build_index.py --source docs/policies/
```

This will:
1. Parse all Markdown files
2. Extract section metadata
3. Create semantic chunks
4. Build search indices (keyword + vector)
