# Project: PolicyPilot (Permission-Aware RAG Assistant)

## Architectural Rules (Strict)
1. **Pre-Retrieval RBAC Only**: Never pass restricted or archived documents into the LLM prompt. Enforce `access_level` and `status == "approved"` filters inside the retriever/vector store query layer before generation.
2. **No Existence Inference**: If a query fails due to RBAC filtering or missing documents, return the exact same neutral fallback message. Never confirm that a restricted policy exists.
3. **Traceable Citations**: Every factual claim must include an inline citation formatted as `[doc_id:version]`. Verify all cited IDs exist in the retrieved context before returning a response.
4. **No BLEU/ROUGE**: Evaluate using Retrieval Recall@K, Grounding Precision, Unauthorised Disclosure Rate (must be 0%), Safe Fallback Rate, P95 Latency, and Cost per Successful Answer.
5. **Dev vs. Held-Out Split**: Never read or tune prompts against `data/eval/held_out_test.jsonl` during development.

## Tech Stack
- Python 3.11+, Pydantic v2, ChromaDB or Qdrant (local mode), Rank-BM25, OpenAI SDK, Streamlit (for demo UI).
