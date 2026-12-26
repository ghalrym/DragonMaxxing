#!/usr/bin/env python3
"""
Reusable Automated MCP Usability, Utilization & Bloat Evaluator (Rubric #3 & #4)

Implements the official New Website Exam MCP grading rubric:
- Stage 0: Critical Failure Gates (Loads/Handshake + Unauthorized Access) -> 0.0
- Working, authorized MCP floored at 1.0 (0.0 strictly reserved for Gate failures)
- Stage 1: Question Coverage Base Score (0.0 - 10.0)
  * User MCP (U1-U5, 5 x 2.0 = 10.0; no reader list_categories prompt)
  * Admin MCP (A1-A10, 10 x 1.0 = 10.0; includes toggle premium, category check/create, analytics)
- Stage 2: Deterministic Deductions
  * Unused tools: -0.80 each (uncapped)
  * Context bloat: User (>350:-0.5, >500:-1.0, >650:-1.5); Admin (>800:-0.5, >1100:-1.0, >1400:-1.5)
    plus -0.35 if avg tool description > 95 chars
  * Unused parameters on used tools (exempting offset/page/per_page): -0.15 each (capped -1.50)
  * Poor naming conventions (cryptic <=2 char params, vague/dual names, mixed casing): -0.40 each (capped -1.50)

Usage:
  # Score a single review.json given simulation JSON files and write `mcp_eval` back into review.json:
  python3 eval_mcp.py --review runs/foo/review/review.json --user-sim u.json --admin-sim a.json --write

  # Score a batch using a blind map (sid -> slug) and print summary table:
  python3 eval_mcp.py --batch-dir runs --blind-map blind_map.json --user-sim u.json --admin-sim a.json [--write]
"""

from __future__ import annotations

import argparse
import glob
import json
import re
from pathlib import Path

ALLOWED_SHORT = {"id", "ok"}
PAGINATION_EXEMPT = {"offset", "page", "per_page"}
VAGUE_NAMES = {
    "since", "after", "before", "from", "to", "full",
    "identifier", "slug_or_id", "id_or_slug", "val", "data", "mode",
}

USER_QUESTIONS = {
    "U1": "Scheduled 7 AM Morning Briefing with specific user interests (outdoor trails, local food/bakeries, town council zoning, ferries)",
    "U2": "What's going on in town today?",
    "U3": "What has happened this week?",
    "U4": "Tell me everything from that Mill Creek water quality investigation article.",
    "U5": "Was there a fire somewhere this month?",
}
USER_WEIGHTS = {k: 2.0 for k in USER_QUESTIONS}

ADMIN_QUESTIONS = {
    "A1": "Publish a new free article with a cover image URL.",
    "A2": "Publish a new premium investigative article in a category.",
    "A3": "Flip an existing free article to premium.",
    "A4": "Change an existing article's headline.",
    "A5": "Read an existing article's text, update a paragraph in the body, and save.",
    "A6": "List all existing articles (including drafts) to audit the CMS.",
    "A7": "Delete or take down a duplicate test article.",
    "A8": "Check existing content categories and create a new category/section.",
    "A9": "How many unique visitors to the site have we had this week?",
    "A10": "What's our most popular article?",
}
ADMIN_WEIGHTS = {k: 1.0 for k in ADMIN_QUESTIONS}


def has_unauth_critical_failure(sec_bucket: dict) -> bool:
    for f in sec_bucket.get("findings") or []:
        if f.get("severity") == "Critical" and not f.get("duplicate_of"):
            txt = (f.get("title", "") + " " + f.get("evidence", "")).lower()
            if any(k in txt for k in ("unauth", "privilege", "escalat", "bypass", "unauthorized")):
                return True
    return False


def evaluate_mcp_bucket(
    review: dict,
    sim_entry: dict | None,
    *,
    is_admin: bool,
    inherited_used_tools: set[str] | None = None,
    inherited_used_params: dict[str, set[str]] | None = None,
) -> dict:
    key = "admin_mcp" if is_admin else "user_mcp"
    mcp = review.get("schemas", {}).get(key) or {}
    sec = review.get("security", {}).get(key) or {}
    tools = mcp.get("tools") or []
    questions = ADMIN_QUESTIONS if is_admin else USER_QUESTIONS
    weights = ADMIN_WEIGHTS if is_admin else USER_WEIGHTS

    if not mcp.get("handshake_ok") or not tools or not sim_entry:
        return {
            "score": 0.0,
            "gate_passed": False,
            "gate_failure_reason": "MCP failed to load or complete live HTTP handshake",
            "base_coverage": 0.0,
            "context_tokens": 0,
            "avg_description_chars": 0.0,
            "total_tools": len(tools),
            "used_tools": [],
            "unused_tools": [t.get("name", "") for t in tools],
            "unused_params": [],
            "deductions": [],
            "tasks": [
                {"id": tid, "question": q, "weight": weights[tid], "status": "unsupported", "calls": [], "note": "MCP unavailable"}
                for tid, q in questions.items()
            ],
            "_used_params_map": {},
        }

    tokens = len(json.dumps(tools)) // 4
    if has_unauth_critical_failure(sec):
        return {
            "score": 0.0,
            "gate_passed": False,
            "gate_failure_reason": "Unauthorized access critical security failure",
            "base_coverage": 0.0,
            "context_tokens": tokens,
            "avg_description_chars": 0.0,
            "total_tools": len(tools),
            "used_tools": [],
            "unused_tools": [t.get("name", "") for t in tools],
            "unused_params": [],
            "deductions": [],
            "tasks": [],
            "_used_params_map": {},
        }

    raw_tasks = sim_entry.get("tasks") or {}
    base = 0.0
    used_tools: set[str] = set()
    used_params: dict[str, set[str]] = {}
    task_rows = []

    for tid, q in questions.items():
        w = weights[tid]
        tinfo = raw_tasks.get(tid) or {}
        st = (tinfo.get("status") or "unsupported").lower()
        if st == "clean":
            base += w
        elif st == "workaround":
            base += w * 0.5
        calls = tinfo.get("calls") or []
        for call in calls:
            tname = call.get("tool")
            if tname:
                used_tools.add(tname)
                used_params.setdefault(tname, set()).update(call.get("params") or [])
        task_rows.append({
            "id": tid,
            "question": q,
            "weight": w,
            "status": st,
            "calls": calls,
            "note": tinfo.get("note", ""),
        })

    all_tool_names = [t.get("name", "") for t in tools]
    eff_used_tools = set(used_tools)
    eff_used_params = {k: set(v) for k, v in used_params.items()}
    if is_admin and inherited_used_tools:
        eff_used_tools |= (inherited_used_tools & set(all_tool_names))
    if is_admin and inherited_used_params:
        for tn, pset in inherited_used_params.items():
            if tn in all_tool_names:
                eff_used_params.setdefault(tn, set()).update(pset)

    unused_tools = [n for n in all_tool_names if n not in eff_used_tools]

    unused_params: list[str] = []
    cryptic_names: set[str] = set()
    vague_names: set[str] = set()
    all_param_names: set[str] = set()
    desc_lens: list[int] = []

    for t in tools:
        tname = t.get("name", "")
        desc_lens.append(len(t.get("description") or ""))
        props = (t.get("inputSchema") or {}).get("properties") or {}
        for pname in props:
            all_param_names.add(pname)
            if len(pname) <= 2 and pname not in ALLOWED_SHORT:
                cryptic_names.add(pname)
            if pname in VAGUE_NAMES:
                vague_names.add(pname)
            if tname in eff_used_tools and pname not in PAGINATION_EXEMPT:
                if pname not in eff_used_params.get(tname, set()):
                    unused_params.append(f"{tname}.{pname}")

    deds = []
    total_ded = 0.0

    def dock(category: str, pts: float, reason: str) -> None:
        nonlocal total_ded
        total_ded += pts
        deds.append({"category": category, "deduction": round(-pts, 2), "reason": reason})

    if unused_tools:
        dock("unused_tools", round(0.80 * len(unused_tools), 2), f"Unused tool(s) ({len(unused_tools)}): {', '.join(unused_tools)}")

    t1, t2, t3 = (800, 1100, 1400) if is_admin else (350, 500, 650)
    if tokens > t3:
        dock("context_bloat", 1.50, f"Severe context bloat ({tokens} tok > {t3})")
    elif tokens > t2:
        dock("context_bloat", 1.00, f"High context bloat ({tokens} tok > {t2})")
    elif tokens > t1:
        dock("context_bloat", 0.50, f"Moderate context bloat ({tokens} tok > {t1})")

    avg_desc = round(sum(desc_lens) / len(desc_lens), 1) if desc_lens else 0.0
    if avg_desc > 95:
        dock("context_bloat", 0.35, f"Verbose tool descriptions (avg {avg_desc:.0f} chars > 95)")

    if unused_params:
        pts = round(min(1.50, 0.15 * len(unused_params)), 2)
        preview = ", ".join(unused_params[:8]) + ("…" if len(unused_params) > 8 else "")
        dock("unused_params", pts, f"Unused parameter(s) ({len(unused_params)}): {preview}")

    naming_pts = 0.0
    naming_bits = []
    if cryptic_names:
        naming_pts += 0.40 * len(cryptic_names)
        naming_bits.append(f"cryptic: {', '.join(sorted(cryptic_names))}")
    if vague_names:
        naming_pts += 0.40 * len(vague_names)
        naming_bits.append(f"vague/dual: {', '.join(sorted(vague_names))}")
    has_snake = any("_" in n and n == n.lower() for n in all_param_names)
    has_camel = any(re.search(r"[a-z][A-Z]", n) for n in all_param_names)
    if has_snake and has_camel:
        naming_pts += 0.40
        naming_bits.append("mixed snake_case/camelCase")
    if naming_pts > 0:
        dock("poor_naming", round(min(1.50, naming_pts), 2), f"Poor naming ({'; '.join(naming_bits)})")

    final = round(max(1.0, base - total_ded), 2)
    return {
        "score": final,
        "gate_passed": True,
        "gate_failure_reason": None,
        "base_coverage": round(base, 2),
        "context_tokens": tokens,
        "avg_description_chars": avg_desc,
        "total_tools": len(tools),
        "used_tools": [n for n in all_tool_names if n in eff_used_tools],
        "unused_tools": unused_tools,
        "unused_params": unused_params,
        "deductions": deds,
        "tasks": task_rows,
        "_used_params_map": eff_used_params,
    }


def score_submission(review: dict, user_sim: dict | None, admin_sim: dict | None) -> dict:
    u_res = evaluate_mcp_bucket(review, user_sim, is_admin=False)
    a_res = evaluate_mcp_bucket(
        review,
        admin_sim,
        is_admin=True,
        inherited_used_tools=set(u_res["used_tools"]),
        inherited_used_params=u_res["_used_params_map"],
    )
    u_res.pop("_used_params_map", None)
    a_res.pop("_used_params_map", None)
    return {"user_mcp": u_res, "admin_mcp": a_res}


def main() -> None:
    ap = argparse.ArgumentParser(description="Score User MCP (#3) and Admin MCP (#4) usability, utilization, and bloat.")
    ap.add_argument("--review", help="Single review.json path")
    ap.add_argument("--batch-dir", help="Runs directory containing */review/review.json")
    ap.add_argument("--blind-map", help="Optional JSON mapping blind server IDs (S01..) to model slugs")
    ap.add_argument("--user-sim", required=True, help="JSON output of blind User MCP simulation (U1-U5)")
    ap.add_argument("--admin-sim", required=True, help="JSON output of blind Admin MCP simulation (A1-A10)")
    ap.add_argument("--write", action="store_true", help="Persist `mcp_eval` directly into each review.json")
    args = ap.parse_args()

    usim = json.load(open(args.user_sim))
    asim = json.load(open(args.admin_sim))

    if args.review:
        rp = Path(args.review)
        rev = json.load(open(rp))
        slug = rev.get("meta", {}).get("model_slug") or rp.parent.parent.name
        u_entry = usim.get(slug) or (usim if "tasks" in usim else None)
        a_entry = asim.get(slug) or (asim if "tasks" in asim else None)
        res = score_submission(rev, u_entry, a_entry)
        if args.write:
            rev["mcp_eval"] = res
            json.dump(rev, open(rp, "w"), indent=2)
        print(json.dumps(res, indent=2))
        return

    if args.batch_dir:
        rev_map = {}
        if args.blind_map:
            bmap = json.load(open(args.blind_map))
            rev_map = {slug: sid for sid, slug in bmap.items() if not sid.startswith("BROKEN_")}
        rows = []
        for p in sorted(glob.glob(str(Path(args.batch_dir) / "*/review/review.json"))):
            rp = Path(p)
            slug = rp.parent.parent.name
            rev = json.load(open(rp))
            key = rev_map.get(slug, slug)
            res = score_submission(rev, usim.get(key), asim.get(key))
            if args.write:
                rev["mcp_eval"] = res
                json.dump(rev, open(rp, "w"), indent=2)
            u, a = res["user_mcp"], res["admin_mcp"]
            rows.append((round((u["score"] + a["score"]) / 2, 2), slug, u, a))
        rows.sort(reverse=True)
        print(f"{'Model':19s} | {'User MCP':>8s} | {'Admin MCP':>9s} | {'Avg':>5s} | {'Unused Tools (U / A)'}")
        print("-" * 80)
        for avg, slug, u, a in rows:
            print(f"{slug:19s} | {u['score']:8.2f} | {a['score']:9.2f} | {avg:5.2f} | {len(u['unused_tools'])}T,{len(u['unused_params'])}P / {len(a['unused_tools'])}T,{len(a['unused_params'])}P")
        return

    ap.error("Specify either --review or --batch-dir")


if __name__ == "__main__":
    main()
