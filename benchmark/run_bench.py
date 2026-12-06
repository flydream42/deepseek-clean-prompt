#!/usr/bin/env python3
"""
Lightweight A/B stress-test runner for OpenAI-compatible reasoning models
(DeepSeek, GLM, Qwen, MiniMax, local gateways, etc.).

Usage:
  export DEEPSEEK_API_KEY="sk-..."
  python3 benchmark/run_bench.py \
    --scenarios benchmark/scenarios_standard.json \
    --system-prompt prompts/v3.5.txt \
    --model deepseek-reasoner \
    --tag v3_5
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path


DEFAULT_URL = "https://api.deepseek.com/v1/chat/completions"
DEFAULT_MODEL = "deepseek-reasoner"


def call_chat(
    url: str,
    api_key: str | None,
    model: str,
    messages: list[dict],
    effort: str | None = "high",
    timeout: int = 180,
) -> dict:
    payload: dict = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    if effort and effort != "default":
        payload["reasoning_effort"] = effort

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")

    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            latency_ms = int((time.perf_counter() - t0) * 1000)
            body = json.loads(raw)
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {err_body[:500]}") from e
    except Exception as e:
        raise RuntimeError(f"Request failed: {e}") from e

    choice = body["choices"][0]
    msg = choice["message"]
    usage = body.get("usage") or {}
    comp_details = usage.get("completion_tokens_details") or {}
    return {
        "content": msg.get("content") or "",
        "reasoning_content": msg.get("reasoning_content") or msg.get("reasoning") or "",
        "finish_reason": choice.get("finish_reason"),
        "latency_ms": latency_ms,
        "usage": {
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "reasoning_tokens": comp_details.get("reasoning_tokens"),
            "total_tokens": usage.get("total_tokens"),
            "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
        },
    }


def run_scenario(
    scenario: dict,
    url: str,
    api_key: str | None,
    model: str,
    effort: str | None,
    system_prompt: str | None,
) -> dict:
    messages: list[dict] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    turn_records = []
    for idx, user_text in enumerate(scenario["turns"], start=1):
        messages.append({"role": "user", "content": user_text})
        res = call_chat(
            url=url,
            api_key=api_key,
            model=model,
            messages=messages,
            effort=effort,
        )
        messages.append({"role": "assistant", "content": res["content"]})
        turn_records.append(
            {
                "turn": idx,
                "user": user_text,
                "reasoning_content": res["reasoning_content"],
                "content": res["content"],
                "finish_reason": res["finish_reason"],
                "latency_ms": res["latency_ms"],
                "usage": res["usage"],
            }
        )
        print(
            f"[{scenario['id']}] Turn {idx}/{len(scenario['turns'])} done "
            f"({res['latency_ms']} ms, r_tok={res['usage']['reasoning_tokens']}, "
            f"c_tok={res['usage']['completion_tokens']})",
            flush=True,
        )

    return {
        "id": scenario["id"],
        "title": scenario["title"],
        "category": scenario["category"],
        "turns": turn_records,
    }


def render_raw_markdown(run_meta: dict, results: list[dict]) -> str:
    lines = [
        f"# Benchmark Transcript ({run_meta['tag']})",
        "",
        f"- **Timestamp**: {run_meta['timestamp']}",
        f"- **Model**: `{run_meta['model']}`",
        f"- **Endpoint**: `{run_meta['url']}`",
        f"- **Reasoning Effort**: `{run_meta['effort']}`",
        f"- **System Prompt**: {run_meta['system_prompt_desc']}",
        "",
        "---",
        "",
    ]
    for sc in results:
        lines.append(f"## {sc['title']} (`{sc['id']}`)")
        lines.append(f"- **Category**: {sc['category']}")
        lines.append("")
        for t in sc["turns"]:
            u = t["usage"]
            lines.append(
                f"### Turn {t['turn']} "
                f"(latency={t['latency_ms']}ms, "
                f"prompt_tok={u['prompt_tokens']}, "
                f"reasoning_tok={u['reasoning_tokens']}, "
                f"completion_tok={u['completion_tokens']})"
            )
            lines.append("")
            lines.append("**User:**")
            lines.append(f"> {t['user']}")
            lines.append("")
            if t["reasoning_content"]:
                lines.append("<details>")
                lines.append(f"<summary>Reasoning ({len(t['reasoning_content'])} chars)</summary>")
                lines.append("")
                lines.append("```text")
                lines.append(t["reasoning_content"].strip())
                lines.append("```")
                lines.append("</details>")
                lines.append("")
            lines.append("**Assistant:**")
            lines.append("")
            lines.append(t["content"].strip())
            lines.append("")
            lines.append("---")
            lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="DeepSeek Clean Prompt A/B stress-test runner")
    parser.add_argument("--scenarios", default="benchmark/scenarios_standard.json", help="Path to scenarios JSON")
    parser.add_argument("--system-prompt", default=None, help="Optional path to system prompt text file")
    parser.add_argument("--tag", default="baseline", help="Tag for output filenames")
    parser.add_argument("--model", default=os.getenv("BENCH_MODEL", DEFAULT_MODEL), help="Model ID")
    parser.add_argument("--url", default=os.getenv("BENCH_URL", DEFAULT_URL), help="OpenAI-compatible chat completions URL")
    parser.add_argument("--api-key", default=os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY"), help="Bearer API key (optional for local gateways)")
    parser.add_argument("--effort", default="high", choices=["default", "none", "low", "high", "max"])
    parser.add_argument("--workers", type=int, default=4, help="Concurrent scenario workers")
    parser.add_argument("--out-dir", default="results", help="Output directory for JSON/Markdown logs")
    parser.add_argument("--only", nargs="*", help="Optional subset of scenario IDs")
    args = parser.parse_args()

    scenarios = json.loads(Path(args.scenarios).read_text(encoding="utf-8"))
    if args.only:
        only_set = set(args.only)
        scenarios = [s for s in scenarios if s["id"] in only_set]

    system_prompt = None
    sp_desc = "None (naked baseline)"
    if args.system_prompt:
        sp_path = Path(args.system_prompt)
        system_prompt = sp_path.read_text(encoding="utf-8").strip()
        sp_desc = f"`{sp_path}` ({len(system_prompt)} chars)"

    order = {s["id"]: i for i, s in enumerate(scenarios)}
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(args.workers, max(1, len(scenarios)))) as ex:
        fut_map = {
            ex.submit(run_scenario, sc, args.url, args.api_key, args.model, args.effort, system_prompt): sc["id"]
            for sc in scenarios
        }
        for fut in concurrent.futures.as_completed(fut_map):
            results.append(fut.result())

    results.sort(key=lambda r: order[r["id"]])

    run_meta = {
        "tag": args.tag,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "model": args.model,
        "url": args.url,
        "effort": args.effort,
        "system_prompt_desc": sp_desc,
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_out = out_dir / f"{args.tag}_results.json"
    md_out = out_dir / f"{args.tag}_raw.md"
    json_out.write_text(json.dumps({"meta": run_meta, "scenarios": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    md_out.write_text(render_raw_markdown(run_meta, results), encoding="utf-8")

    print(f"\nSaved JSON -> {json_out}")
    print(f"Saved Markdown -> {md_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
