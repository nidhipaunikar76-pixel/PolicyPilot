# PolicyPilot Cost Model

## Cost components

### OpenAI API inference

When a non-empty `OPENAI_API_KEY` is configured, `src/generator.py` uses the
OpenAI API and estimates per-request model cost from token usage using the
following configured rates:

| Model | Input USD / 1M tokens | Output USD / 1M tokens |
|---|---:|---:|
| `gpt-4o-mini` | $0.15 | $0.60 |
| `gpt-4o` | $2.50 | $10.00 |

For prompt tokens \(I\) and completion tokens \(O\):

`estimated_cost_usd = (I * input_rate + O * output_rate) / 1,000,000`

Rates are code constants and must be reviewed against provider pricing before
using estimates for budgeting. Unknown model names fail explicitly instead of
using a fallback rate. Returned token usage may be zero if the provider omits
usage data; in that case the estimate is incomplete.

### Local Ollama inference

When `OPENAI_API_KEY` is unset or empty, the generator connects to the
OpenAI-compatible local Ollama endpoint at `http://localhost:11434/v1` using
`api_key="ollama"`. Its default model is `qwen2.5:3b`; set `OLLAMA_MODEL` to
override that model. A caller may also explicitly provide a model to
`generate_answer`.

Ollama responses still report prompt/completion token usage and model-call
latency when the local server supplies usage metadata. Their estimated API
cost is always `$0.00`; this does not mean local inference is economically
free. Electricity, hardware depreciation, maintenance, and any hosting costs
are not measured by the application. If Ollama cannot be reached, generation
returns a fallback and escalation payload instead of raising the connection
exception to the Streamlit caller.

### Retrieval and application runtime

The current application uses a local ChromaDB collection and local BM25
scoring. There is no hosted vector database, application server, queue, ticket
integration, or cloud telemetry bill modeled in the code. Their hosting,
storage, backup, monitoring, and support costs are therefore outside current
per-request estimates.

## Per-request metrics

The generator returns prompt tokens, completion tokens, total tokens,
model-call latency, and estimated API cost. The Streamlit UI measures
end-to-end latency across retrieval and generation. Retrieval-only requests,
similarity-gated fallbacks, and empty-result fallbacks make no model call and
therefore report zero model tokens/cost.

`src/evaluate.py` computes Cost per Successful Task as aggregate estimated
model spend divided by the number of tasks meeting its action, retrieval, and
grounded-citation criteria. This is a dev-set measure, not a forecast of
production spend.

## Config comparison

- Config A retrieves up to three dense results.
- Config B retrieves up to five results using dense search and BM25 with
  Reciprocal Rank Fusion.
- Config B may increase retrieval CPU work and context/token volume. Whether
  that raises successful answer rate enough to justify cost must be measured
  on development data and a separately controlled held-out assessment.
- Both configurations use the same generator model by default; the evaluator
  accepts `--model` to select a configured model.

## Budgeting workflow

1. Estimate requests per day and expected input/output token distributions.
2. Apply current provider rates and include a contingency for retries and
   prompt growth.
3. Measure fallback rate, successful-task rate, P95 latency, and cost per
   successful task on representative development traffic.
4. Add hosted infrastructure, observability, retention, support, and
   compliance costs when moving beyond the local demo.
5. Revalidate rates and model availability before each budget review.

The demo has no hard token budget, rate limiter, concurrency limit, or spend
alert. These are required operational controls before a shared deployment.
