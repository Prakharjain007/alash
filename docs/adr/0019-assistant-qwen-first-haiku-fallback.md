# ADR 0019: Assistant model: Qwen first, Haiku fallback

**Status:** Proposed (2026-12-23). Owner approval for production is pending; production keeps its
current assistant settings until the latency test below passes.

## Context
Every model call now spends one of the studio's AI credits (plan config in `/admin`: Free 20, Starter
20, Basic 50, Premium 300, Signature 1,000 a month, plus bought add-on credits). The cheapest call is
one that never leaves our server: Qwen 3.5 (4B, 2B as a smaller option) on Ollama, which the assistant
already supports with `ASSISTANT_PROVIDER=ollama`. A small local model is slower on the shared beta
server and sometimes fails, so studios need a cloud answer when it does.

## Decision
- With `ASSISTANT_PROVIDER=ollama`, Qwen is tried first. When `ASSISTANT_CLOUD_FALLBACK_MODEL` is set
  (for example `claude-haiku-5-5`) and `ANTHROPIC_API_KEY` exists, that model answers when Qwen fails or
  takes more than 10 seconds, but only if no words of Qwen's answer have been shown yet. Unset means
  Qwen only. A fallback answer costs the same single credit.
- The default cloud model (`AI_MODEL`) is now `claude-haiku-5-5` instead of `claude-opus-5-5`, for cost.
- Qwen is **not** turned on by default and Ollama is not deployed by this change.

## Pass bar before production
Run `scripts/assistant_latency.py` on the Oracle beta server's API logs while face jobs are running.
Qwen first may go to production only if the assistant's **median is under 8 s** and the **slowest 5%
is under 20 s**. Otherwise production stays on the cloud model.

## Not approved
A separate, always-on AI server (CPU or GPU) for the model. Qwen runs on the existing server or not
at all (CLAUDE.md hard rule 3, cost first).

## Consequences
- A failed Qwen answer can still answer in time, at cloud cost for that call.
- Credits are charged once per answer whichever model gives it, and refunded when no answer comes.
