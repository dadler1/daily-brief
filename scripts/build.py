"""Render issues/<date>.json into out/index.html and update seen.json and quiz-bank.json.

Usage: python scripts/build.py <YYYY-MM-DD> [--no-state] [--data DIR]
"""
import json, sys, os, glob, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
DATA = os.path.abspath(next((sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--data"), None)
                       or os.environ.get("DAILY_BRIEF_DATA")
                       or os.path.join(os.path.dirname(ROOT), "daily-brief-data"))
DP = lambda *a: os.path.join(DATA, *a)
REQUIRED = ("id", "lane", "headline", "summary", "why", "source", "score")


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main():
    if not os.path.isfile(DP("profile.json")):
        sys.exit(f"No profile.json in data folder {DATA}. Pass --data or set DAILY_BRIEF_DATA.")
    date = sys.argv[1]
    issue = load(DP("issues", f"{date}.json"), None)
    if issue is None:
        sys.exit(f"issues/{date}.json not found")

    errors = []
    ids = set()
    for it in issue.get("items", []):
        missing = [k for k in REQUIRED if k not in it]
        if missing:
            errors.append(f"{it.get('id','?')}: missing {missing}")
        if not str(it.get("source", {}).get("url", "")).startswith("https://"):
            errors.append(f"{it.get('id','?')}: source url must be https")
        if it.get("id") in ids:
            errors.append(f"duplicate id {it.get('id')}")
        ids.add(it.get("id"))
        q = it.get("quiz")
        if q and not (isinstance(q.get("choices"), list) and 0 <= q.get("answer", -1) < len(q["choices"])):
            errors.append(f"{it.get('id')}: bad quiz")
    if errors:
        sys.exit("Issue failed checks:\n" + "\n".join(errors))

    # Archive: previous issues, newest first.
    archive = []
    for f in sorted(glob.glob(DP("issues", "*.json")), reverse=True):
        d = os.path.splitext(os.path.basename(f))[0]
        if d >= date:
            continue
        past = load(f, {})
        top = sorted(past.get("items", []), key=lambda i: -i.get("score", 0))[:6]
        archive.append({"date": d, "items": [{"headline": i["headline"], "url": i["source"]["url"]} for i in top]})
        if len(archive) >= 14:
            break
    issue["archive"] = archive
    issue["edition"] = len(glob.glob(DP("issues", "*.json")))
    issue.setdefault("profile_summary", load(DP("profile.json"), {}).get("summary", ""))

    payload = json.dumps(issue, ensure_ascii=False).replace("<", "\\u003c")
    with open(P("template", "index.html"), encoding="utf-8") as f:
        html = f.read().replace("__ISSUE_JSON__", payload)
    os.makedirs(P("out"), exist_ok=True)
    with open(P("out", "index.html"), "w", encoding="utf-8") as f:
        f.write(html)

    if "--no-state" not in sys.argv:
        seen = load(DP("seen.json"), {})
        cutoff = (dt.date.fromisoformat(date) - dt.timedelta(days=30)).isoformat()
        seen = {u: d for u, d in seen.items() if d >= cutoff}
        for it in issue["items"]:
            seen[it["source"]["url"]] = date
        dump(DP("seen.json"), seen)

        bank = load(DP("quiz-bank.json"), [])
        have = {q["id"] for q in bank}
        nxt = (dt.date.fromisoformat(date) + dt.timedelta(days=1)).isoformat()
        for it in issue["items"]:
            q = it.get("quiz")
            qid = f"{date}-{it['id']}"
            if q and qid not in have:
                bank.append({"id": qid, "q": q["q"], "choices": q["choices"], "answer": q["answer"],
                             "explain": q.get("explain", ""), "from": date, "due": nxt, "step": 0})
        dump(DP("quiz-bank.json"), bank[-300:])

    print(f"Built out/index.html for {date}: {len(issue['items'])} items, {len(issue.get('quiz', []))} quiz, "
          f"{len(issue.get('kpis', []))} kpis, {len(archive)} archived issues")


if __name__ == "__main__":
    main()
