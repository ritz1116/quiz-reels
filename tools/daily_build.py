"""Build the day's 07:55 post a day ahead, so GitHub's late timer no longer decides when it posts.

For today and tomorrow (India time), if nothing is built for that date yet:
  - quiz days: generate the quiz (Google Sheet rows for that date, else auto-generated), render it, release quiz-<date>;
  - puzzle days (every other day from 9 Dec, alternating Find it / Emoji): render the puzzle, release puzzle-<date>;
  then write data/schedule/<date>-am.json. The Make scenario "QuizNova timer 07:55" posts that file at 07:55 IST.
If today's post is only built after 07:55 IST (Make already looked), it is posted straight away instead.
"""
import datetime, json, os, subprocess, sys, urllib.request

repo = os.environ["GITHUB_REPOSITORY"]
hook = os.environ.get("MAKE_YT_WEBHOOK", "")
now = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
today = now.date()
PUZZLE_START = datetime.date(2026, 12, 9)   # from here, every other day posts a puzzle instead of the sheet quiz

def release_exists(tag):
    return subprocess.run(["gh", "release", "view", tag, "--repo", repo], capture_output=True).returncode == 0

def platforms(category):
    c = category.lower()
    if any(k in c for k in ("cricket", "movie", "music")): return "ig"          # works on Instagram, swiped away on YouTube
    if any(k in c for k in ("general knowledge", "current affairs")): return "yt"  # the reverse
    return "both"

def puzzle_for(d):
    """None on quiz days; else (script, K): puzzle days alternate Find it / Emoji, K picks fresh content."""
    if d < PUZZLE_START or (d - PUZZLE_START).days % 2: return None
    n = (d - PUZZLE_START).days // 2
    # Find it #0 (panda / 69 / Q) was posted by hand on 6 Dec, so the automatic Find it series starts at #1
    return ("findit.py", n // 2 + 1) if n % 2 == 0 else ("emojiguess.py", n // 2)

def schedule(d, payload, tag):
    if d == today and now.strftime("%H:%M") >= "07:55":
        req = urllib.request.Request(hook, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        print("late build, posting now:", urllib.request.urlopen(req, timeout=120).read().decode())
    else:
        os.makedirs("data/schedule", exist_ok=True)
        json.dump(payload, open(f"data/schedule/{d}-am.json", "w"), indent=1, ensure_ascii=False)
        print(f"{tag} scheduled for 07:55 IST on {d} ({payload['platforms']})")

def build_puzzle(d, script, k):
    tag = f"puzzle-{d}"; out = os.path.abspath(f"out/{d}")
    subprocess.run([sys.executable, script], check=True, cwd="puzzles", env=dict(os.environ, PUZZLE_OUT=out, PUZZLE_K=str(k)))
    m = json.load(open(f"{out}/meta.json"))
    note = f"{script} #{k}" + (f" - open answer: {m['open_answer']}" if m.get("open_answer") else "")
    subprocess.run(["gh", "release", "create", tag, f"{out}/puzzle.mp4", f"{out}/meta.json", "--repo", repo, "--title", tag, "--notes", note], check=True)
    tags = " ".join(m["hashtags"])
    schedule(d, dict(video_url=f"https://github.com/{repo}/releases/download/{tag}/puzzle.mp4", title=m["title"][:100],
                     description=m["caption"] + "\n\n" + tags + "\n\nNew brain teaser every other day - subscribe to QuizNova!",
                     ig_caption=m["caption"] + "\n\nFollow @itsquiznova for daily brain teasers!\n\n" + tags,
                     privacy="public", platforms="both"), tag)

def build_quiz(d):
    tag = f"quiz-{d}"; out = f"out/{d}"; os.makedirs(out, exist_ok=True)
    env = dict(os.environ, QUIZ_DATE=str(d), QUIZ_RECORD="1", QUIZ_THEME=str(d.toordinal()),
               QUIZ_LAYOUT="card" if d.toordinal() % 2 == 0 else "list", QUIZ_TIGHT="1")
    subprocess.run([sys.executable, "generate_quiz.py", "--out", out], check=True, env=env)
    subprocess.run([sys.executable, "make_video.py", f"{out}/quiz.json", out], check=True, env=env)
    q = json.load(open(f"{out}/quiz.json")); n = len(q["questions"])
    notes = [f"Category: {q['category']}", "", q["caption"], " ".join(q.get("hashtags") or []), ""]
    notes += [f"{i}. {x['text']}  ->  {x['options'][x['answer']]}" for i, x in enumerate(q["questions"], 1)]
    open(f"{out}/notes.md", "w").write("\n".join(notes))
    subprocess.run(["gh", "release", "create", tag, f"{out}/quiz.mp4", f"{out}/quiz.json", f"{out}/verification.json",
                    "--repo", repo, "--title", tag, "--notes-file", f"{out}/notes.md"], check=True)
    tags = " ".join(q.get("hashtags") or [])
    schedule(d, dict(video_url=f"https://github.com/{repo}/releases/download/{tag}/quiz.mp4",
                     title=f"{q['category']} Quiz: Can You Score {n}/{n}? #Shorts"[:100],
                     description=q["caption"] + "\n\n" + tags + "\n\nNew quiz every day - subscribe to QuizNova!",
                     ig_caption=q["caption"] + "\n\nFollow @itsquiznova for a new quiz every day!\n\n" + tags,
                     privacy="public", platforms=platforms(q["category"])), tag)

# dates listed in data/rebuild.txt are rebuilt once (old release deleted), e.g. after a change to how videos look
rb = "data/rebuild.txt"
if os.path.exists(rb):
    for line in open(rb).read().split():
        for tag in (f"quiz-{line}", f"puzzle-{line}"):
            if release_exists(tag):
                subprocess.run(["gh", "release", "delete", tag, "--repo", repo, "--yes", "--cleanup-tag"], check=True); print("deleted", tag, "to rebuild")
    os.remove(rb)

built = []
for d in (today, today + datetime.timedelta(days=1)):
    if release_exists(f"quiz-{d}") or release_exists(f"puzzle-{d}"):
        print(d, "already built"); continue
    pz = puzzle_for(d)
    if pz: build_puzzle(d, *pz)
    else: build_quiz(d)
    built.append(str(d))
print("built:", built or "nothing")
