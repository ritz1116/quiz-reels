"""Build the QuizNova Live web game into _site/.

Collects quiz.json from the repo's releases (tags quiz-YYYY-MM-DD and trend-YYYY-MM-DD-HHMM),
skips anything dated after today in India (quizzes are built a day ahead), and writes:
  _site/index.html, _site/fonts/*, _site/data/index.json, _site/data/<tag>.json

Usage:
  python tools/build_web.py                      # reads releases via the GitHub API (GITHUB_REPOSITORY, GH_TOKEN)
  python tools/build_web.py --from-dir DIR       # offline: DIR/<tag>/quiz.json (testing)
  python tools/build_web.py --inline OUT.html    # also write one self-contained page with the data inside (preview)
"""
import argparse, datetime, json, os, re, shutil, sys, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(HERE, "web")
TAG = re.compile(r"^(quiz|trend)-(\d{4}-\d{2}-\d{2})(?:-(\d{4}))?$")   # skips quiz-extra-*, quiz-test-*
KEEP = int(os.environ.get("WEB_KEEP", "60"))
SKIP_TOPICS = re.compile(r"ramayan|mahabharat", re.I)   # not shown in the game (global audience)
LAUNCH = os.environ.get("WEB_LAUNCH", "2026-11-26")   # QuizNova day 1; quiz numbers count days from here


def ist_today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).date().isoformat()


def api(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "quiznova-web"})
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if tok: req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def get_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent": "quiznova-web"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def clean(q, tag, date, kind):
    """Keep only what the game needs; drop anything malformed."""
    out = []
    for x in q.get("questions", []):
        opts = [str(o) for o in x.get("options", [])]
        a = x.get("answer")
        if x.get("text") and 2 <= len(opts) <= 4 and isinstance(a, int) and 0 <= a < len(opts):
            out.append({"text": str(x["text"]), "options": opts, "answer": a})
    if len(out) < 3 or SKIP_TOPICS.search(str(q.get("category", ""))):
        return None
    return {"id": tag, "date": date, "kind": kind, "category": str(q.get("category") or "Quiz")[:40],
            "title": str(q.get("title") or ""), "open_last": bool(q.get("open_last")), "questions": out}


def from_releases(today):
    repo = os.environ["GITHUB_REPOSITORY"]
    found, page = [], 1
    while page <= 5:
        rels = api(f"https://api.github.com/repos/{repo}/releases?per_page=100&page={page}")
        if not rels: break
        for r in rels:
            m = TAG.match(r["tag_name"])
            if not m or r.get("draft") or m.group(2) > today: continue
            if (r.get("name") or "").startswith("PENDING"): continue   # trend quiz held for review (TREND_MODE=review)
            asset = next((a for a in r.get("assets", []) if a["name"] == "quiz.json"), None)
            if asset: found.append((r["tag_name"], m.group(1), m.group(2), asset["browser_download_url"]))
        page += 1
    found.sort(key=lambda f: f[0], reverse=True)
    out = []
    for tag, kind, date, url in found[:KEEP]:
        try:
            q = clean(json.loads(get_bytes(url)), tag, date, kind)
            if q: out.append(q)
        except Exception as e:   # one bad release must not break the site
            print(f"skip {tag}: {e}", file=sys.stderr)
    return out


def from_dir(d, today):
    out = []
    for tag in sorted(os.listdir(d), reverse=True):
        m = TAG.match(tag)
        f = os.path.join(d, tag, "quiz.json")
        if m and m.group(2) <= today and os.path.exists(f):
            q = clean(json.load(open(f)), tag, m.group(2), m.group(1))
            if q: out.append(q)
    return out[:KEEP]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "_site"))
    ap.add_argument("--from-dir")
    ap.add_argument("--inline")
    ap.add_argument("--today", default=ist_today())
    a = ap.parse_args()

    quizzes = from_dir(a.from_dir, a.today) if a.from_dir else from_releases(a.today)
    # Newest first; on the same date a trend quiz (later tag) comes before the morning quiz.
    quizzes.sort(key=lambda q: (q["date"], q["kind"] == "trend", q["id"]), reverse=True)
    index = {"built": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "launch": LAUNCH,
             "quizzes": [{k: q[k] for k in ("id", "date", "kind", "category", "title")} | {"count": len(q["questions"])} for q in quizzes]}

    shutil.rmtree(a.out, ignore_errors=True)
    shutil.copytree(WEB, a.out)
    os.makedirs(os.path.join(a.out, "data"), exist_ok=True)
    json.dump(index, open(os.path.join(a.out, "data", "index.json"), "w"), ensure_ascii=False)
    for q in quizzes:
        json.dump(q, open(os.path.join(a.out, "data", q["id"] + ".json"), "w"), ensure_ascii=False)
    open(os.path.join(a.out, ".nojekyll"), "w").close()
    print(f"built {len(quizzes)} quizzes (today {a.today}); newest: {quizzes[0]['id'] if quizzes else 'none'}")

    if a.inline:
        data = {"index.json": index} | {q["id"] + ".json": q for q in quizzes}
        html = open(os.path.join(WEB, "index.html"), encoding="utf-8").read()
        inject = "<script>window.QUIZNOVA_DATA = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";</script>\n"
        html = html.replace("<script>\n(() => {", inject + "<script>\n(() => {", 1)
        open(a.inline, "w", encoding="utf-8").write(html)
        print("inline preview:", a.inline)


if __name__ == "__main__":
    main()
