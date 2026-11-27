# PolicyPilot Architecture

## Runtime flow

1. `app.py` accepts a question and a demo-selected user role/configuration.
2. `QueryRequest` validates the question and role.
3. `src.retriever.build_metadata_filter()` maps the role to allowed
   `access_level` values and always includes `status == "approved"`.
4. Chroma applies the metadata predicate during its dense query. Config A
   returns at most three dense results. Config B also scores eligible approved
   chunks with BM25 and combines dense and lexical ranks using Reciprocal Rank
   Fusion, returning at most five chunks.
5. `src.generator.generate_answer()` receives only retrieved chunks. Empty
   retrieval or a top similarity below the configured threshold returns the
   neutral fallback and an escalation payload without calling the LLM.
6. Otherwise, the OpenAI chat completion receives retrieved context only.
   Returned citation IDs are checked against the IDs in that context; an
   invalid or absent citation causes a neutral fallback.
7. The UI renders the answer, verified citation labels, expandable metadata
   cards, and per-request telemetry.

## Ingestion and storage

`src/ingest.py` reads Markdown frontmatter, validates it with Pydantic, and
stores chunks in the local persistent Chroma collection `policy_chunks` under
`data/chroma/`. Config A uses 500-character chunks with 50-character overlap.
Config B chunks by Markdown section and prefixes each chunk with document ID,
title, version, and effective date. All nine YAML fields are stored as Chroma
metadata; null `supersedes` is represented as an empty string because Chroma
metadata does not accept null values.

The metadata `hnsw:space` is not set by the current ingestion routine, so
Chroma's collection default distance metric is in effect. The retriever reads
the collection metric when available and maps it to a bounded similarity
score.

## Permission model

| User role | Allowed document access levels |
|---|---|
| `employee` | `employee` |
| `manager` | `employee`, `manager` |
| `hr_ops` | `employee`, `manager`, `hr_confidential` |
| `admin` | `employee`, `manager`, `hr_confidential` |

All roles retrieve only `approved` documents. `archived` and `draft` records
are excluded by the Chroma query predicate, not removed after retrieval.
`hr_ops` and `admin` currently have the same document access set.

## Generation, citations, and telemetry

The generator uses the `gpt-4o-mini` model by default. It records prompt and
completion tokens, model-call latency, and an estimated cost using the rates
defined in `src/generator.py`. The Streamlit UI additionally measures
end-to-end retrieval-plus-generation latency. The current usage and pricing
values are estimates; they are not billing records.

## Evaluation architecture

`src/evaluate.py` reads only `data/eval/dev_set.jsonl`, runs Config A and B,
and renders a Markdown comparison table. It does not open the held-out file.
For action scoring it uses a heuristic classifier over `PolicyResponse` text;
this is an approximation, not an independent semantic grader.

## Configuration and trust boundaries

- OpenAI access uses the SDK's environment-based credentials; credentials
  must not be placed in source code.
- The Streamlit role selector is client-controlled and is not an authenticated
  identity claim. Production use requires a trusted identity provider and
  server-side authorization.
- The local Chroma collection is a local demo store, not a multi-tenant
  service with a separately verified authorization boundary.
