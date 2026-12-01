# Free Open-Model Routing and Self-Healing

## Routing order

All guide-generation stages (outline, section writing, technical review and extras)
use the same router. The workflow-failure guardian uses the same open-model pool.

0. **Local Ollama (optional)** — when `OLLAMA_BASE_URL` is set, rotate across four local models by default: `qwen3:8b`, `qwen2.5-coder:7b`, `deepseek-r1:8b`, and `mistral:7b-instruct`. This is the only route that avoids hosted inference quotas; it requires a machine that stays online.
1. **Groq free tier** — live-catalogue-checked allowlist:
   - `openai/gpt-oss-120b`
   - `openai/gpt-oss-20b`
   - `qwen/qwen3.8-27b`
2. **OpenRouter free endpoints** — dynamically discovered from the model catalogue.
   Only models whose ID ends in `:free`, whose input/output prices are both zero,
   and whose provider family is on the open-model allowlist are eligible. The router
   rotates through at least four eligible models when the catalogue exposes them.
3. **Cloudflare Workers AI free allocation** — eligible model pool:
   - `@cf/openai/gpt-oss-120b`
   - `@cf/openai/gpt-oss-20b`
   - `@cf/qwen/qwen3.8-27b`
   - `@cf/google/gemma-4-26b-a4b-it`
4. **Gemini** — final fallback only. Gemini is proprietary, not open source. It is
   disabled unless an explicit free-tier acknowledgement is configured.

The router round-robins normal requests across configured providers and rotates
models within each provider. It limits per-call fallback attempts, cools down providers
that hit account-wide limits, and never substitutes a paid OpenRouter model for a
failed `:free` endpoint.

## Required GitHub configuration

Add these repository **Actions secrets**:

| Secret | Purpose |
|---|---|
| `GROQ_API_KEY` | Groq free-tier API key (already used by the project if present) |
| `OPENROUTER_API_KEY` | OpenRouter API key; router calls only verified `:free` model IDs |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account ID |
| `CLOUDFLARE_API_TOKEN` | Cloudflare Workers AI token with AI Read/Run permissions |
| `GEMINI_API_KEY` | Google AI Studio key for the final fallback only |

Add these repository **Actions variables** (the Ollama variables are optional):

| Variable | Value / when to enable |
|---|---|
| `OLLAMA_BASE_URL` | Optional reachable Ollama OpenAI-compatible endpoint, e.g. `http://localhost:11434/v1` for local execution (not reachable from GitHub-hosted runners) |
| `OLLAMA_MODELS` | Optional comma-separated local model overrides; leave blank for the four defaults |
| `GROQ_FREE_TIER_ACK` | `true` only while the Groq account remains on its Free plan |
| `CLOUDFLARE_FREE_TIER_ACK` | `true` only while the account remains on Workers Free |
| `GEMINI_FREE_TIER_ACK` | `true` only when the key is on the Google AI Studio free tier |

Do not upgrade these accounts to paid tiers or attach paid billing if the requirement
is a strict zero-spend setup. Cloudflare's published free allocation is 10,000
Neurons per day; requests stop at the free limit on Workers Free. Groq and OpenRouter
also enforce provider-specific free-tier limits. OpenRouter free variants currently
have a 50-request/day cap for free accounts (20 requests/minute), and failed attempts
count toward the daily cap. Free endpoints may log prompts. These are quotas,
not unlimited capacity, and providers can change them.

If an account is on a paid plan, leave its acknowledgement variable unset. The
router will not use that provider.

## Failure guardian

The `Workflow Failure Guardian` workflow starts only when the scheduled guide
workflow fails. It:

1. Retrieves the failed run's logs and redacts common API-key/token patterns.
2. Classifies the failure (code defect, provider outage, quota, missing secret,
   renderer, tests, Git, or unknown).
3. Does not patch rate limits, outages, missing credentials, or other external issues.
4. Generates a minimal patch only for high-confidence code defects.
5. Allows changes only to `src/generate.py`, `src/llm_router.py`, and regression tests.
6. Applies the patch in a separate step without API or GitHub secrets, checks paths,
   compiles the code and runs the full offline test suite.
7. Commits passing changes to a dedicated `self-heal/run-<id>` branch and opens a PR.

It never modifies workflows, secrets, publishing/release logic, schedules, Reel/audio
code, or itself. It does not auto-merge. Human review remains required before a repair
reaches `main`; this is intentional because model-generated code must not be allowed
to silently rewrite production automation.

## GitHub Actions compute

This repository is public and the workflows use standard `ubuntu-latest` GitHub-hosted
runners, not larger runners. GitHub documents standard hosted-runner usage in public
repositories as free. Private repositories and larger runners have different billing
rules, so do not change the repository visibility or runner labels without reviewing
the current billing policy.

## Cost and availability guarantee

The application does not call a paid model endpoint. This does not guarantee that a
free provider will always be available: free quotas, model availability and service
policies can change. If all enabled free providers are exhausted and the Gemini
free-tier fallback is not enabled, generation fails closed instead of spending money.

## Local Ollama setup

For local execution on a developer machine, install Ollama and pull the four default
models:

```powershell
ollama pull qwen3:8b
ollama pull qwen2.5-coder:7b
ollama pull deepseek-r1:8b
ollama pull mistral:7b-instruct
```

Set `OLLAMA_BASE_URL=http://localhost:11434/v1` when running the generator locally.
The router will rotate across all four local models before trying hosted providers.
GitHub-hosted runners cannot reach your computer's localhost; scheduled cloud runs
will therefore use the hosted free providers unless a secured, always-on Ollama
endpoint or self-hosted runner is configured.

For unlimited inference without external quotas, a local Ollama model on a machine
that remains online is the longer-term option. A GitHub-hosted runner cannot access
a developer's local GPU without a separately secured self-hosted runner or private
inference endpoint.

## Providers deliberately not enabled

Hugging Face Inference Providers are not used for scheduled production generation: the
published free-user allocation is only $0.10/month and additional usage is pay-as-you-go.
That is not a dependable zero-cost operating budget. Other providers are added only
when a stable free-tier allowance and explicit zero-cost model selection can be verified.

Model weights and licenses are not identical concepts. The router uses open-weight
families with published licenses; check each model's license before redistributing
weights or derivative outputs. GPT-OSS, Qwen and Gemma include permissive releases;
NVIDIA and other open-weight families may have their own model-specific terms.

## Data handling

Only send public, non-confidential guide content through free hosted model endpoints.
Some free model providers retain prompts or use them to improve their services. The
failure guardian redacts common API-token formats before sharing logs, but redaction
cannot guarantee removal of every possible personal or confidential value.
