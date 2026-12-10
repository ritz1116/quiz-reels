"""Schedule queued videos for the 12:25 IST slot.

Each data/queue/*.json holds: file, tag, title, description, ig_caption, privacy, post_on (YYYY-MM-DD, IST),
and optionally platforms: "both" (default), "yt" (YouTube only), "ig" (Instagram + Facebook only) or "ytig" (YouTube + Instagram).
"now": true posts it straight away (once) instead of at 12:25; "video_url" reuses an already published video instead of "file".
For every item due today or later this publishes release <tag> with the video and writes
data/schedule/<post_on>-noon.json; the Make scenario "QuizNova timer" posts that file at about 12:25 IST.
One queued video per day. An item for today found only after 12:25 IST is posted straight away.
"""
import glob, json, os, subprocess, sys, datetime, urllib.request

repo = os.environ["GITHUB_REPOSITORY"]
hook = os.environ.get("MAKE_YT_WEBHOOK", "")
now_ist = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
today = now_ist.date().isoformat()

def release_exists(tag):
    return subprocess.run(["gh", "release", "view", tag, "--repo", repo], capture_output=True).returncode == 0

os.makedirs("data/schedule", exist_ok=True)
for path in sorted(glob.glob("data/queue/*.json")):
    q = json.load(open(path))
    day = q.get("post_on", "")
    slot = f"data/schedule/{day}-noon.json"
    if q.get("now"):  # one-off: post straight away, once
        done = f"data/schedule/posted-{q['tag']}.json"
        if day != today or os.path.exists(done): continue
        url = q.get("video_url")
        if not url:
            subprocess.run(["cp", q["file"], "quiz.mp4"], check=True)
            if not release_exists(q["tag"]):
                subprocess.run(["gh", "release", "create", q["tag"], "quiz.mp4", "--repo", repo, "--title", q["tag"], "--notes", q["title"]], check=True)
            url = f"https://github.com/{repo}/releases/download/{q['tag']}/quiz.mp4"
        payload = dict(video_url=url, title=q["title"], description=q["description"], ig_caption=q["ig_caption"],
                       privacy=q["privacy"], platforms=q.get("platforms", "both"))
        req = urllib.request.Request(hook, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        print(q["tag"], "posting now:", urllib.request.urlopen(req, timeout=120).read().decode())
        json.dump(payload, open(done, "w"), indent=1, ensure_ascii=False); continue
    if day < today or release_exists(q["tag"]):
        continue
    if os.path.exists(slot):
        print(f"WARNING {path}: {day} already has a queued video; give it another post_on date"); continue
    subprocess.run(["cp", q["file"], "quiz.mp4"], check=True)
    subprocess.run(["gh", "release", "create", q["tag"], "quiz.mp4", "--repo", repo, "--title", q["tag"],
                    "--notes", f"Queued post for {day}: {q['title']}"], check=True)
    payload = dict(video_url=f"https://github.com/{repo}/releases/download/{q['tag']}/quiz.mp4", title=q["title"],
                   description=q["description"], ig_caption=q["ig_caption"], privacy=q["privacy"],
                   platforms=q.get("platforms", "both"))
    if day == today and now_ist.strftime("%H:%M") >= "12:25":
        if not hook: sys.exit("MAKE_YT_WEBHOOK secret is not set")
        req = urllib.request.Request(hook, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        print("late, posting now:", urllib.request.urlopen(req, timeout=120).read().decode())
    else:
        json.dump(payload, open(slot, "w"), indent=1, ensure_ascii=False)
        print(f"{q['tag']} scheduled for 12:25 IST on {day} ({payload['platforms']})")
