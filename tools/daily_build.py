"""Build the daily sheet quiz a day ahead, so GitHub's late timer no longer decides when it posts.

For today and tomorrow (India time), if release quiz-<date> does not exist yet:
  generate the quiz (Google Sheet rows for that date, else auto-generated), render it, publish release quiz-<date>,
  and write data/schedule/<date>-am.json. A Make scenario ("QuizNova timer") reads that file at 07:55 IST
  and posts it through the posting webhook.
If today's quiz is only built after 07:55 IST (Make already looked), it is posted straight away instead.
"""
import datetime, json, os, subprocess, sys, urllib.request

repo = os.environ["GITHUB_REPOSITORY"]
hook = os.environ.get("MAKE_YT_WEBHOOK", "")
now = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
today = now.date()

def release_exists(tag):
    return subprocess.run(["gh", "release", "view", tag, "--repo", repo], capture_output=True).returncode == 0

def platforms(category):
    c = category.lower()
    if any(k in c for k in ("cricket", "movie", "music")): return "ig"          # works on Instagram, swiped away on YouTube
    if any(k in c for k in ("human body", "general knowledge", "current affairs")): return "yt"  # the reverse
    return "both"

built = []
for d in (today, today + datetime.timedelta(days=1)):
    tag = f"quiz-{d}"
    if release_exists(tag):
        print(tag, "already built"); continue
    out = f"out/{d}"; os.makedirs(out, exist_ok=True)
    env = dict(os.environ, QUIZ_DATE=str(d), QUIZ_RECORD="1", QUIZ_THEME=str(d.toordinal()),
               QUIZ_LAYOUT="card" if d.toordinal() % 2 == 0 else "list", QUIZ_TIGHT="1")
    subprocess.run([sys.executable, "generate_quiz.py", "--out", out], check=True, env=env)
    subprocess.run([sys.executable, "make_video.py", f"{out}/quiz.json", out], check=True, env=env)
    q = json.load(open(f"{out}/quiz.json"))
    notes = [f"Category: {q['category']}", "", q["caption"], " ".join(q.get("hashtags") or []), ""]
    notes += [f"{i}. {x['text']}  ->  {x['options'][x['answer']]}" for i, x in enumerate(q["questions"], 1)]
    open(f"{out}/notes.md", "w").write("\n".join(notes))
    subprocess.run(["gh", "release", "create", tag, f"{out}/quiz.mp4", f"{out}/quiz.json", f"{out}/verification.json",
                    "--repo", repo, "--title", tag, "--notes-file", f"{out}/notes.md"], check=True)
    tags = " ".join(q.get("hashtags") or [])
    payload = dict(video_url=f"https://github.com/{repo}/releases/download/{tag}/quiz.mp4",
                   title=f"{q['category']} Quiz: Can You Score 5/5? #Shorts"[:100],
                   description=q["caption"] + "\n\n" + tags + "\n\nComment your score from 1 to 5! New quiz every day - subscribe to QuizNova!",
                   ig_caption=q["caption"] + "\n\nFollow @itsquiznova for a new quiz every day!\n\n" + tags,
                   privacy="public", platforms=platforms(q["category"]))
    if d == today and now.strftime("%H:%M") >= "07:55":
        req = urllib.request.Request(hook, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        print("late build, posting now:", urllib.request.urlopen(req, timeout=120).read().decode())
    else:
        os.makedirs("data/schedule", exist_ok=True)
        json.dump(payload, open(f"data/schedule/{d}-am.json", "w"), indent=1, ensure_ascii=False)
        print(f"{tag} scheduled for 07:55 IST on {d} ({payload['platforms']})")
    built.append(str(d))
print("built:", built or "nothing")
