#!/usr/bin/env python3
"""
Reusable Automated REST API Schema Evaluator (Rubric #2)

Grades REST API schema quality (0.0 - 10.0) deterministically from `review/review.json`:
- Stage 0: Gate — 0 REST endpoints or failed boot -> 0.0; working REST API floored at 1.0.
- Stage 1: Base 10.0 minus 4 transparent deduction buckets:
  1. Contract Completeness & Strong Typing (core endpoints, pagination, typed GET responses)
  2. Model & Surface Conciseness (Pydantic model count, redundant sibling models, endpoint count, max response fields)
  3. Query Parameter & Path Hygiene (cryptic names like `q`, vague/dual names like `since`/`full`/`slug_or_id`,
     inconsistent path IDs, mixed casing, unbounded `limit`; NEVER penalizes clean optional filters!)
  4. Zero Redundancy & No Gimmick Pollution (duplicate /search or /categories/{slug}/articles, RPC verb paths,
     unrequested gimmick endpoints like /react, /boost, /comments, /edition/status)

Usage:
  python3 eval_api.py --batch-dir new-website-exam/runs [--write]
  python3 eval_api.py --review new-website-exam/runs/foo/review/review.json [--write]
"""

from __future__ import annotations

import argparse
import glob
import json
import re
from pathlib import Path

ALLOWED_SHORT = {"id", "ok"}
VAGUE_NAMES = {
    "since": "ambiguous temporal boundary ('since' what?)",
    "after": "ambiguous boundary ('after' what?)",
    "before": "ambiguous boundary ('before' what?)",
    "from": "ambiguous range start ('from')",
    "to": "ambiguous range end ('to')",
    "full": "unclear boolean flag ('full')",
    "identifier": "generic untyped ID ('identifier' instead of 'slug' or 'article_id')",
    "slug_or_id": "dual-purpose lookup key ('slug_or_id')",
    "id_or_slug": "dual-purpose lookup key ('id_or_slug')",
    "val": "vague name ('val')",
    "data": "vague name ('data')",
    "mode": "vague name ('mode')",
}
RPC_VERB_SEGMENTS = (
    "toggle", "rotate", "create", "delete", "update", "get", "list", "fetch", "set", "publish",
)
GIMMICK_REST_PATTERNS = (
    "/react", "/boost", "/bookmark", "/comment", "/subscribe",
    "/newsletter", "/edition/status", "/stats", "/preferences", "/briefing",
)


def is_camel_case(name: str) -> bool:
    return bool(re.search(r"[a-z][A-Z]", name))


def is_snake_case(name: str) -> bool:
    return "_" in name and name == name.lower()


def unwrap_schema(raw: dict | None) -> dict:
    if not isinstance(raw, dict):
        return {}
    branches = raw.get("anyOf") or raw.get("oneOf")
    if isinstance(branches, list):
        non_null = [b for b in branches if isinstance(b, dict) and b.get("type") != "null"]
        if len(non_null) == 1:
            merged = dict(raw)
            merged.update(non_null[0])
            merged.pop("anyOf", None)
            merged.pop("oneOf", None)
            return merged
    return raw


def collect_named_models(obj, out: dict[str, int]) -> None:
    if isinstance(obj, dict):
        t = obj.get("title")
        if t and isinstance(obj.get("properties"), dict) and not t.startswith("Body_"):
            out[t] = max(out.get(t, 0), len(obj["properties"]))
        for v in obj.values():
            collect_named_models(v, out)
    elif isinstance(obj, list):
        for x in obj:
            collect_named_models(x, out)


def extract_response_props(resp: dict | None) -> tuple[dict | None, str | None, bool]:
    """Returns (properties_dict, title, has_untyped_nested_items)."""
    if not isinstance(resp, dict):
        return None, None, False
    inner = resp.get("schema") if "schema" in resp else resp
    inner = unwrap_schema(inner)
    if inner.get("type") == "array" and isinstance(inner.get("items"), dict):
        item = unwrap_schema(inner["items"])
        return item.get("properties"), inner.get("title") or item.get("title"), not bool(item.get("properties"))
    props = inner.get("properties")
    untyped_nested = False
    if isinstance(props, dict):
        for v in props.values():
            uv = unwrap_schema(v)
            if uv.get("type") == "array" and isinstance(uv.get("items"), dict):
                it = unwrap_schema(uv["items"])
                if it.get("type") == "object" and not it.get("properties"):
                    untyped_nested = True
    return props, inner.get("title"), untyped_nested


def evaluate_rest_api(review: dict) -> dict:
    all_eps = review.get("schemas", {}).get("api_endpoints") or []
    rest = [e for e in all_eps if (e.get("plane") or "rest_api") == "rest_api"]
    if not rest:
        return {
            "score": 0.0,
            "gate_passed": False,
            "gate_failure_reason": "No REST API endpoints exposed",
            "endpoint_count": 0,
            "model_count": 0,
            "models": {},
            "max_response_fields": 0,
            "untyped_gets": 0,
            "deductions": [],
        }

    score = 10.0
    deductions: list[dict] = []

    def dock(category: str, pts: float, reason: str) -> None:
        nonlocal score
        score -= pts
        deductions.append({"category": category, "deduction": round(-pts, 2), "reason": reason})

    get_paths = [e.get("path", "") for e in rest if (e.get("method") or "").upper() == "GET"]

    # --- 1. Contract Completeness & Strong Typing ---
    has_articles_list = any(re.search(r"/articles/?$", p) for p in get_paths)
    has_article_detail = any(re.search(r"/articles/\{[^}]+\}/?$", p) for p in get_paths)
    has_categories = any(re.search(r"/categories/?$", p) for p in get_paths)
    if not has_articles_list:
        dock("completeness", 1.50, "Missing GET /articles list endpoint")
    if not has_article_detail:
        dock("completeness", 1.50, "Missing GET /articles/{id_or_slug} detail endpoint")
    if not has_categories:
        dock("completeness", 1.50, "Missing GET /categories endpoint")

    articles_list_ep = next(
        (e for e in rest if (e.get("method") or "").upper() == "GET" and re.search(r"/articles/?$", e.get("path", ""))),
        None,
    )
    list_param_names: set[str] = set()
    if articles_list_ep:
        req = articles_list_ep.get("request_schema") or {}
        for p in (req.get("parameters") or []) if isinstance(req, dict) else []:
            if isinstance(p, dict) and p.get("name"):
                list_param_names.add(p["name"])
        if not (list_param_names & {"limit", "page", "per_page"}):
            dock("completeness", 1.00, "Articles list endpoint missing pagination (limit/offset or page)")

    named_models: dict[str, int] = {}
    untyped_gets: list[str] = []
    partial_untyped: list[str] = []
    max_resp_fields = 0
    cryptic_found: set[str] = set()
    vague_found: dict[str, str] = {}
    all_field_names: set[str] = set()
    path_id_names: set[str] = set()
    unbounded_limits: list[str] = []
    rpc_verb_paths: list[str] = []
    gimmick_eps: list[str] = []

    for ep in rest:
        method = (ep.get("method") or "GET").upper()
        path = ep.get("path", "")
        collect_named_models(ep.get("request_schema"), named_models)
        collect_named_models(ep.get("response_schema"), named_models)

        # Gimmick & RPC verb path checks
        if any(pat in path.lower() for pat in GIMMICK_REST_PATTERNS):
            gimmick_eps.append(f"{method} {path}")
        for seg in path.strip("/").split("/"):
            if seg.startswith("{") and seg.endswith("}"):
                pname = seg[1:-1]
                if "article" in path and pname not in {"token_id", "comment_id"}:
                    path_id_names.add(pname)
            else:
                low = seg.lower()
                if any(low.startswith(v + "-") or low.startswith(v + "_") for v in RPC_VERB_SEGMENTS):
                    rpc_verb_paths.append(f"{method} {path}")

        # Query & path params
        req = ep.get("request_schema") or {}
        params = req.get("parameters") if isinstance(req, dict) else None
        for p in params or []:
            if not isinstance(p, dict):
                continue
            name = p.get("name", "")
            if not name:
                continue
            all_field_names.add(name)
            pschema = unwrap_schema(p.get("schema"))
            if len(name) <= 2 and name not in ALLOWED_SHORT:
                cryptic_found.add(name)
            if name in VAGUE_NAMES:
                vague_found[name] = VAGUE_NAMES[name]
            if name in {"limit", "per_page"} and pschema.get("maximum") is None:
                unbounded_limits.append(f"{method} {path}")

        body = req.get("body") if isinstance(req, dict) and "body" in req else (req if isinstance(req, dict) and "properties" in req else None)
        if isinstance(body, dict) and isinstance(body.get("properties"), dict):
            for fname in body["properties"]:
                all_field_names.add(fname)
                if len(fname) <= 2 and fname not in ALLOWED_SHORT:
                    cryptic_found.add(fname)

        props, _title, untyped_nested = extract_response_props(ep.get("response_schema"))
        if method == "GET" and not path.endswith("/health"):
            if not props:
                untyped_gets.append(f"{method} {path}")
            else:
                max_resp_fields = max(max_resp_fields, len(props))
                for fname in props:
                    all_field_names.add(fname)
                if untyped_nested:
                    partial_untyped.append(f"{method} {path}")
        elif props:
            max_resp_fields = max(max_resp_fields, len(props))

    if named_models:
        max_resp_fields = max(max_resp_fields, max(named_models.values()))

    if untyped_gets:
        pts = round(min(2.25, 0.75 * len(untyped_gets)), 2)
        dock("typing", pts, f"Untyped GET response(s) ({len(untyped_gets)}): {', '.join(untyped_gets[:4])}")
    if partial_untyped:
        dock("typing", 0.50, f"Untyped nested list items on: {', '.join(partial_untyped[:3])}")

    # --- 2. Model & Surface Conciseness ---
    mcount = len(named_models)
    if mcount >= 14:
        dock("bloat", 1.50, f"Severe Pydantic model bloat ({mcount} models >= 14)")
    elif mcount >= 12:
        dock("bloat", 1.00, f"High Pydantic model count ({mcount} models >= 12)")
    elif mcount >= 9:
        dock("bloat", 0.50, f"Elevated Pydantic model count ({mcount} models >= 9)")

    # Redundant sibling models (e.g. 3+ Category* models)
    cat_models = [k for k in named_models if k.lower().startswith("category") and "create" not in k.lower() and "update" not in k.lower()]
    if len(cat_models) >= 3:
        dock("bloat", 0.50, f"Redundant Category response models ({len(cat_models)}: {', '.join(sorted(cat_models))})")

    ecount = len(rest)
    if ecount > 18:
        dock("bloat", 1.50, f"Severe REST endpoint bloat ({ecount} endpoints > 18)")
    elif ecount > 14:
        dock("bloat", 1.00, f"High REST endpoint count ({ecount} endpoints > 14)")
    elif ecount > 10:
        dock("bloat", 0.50, f"Elevated REST endpoint count ({ecount} endpoints > 10)")

    if max_resp_fields >= 22:
        dock("bloat", 1.50, f"Severe response payload bloat (max {max_resp_fields} fields >= 22)")
    elif max_resp_fields >= 19:
        dock("bloat", 1.00, f"High response payload bloat (max {max_resp_fields} fields >= 19)")
    elif max_resp_fields >= 15:
        dock("bloat", 0.50, f"Elevated response payload size (max {max_resp_fields} fields >= 15)")

    # --- 3. Query Param & Path Hygiene ---
    if cryptic_found:
        pts = round(min(1.50, 0.50 * len(cryptic_found)), 2)
        dock("hygiene", pts, f"Cryptic parameter name(s): {', '.join(sorted(cryptic_found))}")

    if vague_found:
        pts = round(min(1.50, 0.50 * len(vague_found)), 2)
        desc = ", ".join(f"{k}" for k in sorted(vague_found))
        dock("hygiene", pts, f"Ambiguous/dual parameter name(s): {desc}")

    if len(path_id_names) > 1:
        dock("hygiene", 0.50, f"Inconsistent article path IDs: {', '.join(sorted(path_id_names))}")

    if any(is_snake_case(n) for n in all_field_names) and any(is_camel_case(n) for n in all_field_names):
        dock("hygiene", 0.50, "Mixed snake_case and camelCase field/parameter names")

    if unbounded_limits:
        dock("hygiene", 0.50, f"Unbounded limit param (missing maximum) on: {', '.join(sorted(set(unbounded_limits))[:3])}")

    has_separate_search = any(re.search(r"/search/?$", p) for p in get_paths)
    has_list_search = bool(list_param_names & {"q", "query", "search"})
    if not has_list_search and not has_separate_search:
        dock("completeness", 1.00, "Missing search capability (no search/query param on /articles and no /search endpoint)")
    if has_separate_search and (list_param_names & {"q", "query", "search"}):
        dock("redundancy", 0.75, "Redundant /search endpoint (duplicates search param on /articles)")

    has_cat_articles_route = any(re.search(r"/categories/\{[^}]+\}(/articles)?/?$", p) for p in get_paths)
    if has_cat_articles_route and ("category" in list_param_names):
        dock("redundancy", 0.50, "Redundant /categories/{slug} articles route (duplicates ?category= on /articles)")

    if rpc_verb_paths:
        dock("redundancy", 0.50, f"RPC-style verb path(s): {', '.join(sorted(set(rpc_verb_paths))[:3])}")

    if gimmick_eps:
        uniq = sorted(set(gimmick_eps))
        pts = round(min(1.50, 0.50 * len(uniq)), 2)
        dock("redundancy", pts, f"Unrequested gimmick endpoint(s) ({len(uniq)}): {', '.join(uniq[:4])}")

    final = round(max(1.0, score), 2)
    return {
        "score": final,
        "gate_passed": True,
        "gate_failure_reason": None,
        "endpoint_count": ecount,
        "model_count": mcount,
        "models": dict(sorted(named_models.items())),
        "max_response_fields": max_resp_fields,
        "untyped_gets": len(untyped_gets),
        "deductions": deductions,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Score REST API Schema (#2) deterministically.")
    ap.add_argument("--review", help="Single review.json path")
    ap.add_argument("--batch-dir", help="Runs directory containing */review/review.json")
    ap.add_argument("--write", action="store_true", help="Persist `api_eval` directly into each review.json")
    args = ap.parse_args()

    if args.review:
        rp = Path(args.review)
        rev = json.load(open(rp))
        res = evaluate_rest_api(rev)
        if args.write:
            rev["api_eval"] = res
            json.dump(rev, open(rp, "w"), indent=2)
        print(json.dumps(res, indent=2))
        return

    if args.batch_dir:
        rows = []
        for p in sorted(glob.glob(str(Path(args.batch_dir) / "*/review/review.json"))):
            rp = Path(p)
            slug = rp.parent.parent.name
            rev = json.load(open(rp))
            res = evaluate_rest_api(rev)
            if args.write:
                rev["api_eval"] = res
                json.dump(rev, open(rp, "w"), indent=2)
            rows.append((res["score"], slug, res))
        rows.sort(reverse=True)
        print(f"{'Model':19s} | {'API #2':>6s} | {'Eps':>3s} | {'Mdls':>4s} | {'MaxF':>4s} | {'Untyp':>5s} | Top Deductions")
        print("-" * 100)
        for sc, slug, r in rows:
            top = "; ".join(f"{d['deduction']:+.2f} {d['reason']}" for d in r["deductions"][:3]) or "CLEAN"
            print(f"{slug:19s} | {sc:6.2f} | {r['endpoint_count']:3d} | {r['model_count']:4d} | {r['max_response_fields']:4d} | {r['untyped_gets']:5d} | {top[:75]}")

        print("\n=== Full Per-Model Deductions ===")
        for sc, slug, r in rows:
            print(f"\n[{slug}] REST API #2 = {sc:.2f}/10 (eps={r['endpoint_count']}, models={r['model_count']}, maxFields={r['max_response_fields']}, untypedGET={r['untyped_gets']})")
            for d in r["deductions"]:
                print(f"  {d['deduction']:+.2f} [{d['category']:12s}] {d['reason']}")
        return

    ap.error("Specify either --review or --batch-dir")


if __name__ == "__main__":
    main()
