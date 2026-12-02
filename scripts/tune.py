"""Apply feedback saved by the page, then write state/today.json for the run.

Usage: python scripts/tune.py <feedback_dir> <YYYY-MM-DD> [--data DIR]
  feedback_dir: folder of JSON docs exported from the artifact db
                (ArtifactData list collection "data/users/me" with out_dir).
                May be missing or empty; then only decay and quiz selection run.
"""
import json, sys, glob, os, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
DATA = os.path.abspath(next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--data"), None)
                       or os.environ.get("DAILY_BRIEF_DATA")
                       or os.path.join(os.path.dirname(ROOT), "daily-brief-data"))
DP = lambda *a: os.path.join(DATA, *a)
INTERVALS = [1, 3, 7, 21, 60]


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main():
    if not os.path.isfile(DP("profile.json")):
        sys.exit(f"No profile.json in data folder {DATA}. Pass --data or set DAILY_BRIEF_DATA.")
    fb_dir, today = sys.argv[1], sys.argv[2]
    tday = dt.date.fromisoformat(today)
    profile = load(DP("profile.json"), {})
    bank = load(DP("quiz-bank.json"), [])
    processed = load(DP("state", "processed.json"), {})
    lanes = {l["id"]: l for l in profile.get("lanes", [])}

    # Gentle decay toward 1.0 so no lane dies or dominates from old votes.
    for l in lanes.values():
        l["weight"] = round(l["weight"] + (1.0 - l["weight"]) * 0.02, 3)

    docs = []
    for f in glob.glob(os.path.join(fb_dir, "**", "*.json"), recursive=True):
        d = load(f, None)
        if isinstance(d, dict):
            body = d.get("data", d) if isinstance(d.get("data"), dict) else d
            docs.append((d.get("id") or os.path.splitext(os.path.basename(f))[0], body))

    changes = []
    for doc_id, d in docs:
        stamp = str(d.get("t", ""))
        if processed.get(doc_id) == stamp:
            continue
        processed[doc_id] = stamp
        kind = d.get("kind")
        lane = lanes.get(d.get("lane"))
        if kind == "fb" and lane:
            delta = 0.08 * (d.get("vote") or 0) + {"more": 0.05, "less": -0.05}.get(d.get("more"), 0)
            lane["weight"] = round(min(2.0, max(0.4, lane["weight"] + delta)), 3)
            if d.get("explore") and ((d.get("vote") or 0) > 0 or d.get("more") == "more"):
                profile.setdefault("candidate_topics", []).append(d.get("headline", ""))
            if (d.get("vote") or 0) < 0 and d.get("more") == "less":
                profile.setdefault("muted_topics", []).append(d.get("headline", ""))
            changes.append(f"{d.get('lane')}: {delta:+.2f} ({d.get('headline','')[:60]})")
        elif kind == "quiz":
            for q in bank:
                if q["id"] == d.get("qid"):
                    step = q.get("step", 0)
                    step = min(step + 1, len(INTERVALS) - 1) if d.get("correct") else 0
                    q["step"] = step
                    q["due"] = (tday + dt.timedelta(days=INTERVALS[step])).isoformat()
                    q["answered"] = q.get("answered", 0) + 1
                    q["correct"] = q.get("correct", 0) + (1 if d.get("correct") else 0)
        elif kind == "focus" and d.get("text"):
            notes = profile.setdefault("focus_notes", [])
            notes.append({"date": d.get("date"), "text": d["text"][:2000]})
            profile["focus_notes"] = notes[-4:]
        elif kind == "act" and d.get("done"):
            profile["actions_done"] = profile.get("actions_done", 0) + 1

    for key in ("candidate_topics", "muted_topics"):
        seen, out = set(), []
        for t in profile.get(key, []):
            if t and t not in seen:
                seen.add(t); out.append(t)
        profile[key] = out[-20:]

    due = sorted([q for q in bank if q.get("due", "9999") <= today],
                 key=lambda q: (q.get("due"), q.get("step", 0)))[:3]

    dump(DP("profile.json"), profile)
    dump(DP("quiz-bank.json"), bank)
    dump(DP("state", "processed.json"), processed)
    today_state = {
        "date": today,
        "lanes": [{k: l[k] for k in ("id", "name", "short", "weight")} for l in lanes.values()],
        "quiz_due": [{k: q[k] for k in ("id", "q", "choices", "answer", "explain", "from")} for q in due],
        "feedback_changes": changes,
        "focus_notes": profile.get("focus_notes", []),
        "candidate_topics": profile.get("candidate_topics", []),
        "muted_topics": profile.get("muted_topics", []),
    }
    dump(DP("state", "today.json"), today_state)
    print(json.dumps({"processed_docs": len(docs), "changes": changes, "quiz_due": len(due),
                      "weights": {l["id"]: l["weight"] for l in lanes.values()}}, indent=2))


if __name__ == "__main__":
    main()
