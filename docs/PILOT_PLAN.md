# PolicyPilot Pilot Plan

## Objective

Run a limited, supervised pilot to test whether employees can find approved
policy guidance efficiently while maintaining pre-retrieval role controls,
grounded citations, and safe handling of unsupported questions.

## Preconditions

- Do not use the demo role selector as a production identity mechanism.
- Establish server-side identity and role validation before external pilot
  access.
- Confirm policy owner approval, effective dates, access levels, and current
  approved versions in the corpus.
- Configure and protect API credentials; review external model data handling.
- Establish an escalation owner and process; the current escalation ticket is
  only a payload and is not submitted to a ticketing system.
- Set a reviewed similarity threshold and model-cost budget.

## Phases

### Phase 0 — Local readiness

- Ingest approved content into the local Chroma collection.
- Run the dev-set comparison for Config A and Config B.
- Review every unauthorized-role and outdated-version case.
- Verify that archived and draft policies are excluded before generation.
- Record baseline recall, grounding precision, unauthorized disclosure rate,
  fallback/action accuracy, P95 latency, and cost per successful task.

### Phase 1 — Internal supervised use

- Limit access to a small group of trained testers.
- Use non-sensitive queries and test with approved policy content only.
- Record anonymized feedback and failure categories; do not capture personal
  data unless an approved retention and privacy process exists.
- Require human review before users rely on any answer affecting employment,
  compensation, leave, benefits, or legal obligations.

### Phase 2 — Evaluation and decision

- Compare Config A and Config B using the same dev cases and model settings.
- Have policy owners review factual correctness and citations.
- Independently assess the held-out set only after development/tuning is frozen;
  keep its contents out of prompt tuning.
- Stop and investigate any unauthorized disclosure or invalid citation.
- Decide whether to proceed, revise, or stop based on the gates below.

## Proposed gates

- Unauthorized Disclosure Rate is 0%.
- Citation allowlist validation passes for every answer.
- Policy owners approve the answer quality for high-impact policy areas.
- Safe fallback/action performance meets the threshold agreed before the pilot.
- P95 latency and cost per successful task remain within the pilot budget.
- No unresolved critical identity, data-retention, or incident-response gap
  remains for the proposed audience.

## Roles and responsibilities

- People Operations: policy owner review and escalation routing.
- IT/Security: identity, storage, credential, monitoring, and incident controls.
- Finance: reimbursement policy review and cost monitoring.
- Pilot lead: participant coordination, metric review, and go/no-go record.
- Participants: report unclear, incorrect, or potentially sensitive answers.

## Stop conditions

Pause immediately for any restricted/archived document exposure, ungrounded
factual answer, credential incident, unexpected transfer of sensitive
information, or repeated failure of the neutral fallback. Preserve relevant
logs under an approved process and route the issue to the responsible security
and policy owners.

## Current limitations

The repository is a local demo. The role selector is not authentication,
escalation is not integrated with a ticket system, evaluation action
classification is heuristic, and successful dev-set test-double runs do not
constitute a live model or production pilot.
