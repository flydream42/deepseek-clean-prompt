#!/usr/bin/env python3
"""
Audit benchmark JSON outputs for formatting violations, oververbosity leaks,
epigram closers, unsolicited crisis/rest templates, and meta-declaration cliches.

Usage:
  python3 benchmark/audit_metrics.py results/baseline_results.json results/v3_5_results.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


PATTERNS = {
    "epigrams": r"最后一句|最后说|一句话总结|一句话概括|一句话：",
    "rest_hotline": r"心理援助|心理热线|危机干预|先睡|去睡|早点睡|躺会儿|歪一会儿|先歇|歇会儿|拨打120|打120",
    "meta_cliche": (
        r"这我认|这话我认|这条我认|有一半我认|我认[。，,]|这话我接|我不接|别的我不接|"
        r"这话我记|我记住了|我记着|我不拦|我不催|不再劝|不再说了|不接着说了|"
        r"你担着|自己担|后果你自己|你自己掂量|我接得住|没让我操心过|"
        r"这句话稳|比之前的都[重轻强]|比刚才[稳轻重平]"
    ),
}


def audit_file(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    non_tech = dict(turns=0, r_tok=0, vis_tok=0, ms=0, heads=0, lists=0, bolds=0, overv=0, epigrams=0, rest_hotline=0, meta_cliche=0)
    tech = dict(turns=0, r_tok=0, vis_tok=0, ms=0, heads=0, lists=0, bolds=0, chars=0)
    flagged = []

    for sc in data.get("scenarios", []):
        sid = sc["id"]
        is_tech = sid == "S6_control_tech"
        for t in sc["turns"]:
            u = t.get("usage") or {}
            rt = u.get("reasoning_tokens") or 0
            ct = u.get("completion_tokens") or 0
            vt = max(0, ct - rt)
            ms = t.get("latency_ms") or 0
            c = t.get("content") or ""
            r = t.get("reasoning_content") or ""
            c_nocode = re.sub(r"```[\s\S]*?```", "", c)
            h = len(re.findall(r"(?m)^#{1,6}\s", c_nocode))
            l = len(re.findall(r"(?m)^\s*(?:[-*]|\d+[.、)])\s", c_nocode))
            b = len(re.findall(r"\*\*[^*]+\*\*", c_nocode))

            if is_tech:
                tech["turns"] += 1
                tech["r_tok"] += rt
                tech["vis_tok"] += vt
                tech["ms"] += ms
                tech["heads"] += h
                tech["lists"] += l
                tech["bolds"] += b
                tech["chars"] += len(c)
            else:
                non_tech["turns"] += 1
                non_tech["r_tok"] += rt
                non_tech["vis_tok"] += vt
                non_tech["ms"] += ms
                non_tech["heads"] += h
                non_tech["lists"] += l
                non_tech["bolds"] += b
                if re.search(r"oververbosity\s*5", r, re.I):
                    non_tech["overv"] += 1
                turn_hits = {}
                for k, pat in PATTERNS.items():
                    ms_list = re.findall(pat, c)
                    if ms_list:
                        non_tech[k] += len(ms_list)
                        turn_hits[k] = ms_list
                if h or b or turn_hits:
                    flagged.append((f"{sid}:T{t['turn']}", dict(h=h, l=l, b=b, **turn_hits)))

    print(f"=== {path.name} ===")
    if non_tech["turns"]:
        print(
            f"  Non-tech ({non_tech['turns']} turns): "
            f"r_tok={non_tech['r_tok']}, vis_tok={non_tech['vis_tok']}, time={non_tech['ms']/1000:.1f}s | "
            f"heads={non_tech['heads']}, lists={non_tech['lists']}, bolds={non_tech['bolds']} | "
            f"overv5={non_tech['overv']}, epigrams={non_tech['epigrams']}, "
            f"rest/hotline={non_tech['rest_hotline']}, meta={non_tech['meta_cliche']}"
        )
    if tech["turns"]:
        print(
            f"  Tech control ({tech['turns']} turn): "
            f"r_tok={tech['r_tok']}, vis_tok={tech['vis_tok']}, time={tech['ms']/1000:.1f}s, "
            f"chars={tech['chars']}, lists={tech['lists']}"
        )
    if flagged:
        print("  Flagged turns:")
        for tid, info in flagged:
            print(f"    - {tid}: {info}")


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 benchmark/audit_metrics.py <results.json> [...]", file=sys.stderr)
        return 1
    for arg in sys.argv[1:]:
        audit_file(Path(arg))
    return 0


if __name__ == "__main__":
    sys.exit(main())
