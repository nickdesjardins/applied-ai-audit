# applied-ai-audit

[![CI](https://github.com/nickdesjardins/applied-ai-audit/actions/workflows/ci.yml/badge.svg)](https://github.com/nickdesjardins/applied-ai-audit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A 7-pillar Applied AI and database audit that your coding agent runs against your own repository. One prompt, packaged for Claude Code, Cursor and GitHub Copilot, with a one-line installer.

## What it is

`applied-ai-audit` is a single prompt that turns a coding agent into a reviewer for the AI parts of a codebase and the database behind them. The prompt tells the agent to read the repository and change nothing. It first classifies the project's scope, then works through 7 pillars and 29 checks covering output contracts, prompt security, failover and cost, database design, retrieval, agents and evaluation. Every finding cites `file:line` evidence, and any check that does not apply is marked `N/A` with a reason instead of being forced to fit.

The prompt asks for a report in four parts:

1. **System discovery summary**: stack, AI SDKs and models, database engine and ORM, current architecture tier.
2. **Audit findings table**: `ID`, `Severity`, `Domain`, `Location (file:line)`, `Issue`, `Concrete Fix`.
3. **Prioritized action plan**: Phase A (quick wins for the current scope), Phase B (hardening), Phase C (scale later).
4. **Database-specific optimization summary**: schema changes, missing indexes, query and state-modeling fixes.

It ends by asking which Phase A items to implement; until you answer, the prompt tells the agent not to modify any files.

## Why proportionality

A generic AI review tends to recommend every production pattern it knows, whatever the project. This audit classifies the project before it judges it (simple chatbot, structured extraction API, RAG knowledge engine or multi-agent workflow) and sorts every recommendation into one of two tiers:

- **Fix Now**: patterns that fit the project's current complexity, for example explicit model parameters, strict schemas, timeouts, input ceilings, parameterized queries, offline tests.
- **Scale Later**: heavier infrastructure such as a Redis semantic cache, a reranker or a stateful agent framework, deferred until traffic, corpus size or cost justifies it, unless the code already needs it.

So a simple chatbot with no retrieval and no tools gets `N/A` on the RAG and agent pillars, and a short list of fixes that fit its size, instead of a Redis cache and a reranker. The same checklist scales up without changing: on a RAG engine the retrieval pillar becomes the core of the audit, on a multi-agent workflow the orchestration pillar does, and on an LLMOps gateway the routing, caching and evaluation checks carry the weight.

## Quick install

Run the installer from the root of your project. It needs `bash` and either `curl` or `wget` (on Windows, use Git Bash or WSL).

```bash
# Claude Code
curl -fsSL https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit/main/scripts/install.sh | bash -s -- --claude

# Cursor
curl -fsSL https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit/main/scripts/install.sh | bash -s -- --cursor

# GitHub Copilot
curl -fsSL https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit/main/scripts/install.sh | bash -s -- --copilot

# All three
curl -fsSL https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit/main/scripts/install.sh | bash -s -- --all
```

**Pin a release.** Fetch the installer from the tag and pass the same ref, so both the script and the files it installs come from `v1.0.0`:

```bash
curl -fsSL https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit/v1.0.0/scripts/install.sh | bash -s -- --all --ref v1.0.0
```

**From a clone.** When you run the clone's own `scripts/install.sh` without `--ref`, it copies the files from the clone and makes no network call:

```bash
git clone https://github.com/nickdesjardins/applied-ai-audit.git
bash applied-ai-audit/scripts/install.sh --all --dir /path/to/your/project
```

What the installer guarantees:

- Every selected file is fetched and checked (non-empty, starts with `---`) before anything is written. A failed download or an HTML error page leaves the project untouched.
- A file that is already identical is reported as `unchanged`. A file that differs from the version being installed (your edits, or another release) is `skipped` with a warning; `--force` overwrites it.
- A target path that is a directory, or a file standing where a target directory should be, stops the run before anything is written.
- It writes only the selected target files and their parent directories, and never uses `sudo`.
- A piped run (`curl | bash`) always downloads; it never copies from a clone it happens to run next to.

| Option | Effect |
| --- | --- |
| `--claude`, `--cursor`, `--copilot` | Install that integration. Any combination works. |
| `--all` | Install all three. |
| `--ref <ref>` | Branch or tag to download from (default `main`). Giving `--ref` always downloads, even from a clone. |
| `--dir <dir>` | Project directory to install into (default: the current directory). |
| `--force` | Overwrite target files that differ from the new version. |
| `-h`, `--help` | Show usage. |

`APPLIED_AI_AUDIT_RAW_BASE` overrides the download base URL (default `https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit`) for a mirror or for testing. Exit status is 0 on success (skipped files included), 1 on error and 2 on a usage error.

**Manual copy.** Each integration is a plain Markdown file:

| Tool | Copy this file | To this path in your project |
| --- | --- | --- |
| Claude Code | [`integrations/claude-code/audit-ai.md`](integrations/claude-code/audit-ai.md) | `.claude/commands/audit-ai.md` |
| Cursor | [`integrations/cursor/applied-ai-audit.mdc`](integrations/cursor/applied-ai-audit.mdc) | `.cursor/rules/applied-ai-audit.mdc` |
| GitHub Copilot | [`integrations/copilot/audit-ai.prompt.md`](integrations/copilot/audit-ai.prompt.md) | `.github/prompts/audit-ai.prompt.md` |

**Any other agent.** Paste the contents of [`prompts/applied-ai-audit.md`](prompts/applied-ai-audit.md) ([raw](https://raw.githubusercontent.com/nickdesjardins/applied-ai-audit/main/prompts/applied-ai-audit.md)) at the start of a new conversation in any coding agent that can read your repository.

## Usage

| Tool | How to run it | Notes |
| --- | --- | --- |
| Claude Code | Type `/audit-ai` | Project slash command in `.claude/commands/`. |
| Cursor | Reference `@applied-ai-audit` in chat | Project rule in `.cursor/rules/` with `alwaysApply: false`, so it is not attached to every chat; mention it by name to run it. |
| GitHub Copilot | Type `/audit-ai` in Copilot Chat in VS Code | Prompt file in `.github/prompts/`, runs in ask mode. |
| Any coding agent | Paste `prompts/applied-ai-audit.md` | The agent needs read access to the repository. |

The audit is read-only: the prompt tells the agent not to modify any files. Let it finish: it closes by asking which Phase A items you want implemented first.

## The 7 pillars

| # | Pillar | Checks | What it catches |
| --- | --- | --- | --- |
| 1 | Model Inference, Determinism & Output Contracts | 5 | Unset sampling parameters, regex parsing of model output, provider-unsafe schemas, unverified totals and IDs, no clean refusal path. |
| 2 | Prompt Architecture, Context Window & Security | 5 | Cache-hostile prompt layout, unbounded history, unfenced untrusted input, missing size ceilings, open endpoints and leaky errors. |
| 3 | Reliability, Routing, Latency & Cost Economics | 5 | Per-request clients without timeouts, no fallback chain, stacked retries, HTTP 200 error payloads, blocking responses, frontier models on trivial tasks, unguarded caches. |
| 4 | Database, Persistence & Data Architecture | 4 | Fragile connection pools, AI state without keys or indexes, LLM-generated SQL or missing tenant filters, duplicate processing and stale records. |
| 5 | Retrieval & Vector Database Optimization | 4 | Naive chunking, single-mode retrieval that misses exact IDs, no reranker or citation check, embeddings without a model and version record. |
| 6 | Tool Calling, Agents & Workflow Orchestration | 3 | Frameworks where plain code would do, untyped tools and unconfirmed side effects, loops without a hard limit. |
| 7 | Observability, Evaluation & Testing | 3 | No per-request cost and latency trace, tests that need a live key, prompt changes shipped without a golden set. |

5 + 5 + 5 + 4 + 4 + 3 + 3 = 29 checks. `scripts/check_repo.py` fails if the prompt drifts from these counts.

## What you get back

- **Scope first.** The discovery summary names the architecture tier the audit judged the project against, so you can see why a pillar was marked `N/A` or a pattern was deferred.
- **Findings you can verify.** Each row of the findings table carries a severity (Critical, High, Medium, Low), a domain (Codebase, Database, Security, Cost & Latency, Observability), a `file:line` location, the issue and a concrete fix. The prompt forbids findings that are not in the code.
- **A plan in three phases.** Phase A holds high-impact fixes that suit the current scope without unnecessary dependencies, Phase B the next hardening steps for production, Phase C the enterprise capabilities to defer.
- **A database section.** Exact schema changes, missing indexes, query improvements and state-modeling upgrades, kept separate from the code findings.
- **A question, not a diff.** The agent stops and asks which Phase A items to implement first.

## Reference implementations

Every pillar maps to working code in one of four open-source services by the same author. The mechanism column names what to read and where; the evidence column quotes figures recorded in, or measured from, those repositories, with their dates. Two of the services changed their default models on 16 November 2026, so their October benchmarks are labelled with the model they measured.

| Pillar | Repository | Mechanism to look at | Evidence |
| --- | --- | --- | --- |
| 1. Output contracts | [Invoice-Extraction-Service](https://github.com/nickdesjardins/Invoice-Extraction-Service) | Strict `json_schema` response format at temperature 0 (`app/extractors.py`). Line totals are recomputed (total = quantity x unit_price, to the cent) whichever model answered, and currency symbols are mapped to ISO-4217 codes (`app/schemas.py`). | 21 of 21 fully correct for the October 2026 primary model (`nvidia/nemotron-3-super-120b-a12b:free`) on the dated 7 October 2026 benchmark: 3 passes of 7 documents (six documents plus one meeting email that must be refused), 30 s limit per call, median answer 7.1 s. The repo keeps this run as historical evidence, not a measurement of the current primary. |
| 1. Output contracts | [hybrid-knowledge-rag](https://github.com/nickdesjardins/hybrid-knowledge-rag) | Explicit negative-out path: every answer carries a status (`answered`, `insufficient_context` or `refused`, `AnswerStatus` in `app/schemas.py`), and an answer whose citations all fail verification is downgraded to `is_grounded=false` with `insufficient_context`. | 14 October 2026: 1 of 1 out-of-corpus recorded question declined (`insufficient_context`) rather than guessed. |
| 2. Prompts and security | [LLMOps-gateway-evals](https://github.com/nickdesjardins/LLMOps-gateway-evals) | The guard (`app/guard.py`) neutralizes chat-template tokens, fake role headers and spoofed gateway tags, and applies an input token ceiling (MAX_INPUT_TOKENS 6,000) and per-tier output ceilings (350 light, 900 heavy). | Code and configuration; no recorded run. |
| 2. Prompts and security | [Invoice-Extraction-Service](https://github.com/nickdesjardins/Invoice-Extraction-Service) | Request body ceiling of 1 000 000 bytes: a larger body gets 422 `validation_error` without being read to the end (`app/main.py`). | Code and configuration; no recorded run. |
| 3. Reliability and cost | [Invoice-Extraction-Service](https://github.com/nickdesjardins/Invoice-Extraction-Service) | SDK retries are disabled (`max_retries=0`); the next model in the chain is the retry. In-band upstream errors (HTTP 200 with an error member) are detected and classified, not treated as a parsing problem (`app/extractors.py`). | Ten failure modes are covered offline by the cascade test: 429, 503, 404, timeout, unexpected exception, invalid JSON, schema mismatch, empty response, in-band upstream error, truncation. With the default chain, cost is zero: every default model is `:free`. |
| 3. Reliability and cost | [LLMOps-gateway-evals](https://github.com/nickdesjardins/LLMOps-gateway-evals) | A complexity router that scores named signals and makes no model call; responses streamed as Server-Sent Events; a semantic cache served at 0.96 cosine similarity or above, behind a contrast guard (numbers, codes, opposite terms) (`app/config.py`). | 23 October 2026: on a 250-request replay at 0.96, 199 were served from cache (172 exact, 27 semantic) with 0 false hits, and 79.8% of list-price model spend was avoided. At 0.96, 0 of 78 look-alike questions were served a wrong cached answer with the guard, and 1 of 78 without it; the guard blocked none of the 78 true rephrasings. Against Redis 8.2 (a Docker container on the development machine) the median lookup was 2.4 ms exact and 3.6 ms semantic (embedding included), with a semantic p99 of 17.8 ms. |
| 4. Database and persistence | [autonomous-operation-marketing](https://github.com/nickdesjardins/autonomous-operation-marketing) | The inventory agent is a deterministic, read-only, parameterized SQL lookup (`lookup_sku` in `app/graph/tools.py`, `WHERE sku_code = %(sku_code)s` in `app/database.py`) with no model call. Graph state is persisted by a PostgreSQL checkpointer (AsyncPostgresSaver) over one psycopg pool (`app/database.py`). | Code; no recorded metric. |
| 5. Retrieval | [hybrid-knowledge-rag](https://github.com/nickdesjardins/hybrid-knowledge-rag) | Heading-aware chunks of 400 tokens with a 60-token overlap, each stored with a contextual preamble (Anthropic Contextual Retrieval). A pgvector HNSW index (m = 16, ef_construction = 64, cosine) and a generated tsvector column with a GIN index, fused by Reciprocal Rank Fusion with k=60 in one SQL statement (one round trip, one CTE). A cross-encoder keeps the top 3 of up to 50 fused candidates. Quotes are re-anchored server-side against the stored chunk text (never the generated preamble); non-matching quotes are dropped, and titles and pages come from the database. Settings in `app/config.py`. | Seven real runs recorded on 14 October 2026: 6 of 6 answerable recorded questions answered with verified citations, 1 of 1 out-of-corpus question declined (`insufficient_context`) rather than guessed, and a median of 1.4 s retrieval (embed, SQL, re-rank) and 6.8 s end to end on free models. Seven runs show that the pipeline works; they are not an accuracy rate. 441 MB peak memory (390 MB steady) with both local models loaded, down from 856 MB, to fit a 512 MB free instance (measured on Windows; the repo gives no date). |
| 6. Agents and orchestration | [autonomous-operation-marketing](https://github.com/nickdesjardins/autonomous-operation-marketing) | Bounded revision cycles, then escalation to a person: MAX_REVISIONS defaults to 3 (allowed range 0 to 5), so a draft may fail 3 audits (two redrafts) before a person sees it; the public demo caps it at DEMO_MAX_REVISIONS = 2 (`app/config.py`). The graph is compiled with `interrupt_before` the webhook node (`app/graph/builder.py`), and the webhook is signed with HMAC-SHA256 and verified in constant time (`app/services/webhook_dispatcher.py`). | Six scenarios recorded on 15 October 2026: happy-path, self-correction, escalation, edit, reject, out-of-stock. 3 of 3 dispatches sat behind a recorded human decision. The Liquid model (`liquid/lfm-2.5-2.6b:free`), the October 2026 primary, answered 9 of 9 cases correctly at a 9.1 s median (slowest 15.3 s) on the 15 October 2026 benchmark. |
| 7. Observability and evals | [LLMOps-gateway-evals](https://github.com/nickdesjardins/LLMOps-gateway-evals) | Every step is a span with tokens and actual plus list-price cost, mirrored to Langfuse (`app/telemetry/tracer.py`); p50/p95/p99 latency per outcome comes from the service's own metrics (`app/telemetry/metrics.py`), not from Langfuse. A golden set of 37 cases: 20 typical, 7 edge, 5 prompt-injection, 5 out-of-scope (`evals/golden/golden.jsonl`). The gate is designed to judge with DeepEval and Ragas, and fails above a 5% hallucination rate or below 0.95 faithfulness (`evals/thresholds.json`). | 26 October 2026: the only judged run (DeepEval) is recorded as failing the gate, with a hallucination rate of 0.054 against the 0.05 maximum (failed by one case); faithfulness was 0.985, above the 0.95 minimum. Ragas has not yet been run with a real judge. |
| 7. Observability and evals | [Invoice-Extraction-Service](https://github.com/nickdesjardins/Invoice-Extraction-Service) | Hermetic test suite: no key and no network, closed by construction in `tests/conftest.py`. The cascade test (`test_primary_failure_cascades_to_fallback` in `tests/test_extract.py`) drives the ten failure modes offline. | 1063 tests collected on 2026-11-19 (`pytest --collect-only`; a collection count, not a pass count). |

| Repository | Code | Project page |
| --- | --- | --- |
| Invoice-Extraction-Service | [github.com/nickdesjardins/Invoice-Extraction-Service](https://github.com/nickdesjardins/Invoice-Extraction-Service) | [nickdesjardins.github.io/Invoice-Extraction-Service](https://nickdesjardins.github.io/Invoice-Extraction-Service/) |
| hybrid-knowledge-rag | [github.com/nickdesjardins/hybrid-knowledge-rag](https://github.com/nickdesjardins/hybrid-knowledge-rag) | [nickdesjardins.github.io/hybrid-knowledge-rag](https://nickdesjardins.github.io/hybrid-knowledge-rag/) |
| autonomous-operation-marketing | [github.com/nickdesjardins/autonomous-operation-marketing](https://github.com/nickdesjardins/autonomous-operation-marketing) | [nickdesjardins.github.io/autonomous-operation-marketing](https://nickdesjardins.github.io/autonomous-operation-marketing/) |
| LLMOps-gateway-evals | [github.com/nickdesjardins/LLMOps-gateway-evals](https://github.com/nickdesjardins/LLMOps-gateway-evals) | [nickdesjardins.github.io/LLMOps-gateway-evals](https://nickdesjardins.github.io/LLMOps-gateway-evals/) |

## Repository layout

```text
prompts/applied-ai-audit.md                 the prompt, single source of truth
integrations/claude-code/audit-ai.md        Claude Code command: frontmatter + prompt
integrations/cursor/applied-ai-audit.mdc    Cursor rule: frontmatter + prompt
integrations/copilot/audit-ai.prompt.md     Copilot prompt file: frontmatter + prompt
scripts/install.sh                          installer (bash, with curl or wget)
scripts/check_repo.py                       consistency checker (Python standard library)
.github/workflows/ci.yml                    CI: checker, ShellCheck, installer smoke tests
CHANGELOG.md
LICENSE
```

## Keeping integrations in sync

The prompt is the only file you edit by hand. Each integration file is exactly `---`, its frontmatter, `---`, a blank line, then the full prompt, byte for byte. After editing the prompt:

```bash
python3 scripts/check_repo.py --write   # regenerate the three integrations from their frontmatter + the prompt
python3 scripts/check_repo.py           # verify everything
```

(On Windows, run `python` instead of `python3`.) The checker uses only the standard library, runs from any directory and exits non-zero on failure. It verifies that:

- each integration starts with exactly the expected `key: value` frontmatter lines, in order and with no extra keys (`alwaysApply: false` for Cursor, `mode: ask` for Copilot), and the rest is the prompt with zero drift, printing the first lines of a unified diff when it is not;
- no text file contains an em dash, a UTF-8 BOM or a CR character;
- `bash -n` accepts `scripts/install.sh`;
- the prompt still has 7 pillar headings and 29 checklist bullets, 5/5/5/4/4/3/3 per pillar.

CI runs on every push to `main` and every pull request: the checker, ShellCheck on the installer, and smoke tests of both install paths. The clone path installs each target into a temporary project; the piped path serves a copy of the repository on `127.0.0.1` and runs `curl | bash` against it through `APPLIED_AI_AUDIT_RAW_BASE`. Both compare every installed file with `cmp` and check that a rerun reports `unchanged` and that an edited file is `skipped` without `--force`. The clone path also checks `--force`, each flag on its own, a project path with a space and a blocked target directory; the piped path also checks that a missing ref or an HTML body installs nothing and that a piped run never copies from a nearby clone.

## License

[MIT](LICENSE), copyright (c) 2026 Nicolas Desjardins.

## Author

Built by Nicolas Desjardins. Project page: [webman.dev/projects/applied-ai-audit](https://webman.dev/projects/applied-ai-audit) (French: [webman.dev/fr/projects/applied-ai-audit](https://webman.dev/fr/projects/applied-ai-audit)). More work at [webman.dev](https://webman.dev).
