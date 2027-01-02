"""One-question-per-screen quiz looks, used on days the worksheet style is not chosen.

Every style keeps text large and high-contrast so it is easy to read on a phone:
  show   TV game-show: deep blue, gold-edged answer bars
  neon   black with glowing cyan / pink outlines
  chalk  green chalkboard in a wooden frame
  pop    bright yellow, chunky black-outlined cards with offset shadows
Same interface as make_video.Worksheet: Stage(quiz, events, style).frame(t) -> RGB image.
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920

STYLES = {
    "show":  dict(bg=((8, 14, 60), (30, 8, 90)), panel=(14, 24, 92), edge=(255, 200, 60), text=(255, 255, 255), sub=(190, 200, 255),
                  opt=(20, 34, 120), optedge=(255, 200, 60), good=(40, 190, 90), dim=0.35, chip=(255, 200, 60), chiptext=(20, 14, 60), r=60),
    "neon":  dict(bg=((6, 6, 12), (18, 6, 28)), panel=(12, 12, 22), edge=(0, 230, 255), text=(255, 255, 255), sub=(160, 170, 200),
                  opt=(14, 14, 26), optedge=(255, 60, 180), good=(60, 255, 140), dim=0.3, chip=(0, 230, 255), chiptext=(6, 6, 12), r=26, glow=True),
    "chalk": dict(bg=((30, 70, 52), (22, 56, 42)), panel=None, edge=(240, 236, 220), text=(248, 246, 236), sub=(200, 220, 200),
                  opt=None, optedge=(240, 236, 220), good=(150, 240, 150), dim=0.35, chip=(240, 210, 120), chiptext=(30, 50, 40), r=18, frame=True),
    "pop":   dict(bg=((255, 214, 64), (255, 190, 40)), panel=(255, 255, 255), edge=(20, 20, 20), text=(20, 20, 20), sub=(70, 60, 30),
                  opt=(255, 255, 255), optedge=(20, 20, 20), good=(60, 200, 110), dim=0.45, chip=(20, 20, 20), chiptext=(255, 214, 64), r=24, shadow=True),
}


def ease(u): u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)
def back(u): u = max(0.0, min(1.0, u)); c = 1.7; return 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2


class Stage:
    def __init__(self, quiz, events, style, font, SANS, wrap):
        self.quiz = quiz; self.qs, self.ev, self.S, self.name = quiz["questions"], events, STYLES[style], style
        self.cat = quiz["category"]; self.font, self.SANS, self.wrap = font, SANS, wrap
        self.qstarts = [e["start"] for e in events if e["kind"] == "question"]
        self.bg = self.make_bg()

    def F(self, size, w=700): return self.font(self.SANS, size, w)

    def make_bg(self):
        S = self.S; t = np.linspace(0, 1, H)[:, None, None]
        c1, c2 = np.array(S["bg"][0]), np.array(S["bg"][1])
        arr = (c1 * (1 - t) + c2 * t) * np.ones((1, W, 1))
        if self.name == "chalk":  # chalk dust texture
            arr = arr + np.random.default_rng(1).normal(0, 4, (H, W, 1))
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
        d = ImageDraw.Draw(im)
        if self.name == "show":  # soft spotlight rays
            g = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
            for k in range(9):
                a = -0.9 + k * 0.225
                gd.polygon([(W / 2, -200), (W / 2 + math.sin(a) * 2600 - 90, 2400), (W / 2 + math.sin(a) * 2600 + 90, 2400)], fill=(120, 140, 255, 22))
            im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(30)))
        if self.name == "neon":  # faint grid
            for x in range(0, W, 90): d.line([(x, 0), (x, H)], fill=(40, 30, 70, 255), width=1)
            for y in range(0, H, 90): d.line([(0, y), (W, y)], fill=(40, 30, 70, 255), width=1)
        if self.name == "chalk":  # wooden frame
            d.rectangle((0, 0, W, H), outline=(120, 80, 40, 255), width=34); d.rectangle((30, 30, W - 30, H - 30), outline=(90, 58, 28, 255), width=8)
        if self.name == "pop":  # halftone dots
            for y in range(60, H, 70):
                for x in range(35 if (y // 70) % 2 else 70, W, 70): d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=(255, 235, 140, 255))
        return im

    def box(self, d, ov, xy, fill, edge, width=6, glow=None):
        S = self.S; r = S["r"]
        if S.get("shadow"): d.rounded_rectangle((xy[0] + 12, xy[1] + 12, xy[2] + 12, xy[3] + 12), r, fill=(20, 20, 20, 255))
        if glow:  # blur only the box's own area: much faster than blurring the whole frame
            pad = 40; x0, y0, x1, y1 = [int(v) for v in xy]
            g = Image.new("RGBA", (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), (0, 0, 0, 0))
            ImageDraw.Draw(g).rounded_rectangle((pad, pad, pad + x1 - x0, pad + y1 - y0), r, outline=glow + (255,), width=14)
            ov.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)), (max(0, x0 - pad), max(0, y0 - pad)))
        if fill is None:  # chalk: hand-drawn double outline
            d.rounded_rectangle(xy, r, outline=edge + (230,), width=4)
            d.rounded_rectangle((xy[0] + 3, xy[1] - 2, xy[2] - 2, xy[3] + 3), r, outline=edge + (110,), width=2)
        else:
            d.rounded_rectangle(xy, r, fill=fill + (255,), outline=edge + (255,), width=width)

    def frame(self, t):
        S = self.S; im = self.bg.copy(); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        outro = [e for e in self.ev if e["kind"] == "outro"]
        if outro and t >= outro[0]["start"]:
            self.ranks(d, ov, t - outro[0]["start"]); return Image.alpha_composite(im, ov).convert("RGB")
        i = max([k for k, s in enumerate(self.qstarts) if t >= s - 0.3] or [0]); q = self.qs[i]; n = len(self.qs)
        # question 1 is fully on screen from frame 0 (no slide/fade-in), like the 12:25 puzzles: the opening frame is
        # what scrollers judge in the first ~1.7 s and what Instagram shows as the cover; the puzzles (all options visible
        # at once) reached 1,100-1,800 IG views on 4 of their last 4 runs vs the quiz's 2 of 7 (16-22 Dec)
        qs = self.qstarts[i]; u = 1.0 if i == 0 else ease((t - (qs - 0.3)) / 0.35)
        dy = int((1 - u) * 80)
        # progress chip + bar
        d.rounded_rectangle((W / 2 - 150, 210, W / 2 + 150, 280), 35, fill=S["chip"] + (255,))
        d.text((W / 2, 245), f"QUESTION {i + 1}/{n}", font=self.F(36, 800), fill=S["chiptext"] + (255,), anchor="mm")
        d.text((W / 2, 325), self.cat.upper(), font=self.F(34, 700), fill=S["sub"] + (255,), anchor="mm")
        seg = 800 / n
        for k in range(n):
            col = S["good"] if k < i else (S["chip"] if k == i else S["sub"])
            d.rounded_rectangle((140 + k * seg + 4, 370, 140 + (k + 1) * seg - 4, 382), 6, fill=col + (255 if k <= i else 90,))
        # question panel
        qf = self.F(66, 800); lines = self.wrap(q["text"], qf, 840)
        if len(lines) > 3: qf = self.F(56, 800); lines = self.wrap(q["text"], qf, 860)
        lh = qf.size + 18; ph = len(lines) * lh + 90; top = 470 + dy
        self.box(d, ov, (70, top, W - 70, top + ph), S["panel"], S["edge"], glow=S["edge"] if S.get("glow") else None)
        for k, l in enumerate(lines):
            d.text((W / 2, top + 45 + k * lh + lh / 2 - 9), l, font=qf, fill=S["text"] + (int(255 * u),), anchor="mm")
        # options
        think = next((e for e in self.ev if e["kind"] == "think" and e["q"] == i), None)
        ans = next((e for e in self.ev if e["kind"] == "answer" and e["q"] == i), None)
        revealed = ans is not None and t >= ans["start"]
        oy = top + ph + 70
        for k, o in enumerate(q["options"]):
            a = 1.0 if i == 0 else ease((t - (qs + 0.15 * k)) / 0.3)
            if a <= 0: continue
            y0 = oy + k * 200 + int((1 - a) * 60); box = (110, y0, W - 110, y0 + 160)
            correct = k == q["answer"]
            fill, edge = S["opt"], S["optedge"]
            if revealed and correct: fill, edge = S["good"], S["good"] if S["opt"] is not None else S["good"]
            self.box(d, ov, box, fill, edge, glow=(S["good"] if (revealed and correct) else S["optedge"]) if S.get("glow") else None)
            alpha = 255 if (not revealed or correct) else int(255 * S["dim"])
            tc = S["text"]
            if revealed and correct: tc = {"show": (255, 255, 255), "pop": (20, 20, 20), "neon": (6, 6, 12), "chalk": (16, 40, 28)}[self.name]
            d.text((180, y0 + 80), "ABC"[k], font=self.F(60, 800), fill=(S["chip"] if not (revealed and correct) else tc) + (alpha,), anchor="mm")
            of = self.F(58, 700)
            while of.getlength(o) > 700 and of.size > 36: of = self.F(of.size - 4, 700)
            d.text((240, y0 + 80), o, font=of, fill=tc + (alpha,), anchor="lm")
            if revealed and correct:
                p = ease((t - ans["start"]) / 0.3); cx, cy = W - 190, y0 + 80
                d.line([(cx - 30, cy), (cx - 8, cy + 24)], fill=tc + (int(255 * p),), width=12)
                d.line([(cx - 8, cy + 24), (cx + 36, cy - 28)], fill=tc + (int(255 * p),), width=12)
        # countdown bar under the options
        if think and think["start"] <= t < think["end"]:
            f = 1 - (t - think["start"]) / (think["end"] - think["start"]); y = oy + 3 * 200 + 20
            d.rounded_rectangle((140, y, W - 140, y + 30), 15, fill=S["sub"] + (70,))
            d.rounded_rectangle((140, y, 140 + (W - 280) * f, y + 30), 15, fill=(S["good"] if f > 0.4 else (255, 90, 80)) + (255,))
            d.text((W / 2, y + 90), str(math.ceil((think["end"] - t))), font=self.F(80, 800), fill=S["text"] + (255,), anchor="mm")
        # hook over the first question (never a separate title screen)
        if t < 2.8:
            a = max(0.0, min(1.0, (2.8 - t) / 0.35))   # on from frame 0 (cover + first glance), fades out
            # kept above the bottom 310 px, which YouTube's title/channel bar and Instagram's caption cover
            # (safe-zone guides, Dec 2026: Shorts bottom 300 px, Reels 310 px); it used to sit at 1590-1760, mostly hidden.
            # Sits just under the options, no lower than 1460-1610 unless a long question pushes the options down
            # (then just under them, so it never covers an answer).
            y = max(min(oy + 560 + 26, H - 310 - 150), oy + 560 + 14)
            d.rounded_rectangle((80, y, W - 80, y + 150), 40, fill=S["chip"] + (int(245 * a),))
            hk = self.quiz.get("hook") or f"Only 1 in 10 score {n}/{n}"; hf = self.F(60, 800)
            while hf.getlength(hk) > W - 200 and hf.size > 42: hf = self.F(hf.size - 2, 800)
            d.text((W / 2, y + 55), hk, font=hf, fill=S["chiptext"] + (int(255 * a),), anchor="mm")
            parts = [x for x in (self.quiz.get("day_line"), self.quiz.get("prev_line")) if x] or ["answer before the timer runs out"]
            sub = parts[0] if t < 1.4 or len(parts) == 1 else parts[1]; f = self.F(36, 600)
            while f.getlength(sub) > W - 200 and f.size > 26: f = self.F(f.size - 2, 600)
            d.text((W / 2, y + 113), sub, font=f, fill=S["chiptext"] + (int(230 * a),), anchor="mm")
        return Image.alpha_composite(im, ov).convert("RGB")

    def ranks(self, d, ov, u):
        S = self.S; n = len(self.qs); a = int(255 * ease(u / 0.4))
        rk = [("10/10", "Genius"), ("7-9", "Sharp"), ("4-6", "Getting there"), ("0-3", "Rookie")] if n == 10 else [("5/5", "Genius"), ("3-4", "Sharp"), ("0-2", "Rookie")]
        top = 560; bh = 260 + 130 * len(rk)
        self.box(d, ov, (90, top, W - 90, top + bh), S["panel"], S["edge"], glow=S["edge"] if S.get("glow") else None)
        d.text((W / 2, top + 100), "YOUR SCORE?", font=self.F(86, 800), fill=S["text"] + (a,), anchor="mm")
        for k, (sc, nm) in enumerate(rk):
            y = top + 230 + k * 130
            col = S["good"] if k == 0 else ((255, 90, 80) if k == len(rk) - 1 else S["text"])
            d.text((200, y), sc, font=self.F(72, 800), fill=col + (a,), anchor="lm")
            d.text((480, y), nm, font=self.F(64, 600), fill=S["text"] + (a,), anchor="lm")
        d.text((W / 2, top + bh + 110), "Comment your score below", font=self.F(54, 700), fill=S["text"] + (a,), anchor="mm")
