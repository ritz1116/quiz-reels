"""Build each day's posts a day ahead, so GitHub's late timer no longer decides when they post.

Three slots a day, each posted by the Make scenario "QuizNova timer" from data/schedule/<date>-<slot>.json:
  am   07:55  the sheet quiz (every day; Google Sheet rows for that date, else auto-generated)  -> release quiz-<date>
  noon 12:25  a queued video if data/queue has one for that date, else the puzzle rotation
              (maths -> English -> science -> hard Find it; the last trap is answered in the next day's puzzle) -> puzzle-<date>
  eve  17:25  Saturday and Sunday only: a 30-question long landscape quiz for YouTube (puzzles/long_quiz.py) -> long-<date>
For today, a slot built up to 3 hours after its time is posted straight away; later than that it is skipped.
"""
import datetime, json, os, subprocess, sys, urllib.request

repo = os.environ["GITHUB_REPOSITORY"]
hook = os.environ.get("MAKE_YT_WEBHOOK", "")
now = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
today = now.date()
SERIES_START = datetime.date(2026, 12, 10)  # "Day 1 of 100 daily quizzes"
PUZZLE_START = datetime.date(2026, 12, 10)  # puzzles move to the 12:25 slot: one every day, alternating Find it / Emoji

def release_exists(tag):
    return subprocess.run(["gh", "release", "view", tag, "--repo", repo], capture_output=True).returncode == 0

def platforms(category):
    c = category.lower()
    if any(k in c for k in ("cricket", "movie", "music")): return "ig"          # works on Instagram, swiped away on YouTube
    if any(k in c for k in ("general knowledge", "current affairs")): return "yt"  # the reverse
    return "both"

ROTATION_START = datetime.date(2026, 12, 11)

ROTATION2_START = datetime.date(2026, 12, 16)

def puzzle_for(d):
    """12:25 rotation from 11 Dec: maths -> English -> science -> hard Find it, fresh content each time (K = series number).
    Before that, Find it every day (Find it #0-#2 were posted 6, 9 and 10 Dec)."""
    if d < ROTATION_START: return "findit.py", (d - PUZZLE_START).days + 2, ""
    if d >= datetime.date(2027, 1, 1):
        # 7-day rotation from 1 Jan 2027: two new games (Guess the Word by Emoji, Higher or Lower) join the proven ones;
        # English traps leave (33-198 views in late Dec). K continues each series where the 6-day rotation left it.
        # Would You Rather takes Myth or Fact's day (myth: 26-750 views; WYR is one of the highest-comment formats)
        # Spot the Difference (puzzles/spotdiff.py) added 30 Dec: one of the most repeated viral puzzle formats. 8-day cycle.
        order = ["emoji", "wyr", "science", "hl", "illusion", "spot", "findit", "maths"]
        base = {"emoji": 0, "wyr": 0, "science": 4, "hl": 0, "illusion": 3, "spot": 0, "findit": 7, "maths": 4}
        m = (d - datetime.date(2027, 1, 1)).days; kind = order[m % 8]; k = base[kind] + m // 8
        if kind == "findit": return ("findit.py", k, "")
        if kind == "spot": return ("spotdiff.py", k, "")
        return ("brain.py", k, kind)
    if d >= ROTATION2_START:
        # from 16 Dec: 6-day rotation. Myth or Fact (best reel of 8-14 Dec) and optical illusions join the traps and Find it.
        # K carries on each series where the 4-day rotation left it, so nothing repeats.
        order = ["english", "myth", "science", "illusion", "findit", "maths"]
        base = {"english": 1, "science": 1, "findit": 4, "maths": 2, "myth": 0, "illusion": 0}
        m = (d - ROTATION2_START).days; kind = order[m % 6]; k = base[kind] + m // 6
        # from 1 Jan 2027 the English traps slot becomes "Guess the word by emoji" (English traps fell to 33-198 views
        # on YouTube in late Dec; emoji guessing is one of the biggest quiz formats in Shorts). Emoji questions: data/emoji_bank.json
        if kind == "english" and d >= datetime.date(2027, 1, 1): kind = "emoji"; k = m // 6 - 3
        # Christmas Day gets the Christmas Find it (our best reel format); the illusions planned for it move to the 26th
        if str(d) in ("2026-12-25", "2026-12-26"): kind = {"illusion": "findit", "findit": "illusion"}[kind]; k = base[kind] + m // 6
        return ("findit.py", k, "") if kind == "findit" else ("brain.py", k, kind)
    n = (d - ROTATION_START).days
    kind = ["maths", "english", "science", "findit"][n % 4]
    return ("findit.py", n // 4 + 3, "") if kind == "findit" else ("brain.py", n // 4, kind)

def short_topic(c):
    """'Ramayana: Real Facts Only' -> 'Ramayana', so titles don't read 'Ramayana: Real Facts Only Quiz: Most People...'"""
    return c.split(":")[0].strip() or c

SLOTS = {"am": "07:55", "noon": "12:25", "eve": "17:25", "late": "20:25"}  # late: weekend YouTube Find it

def queued_for(d):
    import glob
    return any(json.load(open(f)).get("post_on") == str(d) for f in glob.glob("data/queue/*.json"))

def tidy_ig(cap):
    """Instagram: at most 5 hashtags a post (since Dec 2025), and an ask to send it on.
    DM sends are the strongest signal for reaching non-followers."""
    import re
    if not cap: return cap
    tags = re.findall(r"#\w+", cap); keep = (["#quiznova"] if "#quiznova" in tags else []); keep = [t for t in tags if t != "#quiznova"][:5 - len(keep)] + keep
    body = re.sub(r"[ \t]*#\w+", "", cap).rstrip()
    send = "📩 Send this to a friend who thinks they'd get them all."
    if send not in body: body = body.replace("\n\nFollow @itsquiznova", "\n\n" + send + "\nFollow @itsquiznova", 1) if "\n\nFollow @itsquiznova" in body else body + "\n\n" + send
    return body + "\n\n" + " ".join(keep)

def schedule(d, payload, tag, slot="am"):
    payload = dict(payload, ig_caption=tidy_ig(payload.get("ig_caption")))
    if d == today and now.strftime("%H:%M") >= SLOTS[slot]:
        req = urllib.request.Request(hook, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        print("late build, posting now:", urllib.request.urlopen(req, timeout=120).read().decode())
    else:
        os.makedirs("data/schedule", exist_ok=True)
        json.dump(payload, open(f"data/schedule/{d}-{slot}.json", "w"), indent=1, ensure_ascii=False)
        print(f"{tag} scheduled for {SLOTS[slot]} IST on {d} ({payload['platforms']})")

def too_late(d, slot):
    """today's slot more than 3 hours gone: skip it rather than post at a bad time"""
    if d != today: return False
    h, m = map(int, SLOTS[slot].split(":"))
    return now > datetime.datetime.combine(today, datetime.time(h, m)) + datetime.timedelta(hours=3)

def build_challenge(d):
    tag = f"challenge-{d}"; out = os.path.abspath(f"out/ch-{d}")
    subprocess.run([sys.executable, "make_challenge.py", "ring", str(d.toordinal()), out], check=True)
    m = json.load(open(f"{out}/meta.json"))
    subprocess.run(["gh", "release", "create", tag, f"{out}/challenge.mp4", "--repo", repo, "--title", tag, "--notes", f"Can you stop this? Perfect stops: {m['answer']}"], check=True)
    cap = "Can you stop the car inside the ring? 🚗💨 3 rounds, each one faster.\n\nComment your 3 times 👇 Round 3 beats almost everyone!"
    tags = "#canyoustopthis #challenge #reactiontest #braingames #quiznova"
    schedule(d, dict(video_url=f"https://github.com/{repo}/releases/download/{tag}/challenge.mp4", title="Can You Stop This? Only 1 in 50 Can #Shorts",
                     description=cap + "\n\n" + tags + "\n\nNew challenge every day - subscribe to QuizNova!",
                     ig_caption=cap + "\n\nFollow @itsquiznova for a new challenge every day!\n\n" + tags, privacy="public", platforms="both"), tag, "eve")

def missed_answer(d, platform):
    """The quiz promises 'the answer opens tomorrow's quiz', but a Movies/Music/Cricket quiz is Instagram-only and a
    General knowledge one YouTube-only. When today's quiz skips `platform` ('yt' or 'ig') and yesterday's quiz was
    posted there, return a line with yesterday's answer for another post on that platform; else ''.
    (29 Dec: the YouTube Wimbledon quiz promised its answer next day, but 30 Dec's quiz is Instagram-only.)"""
    try:
        today_pf = json.load(open(f"data/schedule/{d}-am.json")).get("platforms", "both")
        if today_pf in ("both", platform): return ""
        y = json.load(urllib.request.urlopen(f"https://github.com/{repo}/releases/download/quiz-{d - datetime.timedelta(days=1)}/quiz.json", timeout=30))
        if not y.get("open_last") or platforms(y["category"]) not in ("both", platform): return ""
        lq = y["questions"][-1]
        return f"📌 Yesterday's quiz answer: {lq['text']} {'ABC'[lq['answer']]}) {lq['options'][lq['answer']]}\n\n"
    except Exception as ex:
        print("no missed-answer line:", ex); return ""

def build_puzzle(d, script, k, kind="", speed=False):
    tag = f"{'speed' if speed else 'puzzle'}-{d}"; out = os.path.abspath(f"out/{tag}")
    prev = ""
    try:  # yesterday's open puzzle is answered at the start of today's
        pm = json.load(urllib.request.urlopen(f"https://github.com/{repo}/releases/download/puzzle-{d - datetime.timedelta(days=1)}/meta.json", timeout=30))
        if pm.get("open_answer"): prev = f"Yesterday's answer: {pm['open_answer']}"
    except Exception as ex: print("no previous puzzle answer:", ex)
    subprocess.run([sys.executable, script], check=True, cwd="puzzles",
                   env=dict(os.environ, PUZZLE_OUT=out, PUZZLE_K=str(k), PUZZLE_KIND=kind, PUZZLE_PREV=prev,
                            KOKORO_DIR=os.path.abspath(".kokoro"), PUZZLE_MODE="speed" if speed else "", PUZZLE_DATE=str(d)))
    m = json.load(open(f"{out}/meta.json"))
    note = f"{script} #{k}" + (f" - open answer: {m['open_answer']}" if m.get("open_answer") else "")
    subprocess.run(["gh", "release", "create", tag, f"{out}/puzzle.mp4", f"{out}/meta.json", "--repo", repo, "--title", tag, "--notes", note], check=True)
    tags = " ".join(m["hashtags"])
    schedule(d, dict(video_url=f"https://github.com/{repo}/releases/download/{tag}/puzzle.mp4", title=m["title"][:100],
                     description=m["caption"] + "\n\n" + tags + "\n\nNew brain teaser every day - subscribe to QuizNova!",
                     ig_caption=(missed_answer(d, "ig") if not speed else "") + m["caption"] + "\n\nFollow @itsquiznova for daily brain teasers!\n\n" + tags,
                     privacy="public", platforms="both"), tag, "eve" if speed else "noon")

FINDIT_YT_START = datetime.date(2026, 12, 15)

def build_findit_yt(d, slot="eve"):
    """weekday evening extra for YouTube only: a hard Find it (YouTube's best format in the 8-14 Dec review:
    ~1,100-1,300 views each and the most new subscribers). Its own level series (K from 200) so it never repeats the noon ones."""
    tag = f"findit-yt-{d}"; out = os.path.abspath(f"out/{tag}"); k = 200 + (d - FINDIT_YT_START).days
    subprocess.run([sys.executable, "findit.py"], check=True, cwd="puzzles",
                   env=dict(os.environ, PUZZLE_OUT=out, PUZZLE_K=str(k), PUZZLE_KIND="", PUZZLE_PREV="",
                            KOKORO_DIR=os.path.abspath(".kokoro"), PUZZLE_MODE="", PUZZLE_DATE=str(d)))
    m = json.load(open(f"{out}/meta.json"))
    # Title: back to the plain "Find the Odd One Out / Christmas Find It: Only 1 in 50 Get All 3" wording. Those got
    # ~1,000-1,200 YouTube views each; the "Hard ... Spot the Hidden X" titles (from 22 Dec) got 850, 532, 79, 2 and 1.
    # Instagram/Facebook get a different video: the 5-second loop (one hard level, ~7 s, built to be replayed).
    loop = os.path.abspath(f"out/{tag}-loop")
    subprocess.run([sys.executable, "findit.py"], check=True, cwd="puzzles",
                   env=dict(os.environ, PUZZLE_OUT=loop, PUZZLE_K=str(k), PUZZLE_KIND="", PUZZLE_PREV="",
                            KOKORO_DIR=os.path.abspath(".kokoro"), PUZZLE_MODE="loop", PUZZLE_DATE=str(d)))
    lm = json.load(open(f"{loop}/meta.json")); os.replace(f"{loop}/puzzle.mp4", f"{out}/loop.mp4")
    subprocess.run(["gh", "release", "create", tag, f"{out}/puzzle.mp4", f"{out}/loop.mp4", f"{out}/meta.json", "--repo", repo, "--title", tag,
                    "--notes", f"findit.py #{k}: 3-level Find it for YouTube, 5-second loop for Instagram/Facebook"], check=True)
    schedule(d, dict(video_url=f"https://github.com/{repo}/releases/download/{tag}/puzzle.mp4", title=m["title"][:100],
                     ig_video_url=f"https://github.com/{repo}/releases/download/{tag}/loop.mp4",
                     description=missed_answer(d, "yt") + m["caption"] + "\n\n" + " ".join(m["hashtags"]) + "\n\nNew puzzles every day - subscribe to QuizNova!",
                     ig_caption=lm["caption"] + "\n\nFollow @itsquiznova for a new challenge every day!\n\n" + " ".join(lm["hashtags"]),
                     privacy="public", platforms="both"), tag, slot)

LONG_SKIP = {"2026-12-12"}  # that Saturday's long quiz was posted early, on 10 Dec

def build_long(d):
    """weekend long quiz, YouTube only (kept under Make's 5 MB file limit by long_quiz.py)"""
    tag = f"long-{d}"; out = os.path.abspath(f"out/{tag}")
    subprocess.run([sys.executable, "long_quiz.py"], check=True, cwd="puzzles",
                   env=dict(os.environ, LONG_DATE=str(d), LONG_OUT=out, KOKORO_DIR=os.path.abspath(".kokoro")))
    m = json.load(open(f"{out}/meta.json"))
    subprocess.run(["gh", "release", "create", tag, f"{out}/long.mp4", f"{out}/meta.json", f"{out}/thumbnail.jpg", "--repo", repo, "--title", tag,
                    "--notes", f"{m['topic']} long quiz, {m['minutes']} min"], check=True)
    schedule(d, dict(thumbnail_url=f"https://github.com/{repo}/releases/download/{tag}/thumbnail.jpg",
                     video_url=f"https://github.com/{repo}/releases/download/{tag}/long.mp4", title=m["title"][:100],
                     description=m["description"], ig_caption="", privacy="public", platforms="yt"), tag, "eve")

def build_quiz(d):
    tag = f"quiz-{d}"; out = f"out/{d}"; os.makedirs(out, exist_ok=True)
    env = dict(os.environ, QUIZ_DATE=str(d), QUIZ_RECORD="1", QUIZ_THEME=str(d.toordinal()),
               QUIZ_LAYOUT="card" if d.toordinal() % 2 == 0 else "list", QUIZ_TIGHT="1")
    subprocess.run([sys.executable, "generate_quiz.py", "--out", out], check=True, env=env)
    # follow + comment hooks: day counter, Q10 left open (answered at the start of tomorrow's quiz), A/B/C caption
    q = json.load(open(f"{out}/quiz.json")); n = len(q["questions"]); day_no = (d - SERIES_START).days + 1
    # 5-question auto-generated quizzes (no sheet rows for the day, as on 26-27 Dec) keep the open last question,
    # the keyword caption and tomorrow's answer too; they lost all three when this only held for 10 questions
    q["open_last"] = n in (5, 10)
    q["day_line"] = f"Day {day_no} of 100 daily quizzes"
    try:
        y = json.load(urllib.request.urlopen(f"https://github.com/{repo}/releases/download/quiz-{d - datetime.timedelta(days=1)}/quiz.json", timeout=30))
        if y.get("open_last"):
            lq = y["questions"][-1]; q["prev_line"] = f"Yesterday's last question: {'ABC'[lq['answer']]}) {lq['options'][lq['answer']]}"
    except Exception as ex: print("no previous quiz answer:", ex)
    # captions open with the topic keyword ("Human Body quiz"), not "Day 9 of 100": Instagram says caption keywords
    # drive search/topic matching, and reels should make sense to strangers (most reach is non-followers)
    # on-screen hook A/B test, same days as the YouTube title test: odd days name the last (open) question
    # ("Most people miss number 5"), the wording that lifted our puzzles (maths trap 21 Dec: 1,280 IG views, 3 comments);
    # even days keep "Only 1 in 10 score 5/5". The IG quiz got pushed to non-followers on only 2 of 7 days (16-22 Dec).
    miss = d.toordinal() % 2 == 1
    hook = (lambda k: f"Most people miss number {k}") if miss else (lambda k: f"Only 1 in 10 score {k}/{k}")
    q["hook"] = hook(n)
    if q["open_last"]:
        lq = q["questions"][-1]
        opts = "\n".join(f"{'ABC'[k]}) {o}" for k, o in enumerate(lq["options"]))
        q["caption"] = (f"{short_topic(q['category'])} quiz 🧠 {hook(n)} (day {day_no} of 100).\n\nQ{n}: {lq['text']}\n{opts}\n\n"
                        f"Comment A, B or C 👇 The answer opens tomorrow's quiz, so follow and don't miss it!")
    json.dump(q, open(f"{out}/quiz.json", "w"), indent=1, ensure_ascii=False)
    subprocess.run([sys.executable, "make_video.py", f"{out}/quiz.json", out], check=True, env=env)
    # Instagram/Facebook cut: the 5 harder questions (6-10), about 45 s. Short reels hold viewers there;
    # this week's 40 s puzzles got ~1,200 views while the 90 s quiz mostly didn't get pushed. YouTube keeps all 10.
    ig = None
    if q["open_last"] and n == 10 and platforms(q["category"]) != "yt":   # a 5-question quiz already is the IG length
        qi = dict(q, category=short_topic(q["category"]), questions=q["questions"][5:], hook=hook(5)); lq = qi["questions"][-1]
        opts = "\n".join(f"{'ABC'[k]}) {o}" for k, o in enumerate(lq["options"]))
        qi["caption"] = (f"{short_topic(q['category'])} quiz 🧠 {hook(5)} (day {day_no} of 100).\n\nLast one: {lq['text']}\n{opts}\n\n"
                         f"Comment A, B or C 👇 The answer opens tomorrow's quiz, so follow and don't miss it!")
        os.makedirs(f"{out}/ig", exist_ok=True); json.dump(qi, open(f"{out}/ig/quiz.json", "w"), indent=1, ensure_ascii=False)
        subprocess.run([sys.executable, "make_video.py", f"{out}/ig/quiz.json", f"{out}/ig"], check=True, env=env)
        os.replace(f"{out}/ig/quiz.mp4", f"{out}/quiz_ig.mp4"); ig = qi
    q = json.load(open(f"{out}/quiz.json")); n = len(q["questions"])
    notes = [f"Category: {q['category']}", "", q["caption"], " ".join(q.get("hashtags") or []), ""]
    notes += [f"{i}. {x['text']}  ->  {x['options'][x['answer']]}" for i, x in enumerate(q["questions"], 1)]
    open(f"{out}/notes.md", "w").write("\n".join(notes))
    subprocess.run(["gh", "release", "create", tag, f"{out}/quiz.mp4", f"{out}/quiz.json", f"{out}/verification.json",
                    *([f"{out}/quiz_ig.mp4"] if ig else []),
                    "--repo", repo, "--title", tag, "--notes-file", f"{out}/notes.md"], check=True)
    hl = list(q.get("hashtags") or [])
    st = short_topic(q["category"])
    # statement titles, not questions: vidIQ's 2026 study of 4M uploads found question-ending titles
    # get ~18% fewer views; our best Shorts (Find it 'Only 1 in 50 Get All 3', 2.2k) are statements.
    # Two wordings alternate by day so the daily review can compare them.
    title = (f"{st} Quiz: Only 1 in 10 Score {n}/{n} #Shorts" if d.toordinal() % 2 == 0
             else f"{st} Quiz: Most People Miss Number {n} #Shorts")
    cap, capi = q["caption"], (ig or q)["caption"]
    # 1 Jan: 'First <Topic> Quiz of 2027' (title, first caption line, #newyear). Meta said in Oct 2026 that ~45% of
    # recommended Reels are under a day old, and New Year quiz searches peak 29 Dec-1 Jan; a dated 'first quiz of the
    # year' is fresh, timely and searchable. Video unchanged; the A/B hook wording stays after the colon.
    if (d.month, d.day) == (1, 1):
        title = title.replace(f"{st} Quiz:", f"First {st} Quiz of {d.year}:", 1)
        cap, capi = (c.replace(f"{st} quiz 🧠", f"First {st} quiz of {d.year} 🎆🧠", 1) for c in (cap, capi))
        if "#newyear" not in hl: hl.insert(1 if hl[:1] == ["#quiz"] else 0, "#newyear")  # early, so Instagram's 5-tag cut keeps it
    tags = " ".join(hl)
    extra = dict(ig_video_url=f"https://github.com/{repo}/releases/download/{tag}/quiz_ig.mp4") if ig else {}
    schedule(d, dict(**extra, video_url=f"https://github.com/{repo}/releases/download/{tag}/quiz.mp4",
                     title=title[:100],
                     description=cap + "\n\n" + tags + "\n\nNew quiz every day - subscribe to QuizNova!",
                     ig_caption=capi + "\n\nFollow @itsquiznova for a new quiz every day!\n\n" + tags,
                     privacy="public", platforms=platforms(q["category"])), tag)

# dates listed in data/rebuild.txt are rebuilt once (old release deleted), e.g. after a change to how videos look
rb = "data/rebuild.txt"
if os.path.exists(rb):
    for line in open(rb).read().split():
        for tag in (f"quiz-{line}",):   # quizzes only: a puzzle slot file would still point at a deleted puzzle
            if release_exists(tag):
                subprocess.run(["gh", "release", "delete", tag, "--repo", repo, "--yes", "--cleanup-tag"], check=True); print("deleted", tag, "to rebuild")
    os.remove(rb)

built = []
for d in (today, today + datetime.timedelta(days=1)):
    if not release_exists(f"quiz-{d}") and not too_late(d, "am"):
        build_quiz(d); built.append(f"{d} quiz")
    if not release_exists(f"puzzle-{d}") and not queued_for(d) and not os.path.exists(f"data/schedule/{d}-noon.json") and not too_late(d, "noon"):
        script, k, kind = puzzle_for(d); build_puzzle(d, script, k, kind); built.append(f"{d} {kind or 'find it'} puzzle")
    if d.weekday() in (5, 6) and str(d) not in LONG_SKIP and not release_exists(f"long-{d}") and not too_late(d, "eve"):
        build_long(d); built.append(f"{d} long quiz")
    fslot = "eve" if d.weekday() < 5 else "late"   # weekends: 17:25 is the long video, so Find it goes at 20:25 (from 26 Dec)
    if (d.weekday() < 5 or d >= datetime.date(2026, 12, 26)) and d >= FINDIT_YT_START and not release_exists(f"findit-yt-{d}") and not too_late(d, fslot):
        build_findit_yt(d, fslot); built.append(f"{d} YouTube Find it")
    # evening: Find it speed round (the 'Can you stop this?' challenge was dropped on 9 Dec; build_challenge kept in case it comes back)
    # evening slot unused since 9 Dec (speed round judged too easy; the challenge was dropped too)
print("built:", built or "nothing")
