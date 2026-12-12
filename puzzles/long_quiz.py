"""Weekend long quiz for YouTube (landscape 1920x1080, ~5 min, kept under Make's 5 MB file limit).
30 questions from data/long_bank.json, easy -> medium -> hard, a picture on each, 4 options, 2-second timer.
It opens straight on question 1 with a hook banner; no title or level screens.

Env: LONG_DATE (YYYY-MM-DD), LONG_OUT (output folder), KOKORO_DIR.
Saturday = one topic (rotates weekly), Sunday = mixed general knowledge.
Questions already used are kept in data/long_used.json so they don't repeat.
Writes long.mp4 and meta.json (title, description, tags)."""
import os, sys, json, random, math, re, subprocess, datetime
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw
from kit import F, paste_emoji, back, eout, seg, tone

W, H, FPS = 1920, 1080, 30
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DAY = datetime.date.fromisoformat(os.environ.get("LONG_DATE", str(datetime.date.today())))
D = os.environ.get("LONG_OUT", "out_long"); os.makedirs(D, exist_ok=True)
MAX_BYTES = 4_900_000
THINK = 2.0; VOICE = "bf_emma"

# ---------------- topic and questions ----------------
TOPICS = {  # Saturday rotation (weekly); human body comes up most often
    "human_body": ("HUMAN BODY QUIZ", "Can You Pass This Human Body Quiz? 🧠 30 Questions, Easy to Hard",
                   ["#humanbody", "#anatomy", "#biologyquiz"], ["🧠", "❤️", "🦴", "👁️", "🫁"]),
    "space": ("SPACE QUIZ", "Space Quiz 🚀 30 Questions: Only 1% Get Them All!", ["#space", "#astronomy", "#planets"], ["🚀"]),
    "world_capitals": ("WORLD QUIZ", "Countries & Capitals Quiz 🌍 Can You Get All 30?", ["#capitals", "#geography", "#countries"], ["🌍"]),
    "mythology": ("MYTHOLOGY QUIZ", "Ramayana & Mahabharata Quiz 📜 30 Questions, Easy to Hard", ["#mythology", "#ramayana", "#mahabharata"], ["📜"]),
    "cricket": ("CRICKET QUIZ", "Cricket Quiz 🏏 30 Questions Only True Fans Get", ["#cricket", "#cricketquiz", "#ipl"], ["🏏"]),
}
SAT_ROTATION = ["human_body", "space", "human_body", "world_capitals", "human_body", "space", "cricket"]   # no Ramayana & Mahabharata: global audience
MIXED = ("GK QUIZ", "General Knowledge Quiz 🧠 30 Questions, Easy to Impossible", ["#generalknowledge", "#gkquiz", "#trivia"], ["🧠"])
CAT_ICON = {"human_body": "🫀", "space": "🪐", "world_capitals": "🌍", "mythology": "📜", "cricket": "🏏", "india_states": "🇮🇳",
            "world_wonders": "🗿", "rivers_mountains": "⛰️", "world_wars": "⚔️", "ancient_civ": "🏺", "riddles": "🧩",
            "olympics": "🥇", "tech_basics": "💻", "money": "💰"}

def pick():
    bank = json.load(open(os.path.join(ROOT, "data/long_bank.json")))
    up = os.path.join(ROOT, "data/long_used.json"); used = set(json.load(open(up))) if os.path.exists(up) else set()
    key = lambda x: f"{x['cat']}:{x['q']}"
    week = (DAY - datetime.date(2026, 12, 12)).days // 7
    if DAY.weekday() == 5:
        topic = SAT_ROTATION[week % len(SAT_ROTATION)]; pool = [x for x in bank if x["cat"] == topic]; meta = TOPICS[topic]
    else:
        topic = "mixed"; pool = bank; meta = MIXED
    fresh = [x for x in pool if key(x) not in used]
    if len(fresh) < 30: used -= {key(x) for x in pool}; fresh = pool  # topic used up: start it over
    rnd = random.Random(str(DAY))
    def hard(x):  # rough difficulty: later in its section, longer wording, jargon
        a = x["o"][x["c"]]
        return (x["i"] / max(1, x["n"]) + len(x["q"]) / 110 + len(a) / 30
                + 0.5 * bool(re.search(r"term|medical|scientific|condition|roughly|approximately|percentage|composed|version", x["q"], re.I)))
    ranked = sorted(fresh, key=hard); n = len(ranked)
    levels = []
    for lo, hi in ((0, .3), (.3, .65), (.65, 1.01)):
        lv = ranked[int(lo * n):int(hi * n)]
        if topic == "mixed":  # spread across sections
            by = {}
            for x in lv: by.setdefault(x["cat"], []).append(x)
            cats = sorted(by); rnd.shuffle(cats); out = []
            while len(out) < 10 and any(by.values()):
                for c in cats:
                    if by[c] and len(out) < 10: out.append(by[c].pop(rnd.randrange(len(by[c]))))
            levels.append(out)
        else:
            levels.append(rnd.sample(lv, min(10, len(lv))))
    qs = [x for lv in levels for x in lv]
    if len(qs) < 30: qs += rnd.sample([x for x in fresh if x not in qs], 30 - len(qs))
    used |= {key(x) for x in qs}
    if "preview" not in sys.argv: json.dump(sorted(used), open(up, "w"), ensure_ascii=False, indent=0)
    return topic, meta, qs[:30]

# pictures: a flag for country questions, a keyword emoji, else the section icon
KEYWORDS = [("heart", "🫀"), ("brain", "🧠"), ("nerve", "🧠"), ("bone", "🦴"), ("skeleton", "🦴"), ("skull", "💀"), ("eye", "👁️"),
            ("vision", "👓"), ("tooth", "🦷"), ("teeth", "🦷"), ("lung", "🫁"), ("breath", "🫁"), ("blood", "🩸"), ("dna", "🧬"),
            ("gene", "🧬"), ("virus", "🦠"), ("bacteri", "🦠"), ("infection", "🦠"), ("vitamin", "💊"), ("hormone", "🧪"),
            ("kidney", "🫘"), ("ear", "👂"), ("nose", "👃"), ("smell", "👃"), ("skin", "✋"), ("muscle", "💪"), ("stomach", "🍽️"),
            ("digest", "🍽️"), ("sleep", "😴"), ("baby", "👶"), ("pregnan", "🤰"), ("tongue", "👅"), ("taste", "👅"),
            ("liver", "🧪"), ("doctor", "🩺"), ("sun", "☀️"), ("moon", "🌙"), ("mars", "🔴"), ("star", "⭐"), ("galaxy", "🌌"),
            ("rocket", "🚀"), ("astronaut", "👨‍🚀"), ("comet", "☄️"), ("planet", "🪐"), ("telescope", "🔭"), ("satellite", "🛰️"),
            ("earth", "🌍"), ("black hole", "🕳️"), ("bat", "🏏"), ("ball", "🏏"), ("wicket", "🏏"), ("trophy", "🏆"),
            ("world cup", "🏆"), ("captain", "🧢"), ("monkey", "🐒"), ("hanuman", "🐒"), ("bow", "🏹"), ("arrow", "🏹"),
            ("king", "👑"), ("queen", "👑"), ("snake", "🐍"), ("serpent", "🐍"), ("elephant", "🐘"), ("ganesh", "🐘"),
            ("river", "🏞️"), ("mountain", "⛰️"), ("war", "⚔️"), ("money", "💰"), ("coffee", "☕"), ("pizza", "🍕"),
            ("tower", "🗼"), ("pyramid", "🔺"), ("olympic", "🥇"), ("computer", "💻"), ("internet", "🌐"), ("email", "📧")]
def flag(text):
    try:
        import pycountry
        for c in pycountry.countries:
            for nm in {c.name, getattr(c, "common_name", c.name)}:
                if re.search(r"\b" + re.escape(nm) + r"\b", text):
                    return "".join(chr(0x1F1E6 + ord(ch) - 65) for ch in c.alpha_2)
    except Exception: pass
    return None
def picture(x):
    ans = x["o"][x["c"]]
    if x["cat"] in ("world_capitals", "india_states"):
        f = flag(x["q"]) or flag(ans)
        if f: return f
    t = x["q"].lower()
    for k, e in KEYWORDS:
        if re.search(r"\b" + k, t): return e
    if x["cat"] == "human_body": return "🫀🧠🦴🩺🧬💪"[len(x["q"]) % 6]
    return CAT_ICON.get(x["cat"], "❓")

TOPIC, META, QS = pick()
random.seed(str(DAY))
CARDS = []
for i, x in enumerate(QS):
    right = x["o"][x["c"]]; opts = list(x["o"]); random.shuffle(opts)
    CARDS.append(dict(q=x["q"], opts=opts, ans=opts.index(right), pic=picture(x), level=i // 10, n=i + 1))
LEVELS = [("EASY", (60, 200, 110)), ("MEDIUM", (255, 170, 40)), ("HARD", (240, 70, 80))]

# ---------------- voice ----------------
VO = {}
def synth():
    import urllib.request
    md = os.environ.get("KOKORO_DIR") or os.path.join(ROOT, ".kokoro"); os.makedirs(md, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        p = os.path.join(md, f)
        if not os.path.exists(p): urllib.request.urlretrieve("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/" + f, p)
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(md, "kokoro-v1.0.onnx"), os.path.join(md, "voices-v1.0.bin"))
    L = {"intro": "Only one in a hundred people get all thirty right. Two seconds each. Go!",
         "end": "How many did you get out of thirty? Tell us your score in the comments, and subscribe to QuizNova for a new quiz every weekend!"}
    for c in CARDS:
        L[f"q{c['n']}"] = f"{c['n']}. {c['q']}"
        L[f"a{c['n']}"] = f"{'ABCD'[c['ans']]}, {c['opts'][c['ans']]}!"
    for key, text in L.items():
        s, sr = k.create(text, voice=VOICE, speed=1.1, lang="en-gb")
        ab = np.abs(s); ix = np.where(ab > 0.01)[0]; s = s[max(0, ix[0] - 400):ix[-1] + 1600]
        sf.write(f"{D}/vo_{key}.wav", s, sr); VO[key] = len(s) / sr

def timeline():
    t = 0.0; seq = [("intro", t, t + VO["intro"] + 0.3)]; t = seq[-1][2]
    for c in CARDS:
        q0 = t; th0 = q0 + VO[f"q{c['n']}"] + 0.3; r0 = th0 + THINK; e = r0 + VO[f"a{c['n']}"] + 0.8
        seq.append((f"c{c['n']}", q0, e, th0, r0)); t = e
    seq.append(("end", t, t + VO["end"] + 2.0))
    return seq

# ---------------- frames ----------------
def bg():
    y = np.linspace(0, 1, H)[:, None, None]; x = np.linspace(0, 1, W)[None, :, None]
    pal = [((40, 120, 230), (120, 60, 200)), ((20, 150, 140), (40, 80, 180)), ((220, 80, 120), (110, 50, 190)), ((240, 120, 40), (190, 50, 110))]
    c1, c2 = map(np.array, pal[DAY.toordinal() % len(pal)])
    arr = c1 * (1 - (x * 0.6 + y * 0.4)) + c2 * (x * 0.6 + y * 0.4)
    im = Image.fromarray(arr.astype(np.uint8)).convert("RGBA"); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    r = random.Random(3)
    for _ in range(26):
        cx, cy, rr = r.uniform(0, W), r.uniform(0, H), r.uniform(20, 90); d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(255, 255, 255, 18))
    return Image.alpha_composite(im, ov)
BG = bg()
OPT_COLS = [(255, 90, 90), (60, 170, 255), (255, 190, 40), (90, 200, 120)]
def tc(d, x, y, s, f, fill): d.text((x, y), s, font=f, fill=fill, anchor="mm")

def wrap(text, f, width):
    words = text.split(); lines = [""]
    for w in words:
        t = (lines[-1] + " " + w).strip()
        if f.getlength(t) <= width: lines[-1] = t
        else: lines.append(w)
    return lines

def card_base(c, reveal):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); lvname, lvcol = LEVELS[c["level"]]
    d.rounded_rectangle((60, 40, 400, 120), 40, fill=lvcol + (255,)); tc(d, 230, 80, f"LEVEL {c['level'] + 1}: {lvname}", F('ExtraBold', 38), (255, 255, 255))
    d.rounded_rectangle((1560, 40, 1860, 120), 40, fill=(255, 255, 255, 235)); tc(d, 1710, 80, f"Question {c['n']}/30", F('ExtraBold', 38), (40, 40, 80))
    d.rounded_rectangle((60, 150, 1860, 340), 40, fill=(255, 255, 255, 245))
    f = F('ExtraBold', 62); lines = wrap(c["q"], f, 1700)
    while len(lines) > 2 and f.size > 40: f = F('ExtraBold', f.size - 4); lines = wrap(c["q"], f, 1700)
    for k, ln in enumerate(lines): tc(d, 960, 245 + (k - (len(lines) - 1) / 2) * (f.size + 10), ln, f, (30, 30, 60))
    d.rounded_rectangle((90, 390, 650, 1010), 50, fill=(255, 255, 255, 60)); paste_emoji(im, c["pic"], 370, 690, 340)
    for k, o in enumerate(c["opts"]):
        x0 = 720 + (k % 2) * 580; y0 = 400 + (k // 2) * 310; win = reveal and k == c["ans"]
        col = (60, 210, 110) if win else OPT_COLS[k]; al = 255 if (not reveal or win) else 90
        d.rounded_rectangle((x0 + 8, y0 + 10, x0 + 548, y0 + 270), 40, fill=(0, 0, 0, 60))
        d.rounded_rectangle((x0, y0, x0 + 540, y0 + 260), 40, fill=col + (al,), outline=(255, 255, 255, al), width=8 if win else 4)
        d.ellipse((x0 + 26, y0 + 30, x0 + 116, y0 + 120), fill=(255, 255, 255, al)); tc(d, x0 + 71, y0 + 75, "ABCD"[k], F('ExtraBold', 54), col + (al,))
        of = F('ExtraBold', 54)
        while of.getlength(o) > 480 and of.size > 30: of = F('ExtraBold', of.size - 2)
        tc(d, x0 + 270, y0 + 175, o, of, (255, 255, 255, al))
        if win: d.line([(x0 + 440, y0 + 70), (x0 + 470, y0 + 100), (x0 + 520, y0 + 40)], fill=(255, 255, 255, 255), width=14)
    return Image.alpha_composite(BG, im).convert("RGB")

_HOOK = {}
def intro_frame(u):
    if "base" not in _HOOK: _HOOK["base"] = card_base(CARDS[0], False)
    im = _HOOK["base"].copy().convert("RGBA"); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    s = 0.6 + 0.4 * back(min(1, u / 0.35)); bw, bh = 1500 * s, 330 * s; cx, cy = 960, 560
    d.rounded_rectangle((cx - bw / 2 + 12, cy - bh / 2 + 14, cx + bw / 2 + 12, cy + bh / 2 + 14), 50, fill=(0, 0, 0, 120))
    d.rounded_rectangle((cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), 50, fill=(255, 220, 60, 250), outline=(255, 255, 255, 255), width=10)
    tc(d, cx, cy - 55 * s, "ONLY 1% GET 30/30", F('ExtraBold', int(120 * s)), (40, 30, 60))
    tc(d, cx, cy + 85 * s, f"{META[0].title().replace('Gk ', 'GK ')}  ·  2 seconds each  ·  Keep score!", F('Bold', int(50 * s)), (60, 50, 80))
    return Image.alpha_composite(im, ov).convert("RGB")

def end_frame(u):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    tc(d, 960, 200, "How many did you get?", F('ExtraBold', 100), (255, 255, 255))
    rows = [("27-30", "Genius", (60, 210, 110)), ("20-26", "Expert", (60, 170, 255)), ("10-19", "Good Effort", (255, 190, 40)), ("0-9", "Try Again!", (255, 90, 90))]
    for k, (sc, nm, col) in enumerate(rows):
        a = int(255 * eout(seg(u, 0.4 + 0.25 * k, 0.8 + 0.25 * k))); y = 360 + k * 150
        d.rounded_rectangle((460, y, 1460, y + 120), 60, fill=col + (a,)); tc(d, 640, y + 60, sc, F('ExtraBold', 60), (255, 255, 255, a)); tc(d, 1100, y + 60, nm, F('ExtraBold', 60), (255, 255, 255, a))
    tc(d, 960, 1000, "Comment your score  ·  Subscribe to QuizNova", F('Bold', 52), (255, 255, 255))
    return Image.alpha_composite(BG, im).convert("RGB")

def render():
    seq = timeline(); total = seq[-1][2]; cache = {}
    def frame(t):
        s = next((x for x in seq if x[1] <= t < x[2]), seq[-1]); key = s[0]
        if key == "intro": return intro_frame(t - s[1])
        if key == "end": return end_frame(t - s[1])
        n = int(key[1:]); c = CARDS[n - 1]; th0, r0 = s[3], s[4]; ck = (n, t >= r0)
        if ck not in cache:
            if len(cache) > 6: cache.clear()
            cache[ck] = card_base(c, t >= r0)
        im = cache[ck]
        if th0 <= t < r0:
            im = im.copy(); d = ImageDraw.Draw(im); left = r0 - t; cx, cy, R = 370, 940, 52
            d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=(30, 30, 60)); d.arc((cx - R, cy - R, cx + R, cy + R), -90, -90 + 360 * left / THINK, fill=(255, 220, 60) if left > 1 else (255, 90, 90), width=12)
            tc(d, cx, cy, str(math.ceil(left)), F('ExtraBold', 54), (255, 255, 255))
        return im
    SR = 24000; N = int(total * SR) + SR; mix = np.zeros(N)
    def put(sig, at, g=1.0):
        a = int(at * SR); b = min(N, a + len(sig)); mix[a:b] += sig[:b - a] * g
    def vo(k): s, _ = sf.read(f"{D}/vo_{k}.wav"); return s / np.max(np.abs(s)) * 0.9
    tick = tone(1400, 0.06, 60) * 0.5; ding = tone(880, 0.9, 5) * 0.5 + tone(1318.5, 0.9, 4) * 0.4
    for x in seq:
        key = x[0]
        if key.startswith("c"):
            n = key[1:]; put(vo(f"q{n}"), x[1] + 0.1)
            for k in range(int(THINK * 2)): put(tick, x[3] + k * 0.5, 0.7)
            put(ding, x[4], 0.6); put(vo(f"a{n}"), x[4] + 0.25)
        else: put(vo(key), x[1] + 0.1)
    tt = np.arange(N) / SR; bed = np.zeros(N)
    for k, f0 in enumerate([261.6, 329.6, 392.0, 329.6]):
        m = ((tt // 2) % 4 == k); bed += m * (np.sin(2 * np.pi * f0 * tt) * 0.02 + np.sin(2 * np.pi * f0 * 2 * tt) * 0.008)
    sf.write(f"{D}/audio.wav", np.clip(mix + bed, -1, 1), SR)
    # video once (lossless-ish intermediate), then encode to fit under the size limit
    raw = f"{D}/raw.mp4"
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", raw], stdin=subprocess.PIPE)
    for i in range(int(total * FPS)): p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close(); assert p.wait() == 0
    for crf, scale in ((27, None), (30, None), (28, "1280:720"), (32, "1280:720")):
        out = f"{D}/long.tmp.mp4"
        vf = ["-vf", f"scale={scale}:flags=lanczos"] if scale else []
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-i", f"{D}/audio.wav", *vf, "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", str(crf), "-tune", "stillimage", "-g", "300", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "1", "-b:a", "48k",
                        "-shortest", "-movflags", "+faststart", out], check=True)
        size = os.path.getsize(out); print("encode", crf, scale, size)
        if size <= MAX_BYTES: break
    os.replace(out, f"{D}/long.mp4"); os.remove(raw)
    if os.path.getsize(f"{D}/long.mp4") > MAX_BYTES: sys.exit("long video still over the 5 MB posting limit")
    return total

def write_meta(total):
    seq = timeline(); chapters = ["0:00 Start"]
    for lv, name in enumerate(["Easy", "Medium", "Hard"]):
        t = int(next(x[1] for x in seq if x[0] == f"c{lv * 10 + 1}")); chapters.append(f"{t // 60}:{t % 60:02d} Level {lv + 1}: {name}") if lv else None
    tags = ["#quiz", "#quiznova", "#familyquiz"] + META[2]
    desc = (f"How many can you get right? 30 questions, easy to hard, 2 seconds each. Play with your family and comment your score out of 30! 👇\n\n"
            + "\n".join(chapters) + "\n\nNew long quiz every Saturday and Sunday, and a short quiz every day. Subscribe to QuizNova!\n\n" + " ".join(tags))
    json.dump(dict(title=META[1][:100], description=desc, tags=tags, topic=TOPIC, minutes=round(total / 60, 1),
                   questions=[f"{c['q']} -> {c['opts'][c['ans']]}" for c in CARDS]), open(f"{D}/meta.json", "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    if "preview" in sys.argv:
        card_base(CARDS[5], False).save(f"{D}/p_q.jpg"); card_base(CARDS[25], True).save(f"{D}/p_a.jpg"); intro_frame(0.5).save(f"{D}/p_intro.jpg")
        print(TOPIC, [c["pic"] + " " + c["q"] for c in CARDS]); sys.exit()
    synth(); total = render(); write_meta(total); print("done", round(total / 60, 1), "min")
