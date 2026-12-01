# Sample Banking Policies

These fictional policies are test data, not authoritative banking advice.

| Document | Version | Description |
| --- | --- | --- |
| [POL-KYC-001](POL-KYC-001.md) | 2.4 | Identity verification and KYC updates |
| [POL-LIM-002](POL-LIM-002.md) | 1.9 | Daily transaction limits and exceptions |
| [POL-CMP-003](POL-CMP-003.md) | 3.1 | Payment transaction complaints |

Policy files contain YAML frontmatter with `doc_id`, `title`, `version`,
`effective_date`, and `owner`, followed by sections headed `# § <number>`.
Each section is indexed in full. This README is not indexed.

The corpus and example queries are in English. The lexical retriever does not
translate queries; it also supports simple Polish inflection normalization
when searching Polish documents.
