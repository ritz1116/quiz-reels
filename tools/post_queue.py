"""Post queued videos whose post_on date (IST) has arrived.

Each data/queue/*.json holds: file, tag, title, description, ig_caption, privacy, post_on (YYYY-MM-DD, IST),
and optionally post_at (HH:MM, IST): the video waits until that time on its post_on day,
and platforms: "both" (default), "yt" (YouTube only) or "ig" (Instagram + Facebook only).
A video counts as posted once its GitHub release tag exists, so re-runs never post twice.
All due videos are posted, 90 seconds apart; spread post_on dates to post one per day.
"""
import glob, json, os, subprocess, sys, datetime, time, urllib.request

repo = os.environ["GITHUB_REPOSITORY"]
hook = os.environ.get("MAKE_YT_WEBHOOK", "")
now_ist = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
today = now_ist.date().isoformat()
now_hm = now_ist.strftime("%H:%M")

def release_exists(tag):
    return subprocess.run(["gh", "release", "view", tag, "--repo", repo], capture_output=True).returncode == 0

posted = 0
for path in sorted(glob.glob("data/queue/*.json")):
    q = json.load(open(path))
    if q.get("post_on", "9999") > today or (q.get("post_on") == today and q.get("post_at", "00:00") > now_hm) or release_exists(q["tag"]):
        continue
    if not hook:
        sys.exit("MAKE_YT_WEBHOOK secret is not set")
    if posted:
        time.sleep(90)
    subprocess.run(["cp", q["file"], "quiz.mp4"], check=True)
    subprocess.run(["gh", "release", "create", q["tag"], "quiz.mp4", "--repo", repo, "--title", q["tag"],
                    "--notes", f"Queued post: {q['title']}"], check=True)
    payload = dict(video_url=f"https://github.com/{repo}/releases/download/{q['tag']}/quiz.mp4", title=q["title"],
                   description=q["description"], ig_caption=q["ig_caption"], privacy=q["privacy"], platforms=q.get("platforms", "both"))
    req = urllib.request.Request(hook, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    print(urllib.request.urlopen(req, timeout=120).read().decode())
    print(f"Posted {q['tag']} ({q['privacy']})")
    posted += 1
if not posted:
    print(f"Nothing due on {today}")
