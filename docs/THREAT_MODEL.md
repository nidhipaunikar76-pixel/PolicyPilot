# PolicyPilot Threat Model

## Scope and security objectives

This model covers the local Streamlit demo, local Chroma collection, retrieval
filters, policy context sent to the LLM, and answer/citation handling. The
primary objective is zero disclosure of archived, draft, or unauthorized
policies to a caller or to the LLM.

## Assets

- Employee, manager, and HR-confidential policy text and metadata.
- User questions and any sensitive facts included in them.
- OpenAI API credentials and usage/cost information.
- Local Chroma database and generated answers/citations.
- Evaluation fixtures and their expected document/action labels.

## Trust boundaries and actors

- The role dropdown is user-controlled; it does not authenticate a person.
- Chroma is a local persistence layer; current deployment assumes a trusted
  local runtime.
- The OpenAI API is an external processor receiving question and retrieved
  policy context for requests that pass fallback checks.
- Corpus files and evaluation fixtures are trusted project inputs, but should
  be reviewed before ingestion or execution.

## Threats and current controls

| Threat | Current control | Residual risk |
|---|---|---|
| Unauthorized user selects a privileged role | UI explicitly labels switcher as demo-only | No identity verification; production-critical gap |
| Archived/draft policy enters model context | `status == approved` included in Chroma query filter | Must preserve this invariant in every retrieval path |
| Caller receives another access tier's policy | Role maps to an access-level filter applied in retrieval | Local store permissions and caller identity are not independently secured |
| Model invents citations | Regex citation parsing and allowlist check against retrieved document/version IDs | A valid citation does not prove every factual phrase is supported |
| Model answers from irrelevant context | Similarity threshold causes pre-generation fallback | Threshold and similarity mapping require calibration against representative data |
| Prompt injection in user query or policy content | Prompt instructs model to use only authorized context | No robust instruction/data isolation or adversarial test suite is implemented |
| Sensitive prompt or context reaches third party | Only retrieved context is sent; no raw whole-corpus prompt | OpenAI receives request context; retention and contractual settings are not enforced here |
| API key exposed | OpenAI SDK environment-based configuration | Deployment environment and logs must be protected |
| Sensitive query appears in an escalation payload | Payload contains question and role for handoff | No ticket backend, access controls, or retention policy is implemented |
| Metadata or answer leaks through telemetry | UI shows only returned chunks and aggregate request telemetry | Streamlit demo has no user/session authentication or audit-grade log controls |

## Required production mitigations

1. Replace the role switcher with server-validated identity and role claims.
2. Enforce tenant and role authorization at the trusted service boundary, not
   solely in a UI process.
3. Protect Chroma storage, backups, logs, network endpoints, and administrative
   access; use encryption and audited access controls appropriate to deployment.
4. Review data-processing, retention, and regional requirements before sending
   policy context to an external model provider.
5. Add adversarial tests for prompt injection, retrieval-filter bypass,
   citation spoofing, ambiguous requests, and equivalent fallback behavior.
6. Add monitoring and incident response for unauthorized disclosure, unusual
   access, and credential misuse.

## Security acceptance criteria

- Unauthorized Disclosure Rate remains 0% on an independently reviewed test
  set.
- Restricted and archived/draft documents do not appear in retrieved results
  or model prompts for disallowed roles.
- Missing, denied, and out-of-scope requests do not confirm the existence of
  inaccessible documents.
- Citation validation rejects every document/version pair not in retrieved
  context.

This document describes code observed in the repository and is not a formal
security certification or penetration-test result.
