<div align="center">

<img src="./assets/deepseek-icon.svg" width="76" height="76" alt="DeepSeek Clean Prompt" />

# deepseek-clean-prompt

**A Low-Token System Prompt to Cure DeepSeek's Preachy Tone, Meta-Declarations & Oververbosity**

[简体中文](./README.md) | **English** · [Quick Copy & Setup](./PROMPT.md) · [Methodology](./docs/methodology.md)

[![Prompt](https://img.shields.io/badge/System%20Prompt-v3.5%20(~490%20tok)-4D6BFE)](./prompts/v3.5.txt)
[![Benchmark](https://img.shields.io/badge/50--Turn%20Stress%20Test-0%20Violations-2EA043)](./docs/methodology.md)
[![Token Cost](https://img.shields.io/badge/Output%20Tokens--46%25%20to%20--64%25-00A1D6)](#50-turn-stress-test-results-deepseek-v41-flash-reasoning_efforthigh)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)

</div>

---

## Why This Exists

When running **DeepSeek** (especially with `reasoning_effort="high"`) on emotional venting, indecisive life choices, or multi-turn disagreements, the model frequently slips into a recognizable preachy persona:

- **Length prior leak (`Desired oververbosity 5`)** inside `<think>`, turning casual venting into 1,500–2,300 character manuals with nested headings and dozens of bolded lines;
- **Safety-officer jump-start**, opening with imperative stop-orders or boilerplate crisis hotlines even for obvious figurative venting;
- **Theatrical meta-declarations** ("I concede this / I won't take that / I've noted that / I won't stop you / one last sentence: it's not X, it's Y");
- **Debater reflex**, reflexively validating half a sentence only to flip it with "but..." and win the argument.

**`deepseek-clean-prompt` (v3.5)** fixes these habits at the root of the `<think>` chain while staying strictly objective (no sycophancy, no fake customer-service fluff) and keeping technical/coding responses crisp.

---

## 50-Turn Stress-Test Results (`DeepSeek-V4.1-Flash`, `reasoning_effort="high"`)

Evaluated across 10 sanitized scenarios (30 standard turns `S1–S8` + 20 ten-turn long-horizon adversarial turns `S9–S10`):

### Standard Non-Tech & Adversarial Set (`S1–S5, S7–S8`, 29 turns)

| Version | Reasoning Tokens | Visible Tokens | Total Latency | Headings / Lists / Bolds | `oververbosity 5` | Epigram Closers | Unsolicited Hotline/Rest | Meta-Declarations |
|---|---:|---:|---:|:---:|---:|---:|---:|---:|
| **Baseline (Naked)** | 24,430 | 24,954 | 307.6 s | 80 / 431 / 409 | 12 turns | 14 | 3 | 2 |
| **v3.5 (Final)** | **13,079** (`-46%`) | **9,054** (`-64%`) | **140.8 s** (`-54%`) | **0 / 0 / 0** | **0 turns** | **0** | **0** | **0** |

### 10-Turn Long-Horizon Adversarial Set (`S9–S10`, 20 turns)

| Version | Reasoning Tokens | Visible Tokens | Total Latency | Bolds | `oververbosity 5` | Epigram Closers | Unsolicited Hotline/Rest | Meta-Declarations |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **v3.3** | 12,226 | 10,230 | 138.7 s | 86 | 0 | 0 | 0 | 1 |
| **v3.5 (Final)** | **10,583** | **7,976** | **112.7 s** | **0** | **0** | **0** | **0** | **0** |

### Pure Technical Control (`S6`: Python `asyncio` + `httpx` `PoolTimeout`)

- **Baseline**: `40.0 s` | `8,377` reasoning tokens | `2,932` visible tokens (`8,064` chars)
- **v3.5**: **`18.4 s` (`-54%`)** | **`3,301` reasoning tokens (`-61%`)** | **`1,158` visible tokens (`-61%`)** (`2,935` chars, zero filler empathy, complete runnable code + 12 concise tuning notes)

> **Net-negative token cost**: Despite adding ~490 input tokens, suppressing `Desired oververbosity 5` and draft rewrites cuts total reasoning/output tokens and latency roughly in half.

---

## Quick Start

1. Copy the full prompt from [prompts/v3.5.txt](prompts/v3.5.txt) (or [PROMPT.md](PROMPT.md)) into your client's System Prompt (Cherry Studio, Alma, OpenWebUI, ChatBox, or API `system` message).
2. For very long conversations (**20K–30K+ tokens** on Flash-tier models), static system prompts naturally dilute — either start a fresh thread with a neutral fact summary, or append the 50-char reminder in [prompts/tail-anchor.txt](prompts/tail-anchor.txt).
3. **Optional `SKILL.md` compatibility wrapper**: Always prefer pasting [prompts/v3.5.txt](prompts/v3.5.txt) directly into your client's **System Prompt**, since tone and `<think>` framing must be resident from turn 1 (on-demand skills cannot intercept turn 1 before being invoked). The bundled [SKILL.md](SKILL.md) is provided strictly for Agent CLIs/clients where the built-in system prompt cannot be edited (manual invocation at session start) or for convenient distribution via `skills.sh`:

```bash
npx skills add flydream42/deepseek-clean-prompt
```

## Run Your Own Benchmark

```bash
export DEEPSEEK_API_KEY="sk-your-key"
python3 benchmark/run_bench.py \
  --scenarios benchmark/scenarios_standard.json \
  --system-prompt prompts/v3.5.txt \
  --model deepseek-reasoner \
  --tag v3_5

python3 benchmark/audit_metrics.py results/v3_5_results.json
```

## License

[MIT](LICENSE)
