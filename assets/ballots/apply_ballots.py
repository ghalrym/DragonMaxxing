#!/usr/bin/env python3
"""Average all judge ballots in assets/ballots/*.json and update benchmark-data.js, index.html, and News Exam reports."""
import glob
import json
import os
import re
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BALLOTS_DIR = os.path.join(ROOT, "assets", "ballots")
BENCHMARK_JS = os.path.join(ROOT, "assets", "benchmark-data.js")
INDEX_HTML = os.path.join(ROOT, "index.html")
NEWS_EXAM_DIR = os.path.join(ROOT, "new-website-exam")
NEWS_RUNS_DIR = os.path.join(NEWS_EXAM_DIR, "runs")
REPORT_TEMPLATE = os.path.join(NEWS_EXAM_DIR, "report-template.html")


def fmt_score(val: float) -> str:
    r = round(val, 2)
    if abs(r - round(r)) < 1e-9:
        return str(int(round(r)))
    return f"{r:.2f}".rstrip("0").rstrip(".")


def load_averaged_scores():
    files = sorted(glob.glob(os.path.join(BALLOTS_DIR, "*.json")))
    if not files:
        raise SystemExit("No ballot JSON files found in assets/ballots/")

    votes = {
        "dragon": defaultdict(list),
        "song": defaultdict(list),
        "website": defaultdict(list),
        "newsExam": defaultdict(list),
        "newsExamAesthetic": defaultdict(list),
        "newsExamAdminUx": defaultdict(list),
        "newsExamUserUx": defaultdict(list),
    }
    voters = []
    for path in files:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        ballots = data.get("ballots") if isinstance(data.get("ballots"), list) else [data]
        for b in ballots:
            voters.append(b.get("voter", os.path.basename(path)))
            scores = b.get("scores", {})
            for cat in ("dragon", "song", "website", "newsExam", "newsExamAesthetic", "newsExamAdminUx", "newsExamUserUx"):
                cat_scores = scores.get(cat) or {}
                for mid, val in cat_scores.items():
                    if isinstance(val, (int, float)):
                        votes[cat][mid].append(float(val))
            # Fallback to breakdowns.newsExam if flat sub-score maps are omitted
            nb = (scores.get("breakdowns") or {}).get("newsExam") or {}
            for mid, bd in nb.items():
                if not isinstance(bd, dict):
                    continue
                if mid not in (scores.get("newsExamAesthetic") or {}) and isinstance(bd.get("aesthetic"), (int, float)):
                    votes["newsExamAesthetic"][mid].append(float(bd["aesthetic"]))
                if mid not in (scores.get("newsExamAdminUx") or {}) and isinstance(bd.get("adminUx"), (int, float)):
                    votes["newsExamAdminUx"][mid].append(float(bd["adminUx"]))
                if mid not in (scores.get("newsExamUserUx") or {}) and isinstance(bd.get("userUx"), (int, float)):
                    votes["newsExamUserUx"][mid].append(float(bd["userUx"]))

    averaged = {}
    for cat, buckets in votes.items():
        averaged[cat] = {
            mid: round(sum(vals) / len(vals), 2)
            for mid, vals in buckets.items()
            if vals
        }
    return voters, averaged


def update_section_scores(text: str, start_marker: str, end_marker: str, score_map: dict, mode: str):
    """Update numeric score fields within [start_marker, end_marker] for exact model IDs."""
    s_idx = text.index(start_marker)
    e_idx = text.index(end_marker, s_idx)
    section = text[s_idx:e_idx]
    updated_ids = set()

    if mode == "array":
        pattern = re.compile(
            r'((?:"id"|id)\s*:\s*"([^"]+)"[^{}]*?(?:"score"|score)\s*:\s*)(null|-?\d+(?:\.\d+)?)([^{}]*?(?:"status"|status)\s*:\s*)"(unscored|scored)"'
        )

        def repl(m):
            prefix, mid, old_val, mid_part, old_status = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
            if mid in score_map:
                updated_ids.add(mid)
                return f'{prefix}{fmt_score(score_map[mid])}{mid_part}"scored"'
            return m.group(0)

        new_section = pattern.sub(repl, section)
    elif mode == "object":
        pattern = re.compile(
            r'("([^"]+)"\s*:\s*\{[^{}]*?"score"\s*:\s*)(null|-?\d+(?:\.\d+)?)([^{}]*?"status"\s*:\s*)"(unscored|scored)"'
        )

        def repl(m):
            prefix, mid, old_val, mid_part, old_status = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
            if mid in score_map:
                updated_ids.add(mid)
                return f'{prefix}{fmt_score(score_map[mid])}{mid_part}"scored"'
            return m.group(0)

        new_section = pattern.sub(repl, section)
    else:
        raise ValueError(mode)

    missing = sorted(set(score_map.keys()) - updated_ids)
    if missing:
        raise RuntimeError(f"Failed to update IDs in {start_marker}: {missing}")
    return text[:s_idx] + new_section + text[e_idx:], len(updated_ids)


def update_news_exam_reviews_and_data(bjs: str, avg: dict):
    """Persist human_scores into review.json, rebuild report.html, and update NEWS_EXAMS in benchmark-data.js."""
    news_scores = avg.get("newsExam") or {}
    if not news_scores:
        return bjs, 0

    with open(REPORT_TEMPLATE, "r", encoding="utf-8") as f:
        template = f.read()

    # Parse existing NEWS_EXAMS JSON object from benchmark-data.js
    marker_start = "  const NEWS_EXAMS = "
    marker_end = ";\n  for (const k of Object.keys(NEWS_EXAMS))"
    s_idx = bjs.index(marker_start) + len(marker_start)
    e_idx = bjs.index(marker_end, s_idx)
    news_exams = json.loads(bjs[s_idx:e_idx])

    updated = 0
    for mid, entry in news_exams.items():
        if mid not in news_scores:
            continue
        aes = avg["newsExamAesthetic"].get(mid)
        adm = avg["newsExamAdminUx"].get(mid)
        usr = avg["newsExamUserUx"].get(mid)
        human_avg = news_scores[mid]

        # Update review.json and rebuild report.html
        rev_path = os.path.join(NEWS_RUNS_DIR, mid, "review", "review.json")
        rep_path = os.path.join(NEWS_RUNS_DIR, mid, "review", "report.html")
        if os.path.exists(rev_path):
            with open(rev_path, "r", encoding="utf-8") as f:
                rev = json.load(f)
            rev["human_scores"] = {
                "aesthetics": aes,
                "admin_ux": adm,
                "user_ux": usr,
            }
            with open(rev_path, "w", encoding="utf-8") as f:
                json.dump(rev, f, indent=2)
                f.write("\n")

            payload = json.dumps(rev, ensure_ascii=False, indent=2).replace("</", "<\\/")
            html = re.sub(
                r'(<script id="review-data" type="application/json">\s*)[\s\S]*?(\s*</script>)',
                lambda m: m.group(1) + payload + m.group(2),
                template,
                count=1,
            )
            with open(rep_path, "w", encoding="utf-8") as f:
                f.write(html)

            # Compute exact 11-dimension overall score from review.json
            agent_vals = [
                rev["api_eval"]["score"],
                rev["mcp_eval"]["user_mcp"]["score"],
                rev["mcp_eval"]["admin_mcp"]["score"],
                rev["functional"]["score"],
                rev["architecture"]["score"],
                rev["security"]["user_mcp"]["score"],
                rev["security"]["admin_mcp"]["score"],
                rev["security"]["overall"]["score"],
            ]
            agent_avg = round(sum(agent_vals) / len(agent_vals), 2)
            human_vals = [v for v in (aes, adm, usr) if isinstance(v, (int, float))]
            if len(human_vals) == 3:
                overall = round((sum(agent_vals) + sum(human_vals)) / (len(agent_vals) + len(human_vals)), 2)
                human_avg = round(sum(human_vals) / 3.0, 2)
            else:
                overall = round((sum(agent_vals) + human_avg * 3.0) / 11.0, 2)
        else:
            agent_avg = entry.get("agentScore") or 0.0
            overall = round((agent_avg * 8.0 + human_avg * 3.0) / 11.0, 2)

        # Rebuild entry with clean field ordering
        new_entry = {
            "title": entry["title"],
            "report": entry["report"],
            "reviewJson": entry["reviewJson"],
            "preview": entry["preview"],
            "score": overall,
            "humanScore": human_avg,
            "humanBreakdown": {
                "aesthetic": aes,
                "adminUx": adm,
                "userUx": usr,
            },
            "agentScore": agent_avg,
            "agentBreakdown": entry["agentBreakdown"],
            "status": "scored",
            "date": entry["date"],
            "summary": entry["summary"],
        }
        news_exams[mid] = new_entry
        updated += 1

    formatted = json.dumps(news_exams, indent=4, ensure_ascii=True)
    # Indent lines 2..N by 2 spaces to match benchmark-data.js formatting
    indented = "\n".join(("  " + line if i > 0 else line) for i, line in enumerate(formatted.splitlines()))
    return bjs[:s_idx] + indented + bjs[e_idx:], updated


def main():
    voters, avg = load_averaged_scores()
    print(f"Loaded {len(voters)} judge ballot(s): {', '.join(voters)}")

    with open(BENCHMARK_JS, "r", encoding="utf-8") as f:
        bjs = f.read()

    bjs, n_d = update_section_scores(bjs, "const MODELS = [", "const SONGS = {", avg["dragon"], "array")
    bjs, n_s = update_section_scores(bjs, "const SONGS = {", "const WEBSITES = {", avg["song"], "object")
    bjs, n_w = update_section_scores(bjs, "const WEBSITES = {", "const NEWS_EXAMS = {", avg["website"], "object")
    bjs, n_n = update_news_exam_reviews_and_data(bjs, avg)

    with open(BENCHMARK_JS, "w", encoding="utf-8") as f:
        f.write(bjs)
    print(f"Updated benchmark-data.js: dragon={n_d}, song={n_s}, website={n_w}, newsExam={n_n}")

    with open(INDEX_HTML, "r", encoding="utf-8") as f:
        idx = f.read()

    idx, in_d = update_section_scores(idx, "const MODELS = [", "const SONGS = {", avg["dragon"], "array")
    idx, in_s = update_section_scores(idx, "const SONGS = {", "const WEBSITES =", avg["song"], "object")

    with open(INDEX_HTML, "w", encoding="utf-8") as f:
        f.write(idx)
    print(f"Updated index.html: dragon={in_d}, song={in_s} (websites & newsExams loaded live from benchmark-data.js)")


if __name__ == "__main__":
    main()
