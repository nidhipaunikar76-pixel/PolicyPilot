# PolicyPilot Limitations

## Authorization and deployment

- Streamlit's role selector is client-controlled and suitable only for a
  demonstration. It does not authenticate users or prove role membership.
- `hr_ops` and `admin` currently map to the same three access levels; there is
  no separate administrative policy tier.
- The local Chroma collection is not a production multi-tenant authorization
  service. Filesystem access, backups, server exposure, and concurrent access
  need operational controls.

## Retrieval

- Config A is dense vector retrieval with a fixed top 3. Config B uses dense
  retrieval plus BM25 and Reciprocal Rank Fusion with a fixed top 5.
- Config B currently loads every role-eligible approved chunk into application
  memory to calculate BM25. This is suitable only for the small demo corpus
  and scales poorly.
- Chroma's current collection uses its default embedding function and
  distance configuration. No domain-specific embedding validation or search
  calibration is included.
- Similarity thresholds are score-dependent and require calibration; a low or
  high score is not a formal guarantee of answerability.
- Markdown section chunking is structural, not a semantic model. Fixed-size
  chunking can split a rule across boundaries.

## Generation and citations

- The generator uses a model prompt plus citation-ID regex validation. A valid
  citation proves only that the cited document/version was retrieved; it does
  not establish that each statement is entailed by that source.
- Citation parsing is regex-based and does not provide claim-to-span
  verification.
- Generation uses a hosted OpenAI API when invoked. No local inference path,
  provider failover, retry policy, or request timeout policy is configured in
  the application layer.
- Ambiguous and out-of-scope actions are not enforced as structured
  classifications by the generator; current response/action evaluation uses
  simple text heuristics.
- Neutral fallback content is deterministic, but the escalation ticket is a
  payload only and is not delivered to a human queue.

## Evaluation

- Each JSONL set has 30 rows, five per category. This small, curated sample
  cannot represent all wording, languages, policy updates, or user roles.
- Retrieval Recall is computed over expected document IDs, not individual
  relevant chunks or ranked reciprocal positions.
- Grounding Precision measures citation ID overlap with retrieved
  doc/version IDs; it does not score semantic support for individual claims.
- Fallback Accuracy uses heuristic response classification for expected
  `refuse` and `clarify` actions.
- P95 from 30 examples is a coarse estimate and is sensitive to environment,
  embedding initialization, provider/network latency, and model variability.
- Cost per Successful Task uses configured model price constants and observed
  usage when available; it excludes infrastructure and may be incomplete
  where usage is absent.
- Development work must use `dev_set.jsonl`; `held_out_test.jsonl` is reserved
  for final assessment and must not inform prompt tuning.

## Operations, privacy, and compliance

- No application-level authentication, authorization audit log, rate limit,
  spend cap, SLO alert, retention policy, or incident workflow is implemented.
- Questions and retrieved context may be sent to the configured external model
  provider. Data processing and retention terms require separate review.
- Policy content is illustrative sample data and is not legal, employment, or
  benefits advice. Production policies must be approved and maintained by
  their owners.
