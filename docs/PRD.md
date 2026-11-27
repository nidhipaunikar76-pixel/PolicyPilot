# PolicyPilot Product Requirements

## Summary

PolicyPilot is a Streamlit demonstration of a permission-aware assistant that
answers company-policy questions from a local Markdown corpus. It provides
role-specific retrieval, grounded responses with traceable citations, safe
fallbacks, and visible retrieval and generation telemetry.

## Users and use cases

- Employees ask questions about approved employee policies.
- Managers can also retrieve approved manager-level policies.
- `hr_ops` and `admin` can retrieve approved `hr_confidential` policies in
  addition to employee and manager policies.
- A user can compare dense Config A with hybrid Config B.
- A user can open source cards to inspect the retrieved document metadata and
  source text.

The role selector is a demo control, not proof of identity. The current UI must
not be represented as production authorization.

## Functional requirements

1. Provide role choices `employee`, `manager`, `hr_ops`, and `admin`.
2. Provide Config A (dense vector retrieval, top 3) and Config B (dense plus
   BM25 with Reciprocal Rank Fusion, top 5).
3. Apply access-level and `status == "approved"` filters within retrieval
   before any policy content reaches generation.
4. Return a neutral fallback and escalation payload when retrieval is empty or
   below the similarity threshold.
5. Require inline `[doc_id:version]` citations and reject citations that do not
   match the retrieved context.
6. Show clickable/expandable source metadata cards and telemetry for end-to-end
   latency, token usage, estimated cost, retrieved chunks, and the applied RBAC
   filter.

## Corpus and schemas

Policy Markdown frontmatter is validated into `DocumentMetadata`, with
`doc_id`, `title`, `version`, `status`, `effective_date`, `supersedes`, `owner`,
`access_level`, and `department`. `QueryRequest` contains the question and one
of the supported user roles. `PolicyResponse` carries answer/citation/fallback
fields, optional escalation payload, token counts, latency, and estimated USD
cost.

The corpus currently has 25 policy documents and the local Chroma collection
is populated by `src/ingest.py`. The collection uses the default Chroma
embedding function unless configured otherwise.

## Evaluation

`data/eval/dev_set.jsonl` and `data/eval/held_out_test.jsonl` each contain 30
rows balanced across six categories (five per category):

- `answerable`
- `multi-document`
- `outdated-version-trap`
- `unauthorised-role-request`
- `ambiguous`
- `unsupported-out-of-scope`

Each row contains `query`, `user_role`, `category`, `expected_doc_ids`,
`expected_action` (`answer`, `refuse`, or `clarify`), and `rubric`. Development
iteration uses the dev file only. The held-out file is reserved for a separately
controlled final assessment and must not be used for prompt tuning.

`src/evaluate.py` reports Retrieval Recall@K, Unauthorised Disclosure Rate,
Grounding Precision, Fallback Accuracy, P95 Latency, and Cost per Successful
Task. Recall is measured over expected document IDs for answerable examples;
fallback accuracy is action accuracy on refuse/clarify examples. It currently
uses the default generation model when run without an injected test double.

## Success measures

- Unauthorized document disclosure rate: 0%.
- Every returned factual claim has a citation verified against retrieved
  context.
- Retrieval recall, grounding precision, safe fallback/action accuracy, P95
  latency, and cost per successful task are tracked for both configurations.
- The UI displays the applied retrieval role filter alongside the response.

## Out of scope

Production identity federation, policy authoring/approval workflows, automatic
ticket submission to a service desk, legal interpretation, and use as a
replacement for official HR or legal advice are not implemented.
