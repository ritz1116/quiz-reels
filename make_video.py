"""Render one quiz Reel (1080x1920 MP4) from a quiz JSON file.

Usage: python make_video.py quiz.json out_dir
Writes out_dir/quiz.mp4 and out_dir/timings.json.
Voice: Kokoro (free, local). Visuals: Pillow. Encoding: ffmpeg.
"""
import sys, os, json, math, subprocess, wave, urllib.request
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SANS = os.path.join(HERE, "assets", "fonts", "DMSans[opsz,wght].ttf")
SERIF = os.path.join(HERE, "assets", "fonts", "Gelasio[wght].ttf")
MODEL_DIR = os.environ.get("KOKORO_DIR", os.path.join(HERE, ".kokoro"))
MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
VOICE = os.environ.get("QUIZ_VOICE", "af_heart")  # warm US female; clearer than am_michael
LANG = "en-gb" if VOICE[:1] == "b" else "en-us"
TIGHT = os.environ.get("QUIZ_TIGHT") == "1"
W, H, FPS, TSR = 1080, 1920, 30, 24000
# Visual themes rotate daily (same worksheet layout, different look). QUIZ_THEME=0..5 forces one.
THEMES = [
    dict(paper=(255, 255, 255), ink=(24, 28, 40), grey=(110, 114, 124), red=(214, 48, 48), green=(24, 150, 84), rule=(200, 200, 205), dial=(255, 255, 255), letters=False, serif=True),
    dict(paper=(229, 241, 255), ink=(18, 34, 72), grey=(90, 108, 140), red=(37, 99, 235), green=(22, 150, 90), rule=(180, 200, 232), dial=(255, 255, 255), letters=True, serif=False),
    dict(paper=(255, 247, 214), ink=(54, 40, 20), grey=(130, 112, 80), red=(214, 48, 48), green=(24, 150, 84), rule=(228, 212, 160), dial=(255, 252, 236), letters=False, serif=True),
    dict(paper=(16, 22, 44), ink=(242, 246, 255), grey=(160, 172, 205), red=(255, 196, 61), green=(70, 220, 130), rule=(60, 72, 110), dial=(30, 40, 74), letters=True, serif=False),
    dict(paper=(226, 246, 235), ink=(16, 52, 40), grey=(84, 120, 104), red=(224, 70, 70), green=(20, 140, 80), rule=(170, 214, 190), dial=(255, 255, 255), letters=False, serif=False),
    dict(paper=(255, 236, 240), ink=(60, 24, 40), grey=(140, 100, 116), red=(200, 40, 90), green=(24, 150, 84), rule=(236, 190, 204), dial=(255, 250, 251), letters=True, serif=True),
]
import datetime as _dt
TH = THEMES[int(os.environ["QUIZ_THEME"]) % len(THEMES)] if os.environ.get("QUIZ_THEME") else THEMES[_dt.date.today().toordinal() % len(THEMES)]
PAPER, INK, GREY, RED, GREEN = TH["paper"], TH["ink"], TH["grey"], TH["red"], TH["green"]
# Layout alternates daily: "card" (options as rounded cards) and "list" (classic worksheet list). QUIZ_LAYOUT=card|list forces one.
LAYOUT = os.environ.get("QUIZ_LAYOUT") or ("card" if _dt.date.today().toordinal() % 2 == 0 else "list")

def ensure_models():
    os.makedirs(MODEL_DIR, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        p = os.path.join(MODEL_DIR, f)
        if not os.path.exists(p):
            print("downloading", f, flush=True)
            urllib.request.urlretrieve(MODEL_URL + f, p + ".part"); os.replace(p + ".part", p)
    return os.path.join(MODEL_DIR, "kokoro-v1.0.onnx"), os.path.join(MODEL_DIR, "voices-v1.0.bin")

# ---------------- narration + timings ----------------
def narrate(quiz, speed=None, tight=None):
    """Facebook Reels must be 90 s or less: if a take runs over 88 s, read it again tighter and faster."""
    speed = speed or float(os.environ.get("QUIZ_SPEED", "0.95")); tight = TIGHT if tight is None else tight
    out = _narrate(quiz, speed, tight)
    if out[2] > 88 and speed < 1.25:
        print(f"quiz runs {out[2]:.1f}s, over Facebook's 90 s; retrying faster", flush=True)
        return narrate(quiz, round(speed + 0.08, 2), True)
    return out

def _narrate(quiz, speed, TIGHT):
    from kokoro_onnx import Kokoro
    k = Kokoro(*ensure_models())
    def say(t):
        s, sr = k.create(t, voice=VOICE, speed=speed, lang=LANG); assert sr == TSR; return s.astype(np.float32)
    chunks, ev, t = [], [], [0.0]
    def sil(d): chunks.append(np.zeros(int(d * TSR), dtype=np.float32)); t[0] += d
    def add(kind, text, **kw):
        s = say(text); d = len(s) / TSR
        ev.append(dict(kind=kind, start=round(t[0], 3), end=round(t[0] + d, 3), **kw)); chunks.append(s); t[0] += d
    sil(0.4)
    for i, q in enumerate(quiz["questions"]):
        add("question", q["text"], q=i); sil(0.2 if TIGHT else 0.3)
        ev.append(dict(kind="think", start=round(t[0], 3), end=round(t[0] + 2.0, 3), q=i)); sil(2.0)
        last_open = quiz.get("open_last") and i == len(quiz["questions"]) - 1
        if last_open:   # the last answer is not revealed: it opens tomorrow's quiz, a reason to comment and to follow
            add("open", "Only one in ten get this right. Comment A, B or C. Answer tomorrow!", q=i); sil(2.5)   # Q10 held on screen
        else:
            add("answer", f"The answer is {q['options'][q['answer']]}!", q=i); sil(0.6 if TIGHT else 1.1)
    n = len(quiz["questions"]); words = {5: "five", 10: "ten"}[n]
    if quiz.get("open_last"):
        add("outro", "Comment your answer, and follow for tomorrow's reveal!"); sil(1.0)
    else:
        add("outro", f"How many did you get? Comment your score out of {words}, and follow for a new quiz every day!"); sil(1.2)
    return np.concatenate(chunks), ev, round(t[0], 3)

def hook_sub(quiz, t):
    """second line of the opening banner: 'Day N of 100 daily quizzes', then yesterday's last answer"""
    parts = [x for x in (quiz.get("day_line"), quiz.get("prev_line")) if x] or ["answer before the timer runs out"]
    return parts[0] if t < 1.4 or len(parts) == 1 else parts[1]

def open_banner(im, t, ev, top=False):
    """the last question is left open: a big pulsing 'COMMENT A, B OR C' banner, held to the end of the video
    (one clear ask; the answer opens tomorrow's quiz, a reason to comment and to follow)"""
    e = next((e for e in ev if e["kind"] == "open"), None)
    o = next((e for e in ev if e["kind"] == "outro"), None)
    if not e or t < e["start"] or (o and t >= o["start"]): return im   # the outro card has its own ask
    u = t - e["start"]; a = min(1.0, u / 0.25); pulse = 1 + 0.035 * math.sin(u * 2 * math.pi * 1.6) * min(1.0, u / 0.4)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    bh = 236; y = 40 if top else H - 462   # the worksheet keeps the open question low on screen, so its banner goes on top
    cx, cy = W / 2, y + bh / 2; hw, hh = (W - 120) / 2 * pulse, bh / 2 * pulse
    d.rounded_rectangle((cx - hw + 10, cy - hh + 14, cx + hw + 10, cy + hh + 14), radius=48, fill=(0, 0, 0, int(110 * a)))
    d.rounded_rectangle((cx - hw, cy - hh, cx + hw, cy + hh), radius=48, fill=(255, 196, 40, int(250 * a)), outline=(255, 255, 255, int(255 * a)), width=8)
    d.text((cx, cy - 72), "ONLY 1 IN 10 GET THIS", font=font(SANS, 44, 800), fill=(200, 30, 60, int(255 * a)), anchor="mm")
    d.text((cx, cy - 4), "COMMENT A, B OR C", font=font(SANS, int(78 * pulse), 800), fill=(24, 20, 40, int(255 * a)), anchor="mm")
    d.text((cx, cy + 74), "Answer in tomorrow's quiz", font=font(SANS, 40, 700), fill=(24, 20, 40, int(235 * a)), anchor="mm")
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")

# ---------------- Nova, the QuizNova host (from 31 Dec 2026) ----------------
# A recurring character gives the channel a face: an owl in the bottom-left corner that greets viewers, "thinks" while the
# timer runs and reacts after each answer. Drawn from the Noto owl emoji (no extra assets). Not on the worksheet look,
# whose page fills the screen. Set QUIZ_HOST=0 to turn it off.
_EMO = {}
def _emoji_img(ch, size):
    key = (ch, size)
    if key not in _EMO:
        f = ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', 109)
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0)); ImageDraw.Draw(im).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
        _EMO[key] = im.crop(im.getbbox()).resize((size, size), Image.LANCZOS)
    return _EMO[key]

NOVA_ANSWER = ["Did you get it?", "Bet that fooled a few!", "Nice if you got that!", "Easy... right?", "Ooh, tricky one!"]
def nova_host(im, t, ev, quiz):
    if os.environ.get("QUIZ_HOST", "1") == "0": return im
    if any(e["kind"] in ("open", "outro") and t >= e["start"] for e in ev): return im   # the banners take over
    first_q = next((e for e in ev if e["kind"] == "question"), None)
    if not first_q: return im
    if t < first_q["start"] + 2.3: return im   # the opening hook banner sits in this corner for the first ~2 s
    say = None; bob = math.sin(t * 2 * math.pi * 0.9) * 8
    first_think = next((e for e in ev if e["kind"] == "think"), first_q)
    if t < first_think["start"]: say = "Hi, I'm Nova! Can you beat me?"
    for e in ev:
        if e["start"] <= t < e["end"] + 0.6 and e["kind"] == "answer": say = NOVA_ANSWER[e.get("q", 0) % len(NOVA_ANSWER)]
        if e["start"] <= t < e["end"] and e["kind"] == "think": bob = math.sin(t * 2 * math.pi * 2.2) * 10   # thinking hard
    im = im.convert("RGBA"); owl = _emoji_img("\U0001F989", 160)
    im.alpha_composite(owl, (60, int(1530 + bob)))
    if say:
        d = ImageDraw.Draw(im); fs = 44
        while font(SANS, fs, 800).getlength(say) > 600 and fs > 30: fs -= 2
        tw = font(SANS, fs, 800).getlength(say); x0, y0 = 240, 1555
        d.rounded_rectangle((x0, y0, x0 + tw + 56, y0 + 96), radius=48, fill=(255, 255, 255, 245), outline=(24, 20, 40, 255), width=4)
        d.polygon([(x0 + 4, y0 + 40), (x0 - 26, y0 + 62), (x0 + 10, y0 + 64)], fill=(24, 20, 40, 255))
        d.text((x0 + 28, y0 + 48), say, font=font(SANS, fs, 800), fill=(24, 20, 40, 255), anchor="lm")
    return im.convert("RGB")

def game_banner(im, t, ev):
    """QuizNova Live: during the closing score card, a strip sends viewers to the web game.
    Drawn above the card (which starts at y=560 in every style), clear of Instagram's buttons and caption.
    Gold on most backgrounds; dark with gold text when the background is itself gold (the "pop" look).
    Visual only, so the video length does not change. Set QUIZ_GAME_BANNER=0 to turn it off."""
    if os.environ.get("QUIZ_GAME_BANNER", "1") == "0": return im
    e = next((e for e in ev if e["kind"] == "outro"), None)
    if not e or t < e["start"]: return im
    a = min(1.0, (t - e["start"]) / 0.4); y = 410; GOLD, DARK = (255, 196, 40), (24, 20, 40)
    r, g, b = im.convert("RGB").crop((90, y, W - 90, y + 116)).resize((1, 1)).getpixel((0, 0))
    fill, ink = (DARK, GOLD) if abs(r - GOLD[0]) + abs(g - GOLD[1]) + abs(b - GOLD[2]) < 150 else (GOLD, DARK)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    msg = "Play today's game \u00b7 link in bio"; fs = 56
    while font(SANS, fs, 800).getlength(msg) > W - 330 and fs > 34: fs -= 2
    tw = font(SANS, fs, 800).getlength(msg); x0 = (W - tw - 56) / 2; cy = y + 58
    d.rounded_rectangle((90, y, W - 90, y + 116), radius=58, fill=fill + (int(250 * a),))
    d.polygon([(x0, cy - 20), (x0, cy + 20), (x0 + 34, cy)], fill=ink + (int(255 * a),))   # play triangle
    d.text((x0 + 56, cy), msg, font=font(SANS, fs, 800), fill=ink + (int(255 * a),), anchor="lm")
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")

# ---------------- worksheet visuals ----------------
_fc = {}
def font(path, size, w):
    key = (path, size, w)
    if key not in _fc:
        f = ImageFont.truetype(path, size)
        try: f.set_variation_by_axes([14, w] if path == SANS else [w])
        except Exception: pass
        _fc[key] = f
    return _fc[key]
QF = lambda: font(SANS, 58, 700)
OF = lambda: font(SANS, 54, 500)

def wrap(text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if f.getlength(t) <= maxw: cur = t
        else: lines.append(cur); cur = w
    lines.append(cur); return lines

def ease(u): u = max(0, min(1, u)); return u * u * (3 - 2 * u)

class Worksheet:
    def __init__(self, quiz, events):
        self.quiz, self.ev, self.qs = quiz, events, quiz["questions"]
        y, self.blk = 300, []
        for i, q in enumerate(self.qs):
            b = dict(top=y, qlines=[], opts=[])
            for l in wrap(f"{i+1} ) {q['text']}", QF(), 930):
                b["qlines"].append((l, y)); y += 86
            y += 18
            for o in q["options"]:
                b["opts"].append((o, y)); y += 88
            y += 64; self.blk.append(b)
        ph = max(H, y + 40); self.ph = ph
        rng = np.random.default_rng(3)
        arr = np.full((ph, W, 3), PAPER, dtype=np.int16) + rng.integers(-3, 4, (ph, W, 1)).astype(np.int16)
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
        # no title on the page: the video opens straight on question 1; a short hook banner sits over the top margin instead
        cat = quiz["category"].upper(); fs = 40
        d.text((70, 250), cat, font=font(SANS, fs, 800), fill=GREY)
        for b in self.blk:
            for l, ly in b["qlines"]: d.text((70, ly), l, font=QF(), fill=INK)
            for o, oy in b["opts"]:
                if LAYOUT == "card":
                    d.rounded_rectangle((70, oy - 4, W - 70, oy + 74), radius=22, fill=TH["dial"], outline=TH["rule"], width=4)
                    d.ellipse((90, oy + 8, 138, oy + 56), fill=INK)
                    d.text((114, oy + 33), "ABC"[[x for x, _ in b["opts"]].index(o)], font=font(SANS, 32, 800), fill=PAPER, anchor="mm")
                    d.text((170, oy + 2), o, font=OF(), fill=INK)
                    continue
                d.ellipse((74, oy + 6, 118, oy + 50), outline=INK, width=4)
                if TH["letters"]: d.text((96, oy + 28), "ABC"[[x for x, _ in b["opts"]].index(o)], font=font(SANS, 30, 800), fill=INK, anchor="mm")
                d.text((150, oy), o, font=OF(), fill=INK)
        self.page = im; maxs = ph - H
        self.keys = [(0.0, 0.0)]
        for e in events:
            if e["kind"] == "question":
                self.keys.append((max(0, e["start"] - 0.25), max(0, min(maxs, self.blk[e["q"]]["top"] - 300))))

    def cam(self, t):
        pos = self.keys[0][1]
        for i in range(1, len(self.keys)):
            ts, tg = self.keys[i]; prev = self.keys[i - 1][1]
            if t >= ts: pos = prev + (tg - prev) * ease((t - ts) / 0.8)
            else: break
        return pos

    @staticmethod
    def _poly(d, pts, p, color, width):
        if p <= 0: return
        p = min(1, p); segs = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
        tg = p * sum(segs); out = [pts[0]]; acc = 0
        for i, s in enumerate(segs):
            if acc + s <= tg: out.append(pts[i + 1]); acc += s
            else:
                r = (tg - acc) / s if s else 0
                out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * r, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * r)); break
        if len(out) > 1: d.line(out, fill=color, width=width, joint="curve")
        for q in (out[0], out[-1]): d.ellipse((q[0] - width / 2, q[1] - width / 2, q[0] + width / 2, q[1] + width / 2), fill=color)

    def frame(self, t):
        c = int(round(self.cam(t))); im = self.page.crop((0, c, W, c + H)).convert("RGBA")
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov); solid = []
        for e in self.ev:
            if e["kind"] not in ("question", "answer") or t < e["start"]: continue
            b = self.blk[e["q"]]
            if e["kind"] == "answer":
                o, oy = b["opts"][self.qs[e["q"]]["answer"]]; y0 = oy - c
                a = ease((t - e["start"]) / 0.3)
                od.rounded_rectangle((70, y0 - 4, W - 70, y0 + 74), radius=14, fill=(60, 200, 120, int(95 * a)))
                solid.append(("tick", e["start"], y0))
            else: solid.append(("ul", e, b, c))
        im = Image.alpha_composite(im, ov).convert("RGB"); d = ImageDraw.Draw(im)
        for s in solid:
            if s[0] == "ul":
                _, e, b, cc = s; tot = sum(len(l) for l, _ in b["qlines"]); cum = 0
                p_all = (t - e["start"]) / (e["end"] - e["start"] - 0.05)
                for li, (l, ly) in enumerate(b["qlines"]):
                    share = len(l) / tot; p = (p_all - cum) / share; cum += share
                    x1 = 70 + QF().getlength(l); y = ly - cc + 68
                    pts = [(70 + (x1 - 70) * k / 40, y + 3.5 * math.sin(k * 0.7 + li * 2.0)) for k in range(41)]
                    self._poly(d, pts, p, RED, 9)
            else:
                _, st, y0 = s; cx, cy = (W - 130 if LAYOUT == "card" else 96), y0 + 28
                self._poly(d, [(cx - 26, cy + 2), (cx - 6, cy + 28), (cx + 36, cy - 34)], (t - st) / 0.4, GREEN, 14)
        for e in self.ev:
            if e["kind"] == "outro" and t >= e["start"]:
                a = ease((t - e["start"]) / 0.4); n = len(self.qs)
                ranks = [("10/10", "Genius"), ("7-9", "Sharp"), ("4-6", "Getting there"), ("0-3", "Rookie")] if n == 10 else [("5/5", "Genius"), ("3-4", "Sharp"), ("0-2", "Rookie")]
                top = 560; bh = 250 + 120 * len(ranks)
                ov2 = Image.new("RGBA", (W, H), (0, 0, 0, 0)); o2 = ImageDraw.Draw(ov2)
                o2.rounded_rectangle((90, top, W - 90, top + bh), radius=40, fill=TH["dial"] + (int(245 * a),), outline=TH["rule"] + (int(255 * a),), width=6)
                o2.text((W // 2, top + 95), "YOUR SCORE?", font=font(SANS, 84, 800), fill=INK + (int(255 * a),), anchor="mm")
                for k, (sc, nm) in enumerate(ranks):
                    y = top + 210 + k * 120; col = (GREEN if k == 0 else RED if k == len(ranks) - 1 else INK) + (int(255 * a),)
                    o2.text((190, y), sc, font=font(SANS, 70, 800), fill=col, anchor="lm")
                    o2.text((470, y), nm, font=font(SANS, 62, 600), fill=INK + (int(255 * a),), anchor="lm")
                im = Image.alpha_composite(im.convert("RGBA"), ov2).convert("RGB"); d = ImageDraw.Draw(im)
            if e["kind"] == "think" and e["start"] <= t < e["end"]:
                mid = self.blk[e["q"]]["opts"][1][1] - c + 36; cx, r = 900, 78; el = t - e["start"]
                d.ellipse((cx - r, mid - r, cx + r, mid + r), fill=TH["dial"], outline=TH["rule"], width=10)
                d.arc((cx - r, mid - r, cx + r, mid + r), -90, -90 + 360 * (1 - el / 2.0), fill=RED, width=12)
                d.text((cx, mid - 4), "2" if el < 1 else "1", font=font(SANS, 92, 800), fill=INK, anchor="mm")
        if t < 2.8:  # hook over the first question, not a title card
            n = len(self.qs); a = max(0.0, min(1.0, t / 0.25, (2.8 - t) / 0.35))
            ov3 = Image.new("RGBA", (W, H), (0, 0, 0, 0)); o3 = ImageDraw.Draw(ov3)
            o3.rounded_rectangle((60, 40, W - 60, 225), radius=36, fill=INK + (int(240 * a),))
            hk = self.quiz.get("hook") or f"Only 1 in 10 score {n}/{n}"; hs = 66
            while font(SANS, hs, 800).getlength(hk) > W - 170 and hs > 44: hs -= 2
            o3.text((W // 2, 105), hk, font=font(SANS, hs, 800), fill=PAPER + (int(255 * a),), anchor="mm")
            sub = hook_sub(self.quiz, t); fs = 40
            while font(SANS, fs, 600).getlength(sub) > W - 180 and fs > 26: fs -= 2
            o3.text((W // 2, 180), sub, font=font(SANS, fs, 600), fill=PAPER + (int(220 * a),), anchor="mm")
            im = Image.alpha_composite(im.convert("RGBA"), ov3).convert("RGB")
        return im

# ---------------- audio mix (voice + light music + sfx) ----------------
SR = 44100
def mix_audio(nar24, ev, total, path):
    n = int(total * SR)
    nar = np.interp(np.arange(int(len(nar24) * SR / TSR)) * TSR / SR, np.arange(len(nar24)), nar24)
    rng = np.random.default_rng(7)
    def add(buf, t0, sig):
        i = int(t0 * SR)
        if 0 <= i < len(buf): buf[i:i + len(sig)] += sig[:len(buf) - i]
    def tone(buf, t0, f, dur, decay, vol):
        tt = np.arange(int(dur * SR)) / SR; add(buf, t0, np.sin(2 * np.pi * f * tt) * np.exp(-decay * tt) * vol)
    def scribble(buf, t0, dur, vol):
        m = int(dur * SR); x = rng.standard_normal(m); x = x - np.convolve(x, np.ones(40) / 40, "same")
        tt = np.arange(m) / SR
        env = (0.55 + 0.45 * np.sin(2 * np.pi * 11 * tt)) * np.minimum(1, np.minimum(tt / 0.03, (dur - tt) / 0.03)); add(buf, t0, x * env * vol)
    def swoosh(buf, t0):
        m = int(0.7 * SR); x = np.convolve(rng.standard_normal(m), np.ones(120) / 120, "same"); u = np.arange(m) / m
        x = x * np.sin(np.pi * u) ** 2; add(buf, t0, x / np.abs(x).max() * 0.12)
    music = np.zeros(n + SR); beat = 60 / 108; bass = [110, 110, 130.8, 164.8]; arp = [440, 523.3, 659.3, 523.3]; t = 0.0; k = 0
    while t < total:
        if k % 2 == 0: tone(music, t, bass[(k // 2) % 4], beat * 0.9, 5, 0.55)
        tone(music, t, arp[k % 4] * (1 if (k // 8) % 2 == 0 else 0.75), 0.35, 9, 0.30)
        t += beat / 2; k += 1
    sfx = np.zeros(n + SR)
    for e in ev:
        if e["kind"] == "think":
            for j in range(4): tone(sfx, e["start"] + j * 0.5, 1500 if j % 2 == 0 else 1000, 0.05, 70, 0.5)
        if e["kind"] == "answer":
            for f, v in ((880, 0.5), (1760, 0.25), (2640, 0.12)): tone(sfx, e["start"] - 0.05, f, 0.8, 5, v)
            scribble(sfx, e["start"], 0.4, 0.18)
        if e["kind"] == "question":
            scribble(sfx, e["start"], e["end"] - e["start"], 0.07)
            if e["q"] > 0: swoosh(sfx, e["start"] - 0.3)
    voice = np.zeros(n + SR); voice[:len(nar)] = nar[:n + SR]
    nz = lambda a: a / max(1e-9, np.abs(a).max())
    mix = nz(voice) * 0.95 + nz(sfx) * 0.35 + nz(music) * 0.07
    mix = mix[:n]; mix = mix / np.abs(mix).max() * 0.9
    w = wave.open(path, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes()); w.close()

def main(quiz_path, out_dir):
    quiz = json.load(open(quiz_path)); os.makedirs(out_dir, exist_ok=True)
    assert len(quiz["questions"]) in (5, 10) and all(len(q["options"]) == 3 for q in quiz["questions"]), "need 5 or 10 questions x 3 options"
    nar, ev, total = narrate(quiz)
    json.dump(dict(events=ev, total=total), open(os.path.join(out_dir, "timings.json"), "w"), indent=1)
    # the look changes every day: the scrolling worksheet, or one of four one-question-per-screen styles
    day = _dt.date.fromisoformat(os.environ["QUIZ_DATE"]) if os.environ.get("QUIZ_DATE") else _dt.date.today()
    # a quiz every day: the worksheet on Mondays and Thursdays, the four one-question-per-screen looks rotate on the other days
    style = os.environ.get("QUIZ_STYLE") or ("worksheet" if day.weekday() in (0, 3) else ["show", "neon", "chalk", "pop"][day.toordinal() % 4])
    if style == "worksheet": ws = Worksheet(quiz, ev)
    else:
        from stage_styles import Stage
        ws = Stage(quiz, ev, style, font, SANS, wrap)
    print("style:", style)
    wav = os.path.join(out_dir, "mix.wav"); mix_audio(nar, ev, total, wav)
    silent = os.path.join(out_dir, "video.tmp.mp4"); final = os.path.join(out_dir, "quiz.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    host = (lambda im, t: im) if style == "worksheet" else (lambda im, t: nova_host(im, t, ev, quiz))
    for i in range(int(total * FPS)): p.stdin.write(game_banner(open_banner(host(ws.frame(i / FPS), i / FPS), i / FPS, ev, top=style == "worksheet"), i / FPS, ev).tobytes())
    p.stdin.close(); assert p.wait() == 0, "ffmpeg video encode failed"
    tmp = os.path.join(out_dir, "quiz.tmp.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-shortest", tmp], check=True)
    os.replace(tmp, final); os.remove(silent); print("wrote", final, "duration", total)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
