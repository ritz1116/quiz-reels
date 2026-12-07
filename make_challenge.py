"""Render a 'brain challenge' Short (1080x1920 MP4) with no API calls and no voice: Pillow frames + numpy sound + ffmpeg.

Usage: python make_challenge.py <odd|count|track> <seed> out_dir   -> out_dir/challenge.mp4 + out_dir/meta.json
Templates:
  odd    find the one different glyph in a grid, then circle it
  count  count the circles of one colour in a scatter, then reveal the number
  track  watch three cups shuffle and say where the ball is, then lift the cup
Everything (shapes, colours, positions, shuffles) is drawn from the seed, so each day's video is different.
"""
import sys, os, json, math, random, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import make_video as mv

W, H, FPS, SR = mv.W, mv.H, mv.FPS, 44100
SANS, font, ease = mv.SANS, mv.font, mv.ease
WHITE = (255, 255, 255); MUTE = (170, 178, 210)
THEMES = [  # (bg top, bg bottom, accent, accent2)
    ((12, 18, 44), (46, 26, 104), (255, 196, 61), (120, 200, 255)),
    ((8, 40, 52), (16, 90, 96), (255, 140, 90), (160, 255, 220)),
    ((40, 14, 44), (110, 28, 80), (255, 214, 102), (255, 150, 200)),
    ((14, 22, 60), (24, 70, 150), (120, 255, 170), (255, 230, 120)),
]


def make_bg(th):
    t = np.linspace(0, 1, H)[:, None, None]
    c1, c2 = np.array(th[0]), np.array(th[1])
    arr = (c1 * (1 - t) + c2 * t) * np.ones((1, W, 1))
    im = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    gd.ellipse((W - 520, 200, W + 280, 1000), fill=th[2] + (46,)); gd.ellipse((-300, 1200, 520, 2000), fill=th[3] + (40,))
    return Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(130))).convert("RGB")


class Base:
    HOOK, REVEAL, OUTRO = 1.6, 3.2, 2.6

    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.th = THEMES[seed % len(THEMES)]
        self.bg = make_bg(self.th)
        self.setup()
        self.t_play = self.HOOK
        self.t_rev = self.t_play + self.play_len
        self.t_out = self.t_rev + self.REVEAL
        self.total = self.t_out + self.OUTRO

    # ---- shared drawing -------------------------------------------------
    def header(self, d, title, sub=None):
        acc = self.th[2]
        d.rounded_rectangle((W // 2 - 230, 70, W // 2 + 230, 150), radius=40, fill=acc + (255,))
        d.text((W // 2, 110), "BRAIN CHALLENGE", font=font(SANS, 36, 800), fill=(24, 20, 60, 255), anchor="mm")
        d.text((W // 2, 235), title, font=font(SANS, 70, 800), fill=WHITE + (255,), anchor="mm")
        if sub: d.text((W // 2, 310), sub, font=font(SANS, 40, 600), fill=MUTE + (255,), anchor="mm")

    def countdown(self, d, left, total):
        cx, cy, r = W // 2, 1690, 92
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 30))
        frac = max(0.0, min(1.0, left / total))
        if frac > 0: d.arc((cx - r, cy - r, cx + r, cy + r), start=-90, end=-90 + 360 * frac, fill=self.th[2] + (255,), width=14)
        d.text((cx, cy), str(max(1, math.ceil(left))), font=font(SANS, 84, 800), fill=WHITE + (255,), anchor="mm")

    def outro(self, im, t):
        u = ease((t - (self.t_out - 0.2)) / 0.5)
        if u <= 0: return im
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        d.rectangle((0, 0, W, H), fill=(10, 12, 34, int(235 * u)))
        a = int(255 * u)
        d.text((W // 2, 760), "Comment your answer!", font=font(SANS, 96, 800), fill=WHITE + (a,), anchor="mm")
        d.text((W // 2, 930), "Got it right? Tell us below", font=font(SANS, 52, 600), fill=MUTE + (a,), anchor="mm")
        d.text((W // 2, 1150), "FOLLOW QUIZNOVA", font=font(SANS, 84, 800), fill=self.th[2] + (a,), anchor="mm")
        d.text((W // 2, 1250), "a new challenge every day", font=font(SANS, 50, 700), fill=MUTE + (a,), anchor="mm")
        return Image.alpha_composite(im, ov)

    def frame(self, t):
        im = self.bg.convert("RGBA"); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        if t < self.t_play:  # hook
            u = ease(t / 0.35) * (1 - ease((t - (self.t_play - 0.3)) / 0.3))
            d.text((W // 2, 760), self.hook_line, font=font(SANS, 120, 800), fill=WHITE + (int(255 * u),), anchor="mm")
            d.text((W // 2, 920), self.hook_sub, font=font(SANS, 54, 700), fill=self.th[2] + (int(255 * u),), anchor="mm")
        elif t < self.t_rev: self.play(ov, d, t - self.t_play)
        else: self.reveal(ov, d, t - self.t_rev)
        im = Image.alpha_composite(im, ov)
        return self.outro(im, t).convert("RGB")

    # ---- sound ----------------------------------------------------------
    def audio(self, path):
        n = int(self.total * SR); rng = np.random.default_rng(3)
        def add(buf, t0, sig):
            i = int(t0 * SR)
            if 0 <= i < len(buf): buf[i:i + len(sig)] += sig[:len(buf) - i]
        def tone(buf, t0, f, dur, decay, vol):
            tt = np.arange(int(dur * SR)) / SR; add(buf, t0, np.sin(2 * np.pi * f * tt) * np.exp(-decay * tt) * vol)
        def swoosh(buf, t0, dur=0.5, vol=0.2):
            m = int(dur * SR); x = np.convolve(rng.standard_normal(m), np.ones(100) / 100, "same"); u = np.arange(m) / m
            add(buf, t0, x * np.sin(np.pi * u) ** 2 / max(1e-9, np.abs(x).max()) * vol)
        music = np.zeros(n + SR); beat = 60 / 100; bass = [98, 98, 130.8, 116.5]; pad = [392, 466.2, 523.3, 466.2]; t = 0.0; k = 0
        while t < self.total:
            if k % 2 == 0: tone(music, t, bass[(k // 2) % 4], beat * 0.95, 4, 0.5)
            tone(music, t, pad[k % 4], 0.35, 8, 0.22); t += beat / 2; k += 1
        sfx = np.zeros(n + SR)
        swoosh(sfx, 0.1, 0.6, 0.25)
        for ts in self.tick_times(): tone(sfx, ts, 1500, 0.06, 90, 0.5)
        for ts in self.swoosh_times(): swoosh(sfx, ts, 0.4, 0.18)
        for tr in self.ding_times():
            for f, v in ((784, 0.5), (1175, 0.3), (1568, 0.2)): tone(sfx, tr, f, 0.9, 4, v)
        nz = lambda a: a / max(1e-9, np.abs(a).max())
        mix = (nz(sfx) * 0.55 + nz(music) * 0.12)[:n]; mix = mix / np.abs(mix).max() * 0.9
        w = wave.open(path, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes()); w.close()

    def tick_times(self): return []
    def swoosh_times(self): return []
    def ding_times(self): return [self.t_rev]


class Odd(Base):
    PAIRS = [("O", "Q"), ("E", "F"), ("6", "9"), ("M", "N"), ("b", "d"), ("C", "G"), ("8", "B")]
    play_len = 8.0

    def setup(self):
        self.a, self.b = self.rng.choice(self.PAIRS)
        self.cols, self.rows, self.cell = 7, 8, 140
        self.x0, self.y0 = (W - self.cols * self.cell) // 2, 360
        self.odd = (self.rng.randrange(self.rows), self.rng.randrange(self.cols))
        self.hook_line, self.hook_sub = "FIND THE ODD ONE", f"you have {int(self.play_len)} seconds"
        self.title = "Which one is different?"
        self.answer = f"Row {self.odd[0] + 1}, column {self.odd[1] + 1}"
        self.grid = self.draw_grid()

    def centre(self, r, c): return self.x0 + c * self.cell + self.cell // 2, self.y0 + r * self.cell + self.cell // 2

    def draw_grid(self):
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov); f = font(SANS, 104, 700)
        for r in range(self.rows):
            for c in range(self.cols):
                x, y = self.centre(r, c)
                d.text((x, y), self.b if (r, c) == self.odd else self.a, font=f, fill=(235, 238, 255, 255), anchor="mm")
        return ov

    def tick_times(self): return [self.t_play + i for i in range(int(self.play_len))]

    def play(self, ov, d, t):
        ov.alpha_composite(self.grid); self.header(d, self.title); self.countdown(d, self.play_len - t, self.play_len)

    def reveal(self, ov, d, t):
        ov.alpha_composite(self.grid); self.header(d, "Found it?")
        x, y = self.centre(*self.odd); u = ease(t / 0.4); pulse = 1 + 0.08 * math.sin(t * 8)
        for rr, w, a in ((92 * pulse, 10, 255), (120 * pulse, 4, 120)):
            d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=self.th[2] + (int(a * u),), width=w)
        d.text((W // 2, 1640), f"{self.b}  was hiding among the {self.a}s", font=font(SANS, 56, 800), fill=WHITE + (int(255 * u),), anchor="mm")


class Count(Base):
    play_len = 8.0
    COLS = [((90, 170, 255), "BLUE"), ((255, 120, 120), "RED"), ((120, 230, 150), "GREEN"), ((255, 210, 90), "YELLOW")]

    def setup(self):
        self.target_i = self.rng.randrange(len(self.COLS)); self.k = self.rng.randint(5, 11)
        others = self.rng.randint(12, 18); pts = []
        tries = 0
        while len(pts) < self.k + others and tries < 20000:
            tries += 1; r = self.rng.randint(30, 46); x = self.rng.randint(110, W - 110); y = self.rng.randint(420, 1500)
            if all((x - px) ** 2 + (y - py) ** 2 > (r + pr + 14) ** 2 for px, py, pr, _ in pts): pts.append((x, y, r, None))
        self.rng.shuffle(pts)
        tcols = [i for i in range(len(self.COLS)) if i != self.target_i]
        self.circles = [(x, y, r, self.target_i if i < self.k else self.rng.choice(tcols)) for i, (x, y, r, _) in enumerate(pts)]
        self.k = sum(1 for c in self.circles if c[3] == self.target_i)
        self.name = self.COLS[self.target_i][1]
        self.hook_line, self.hook_sub = f"COUNT THE {self.name}", f"circles in {int(self.play_len)} seconds"
        self.answer = str(self.k)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        for x, y, r, ci in self.circles: d.ellipse((x - r, y - r, x + r, y + r), fill=self.COLS[ci][0] + (255,))
        self.layer = ov

    def tick_times(self): return [self.t_play + i for i in range(int(self.play_len))]

    def play(self, ov, d, t):
        ov.alpha_composite(self.layer); self.header(d, f"How many {self.name} circles?"); self.countdown(d, self.play_len - t, self.play_len)

    def reveal(self, ov, d, t):
        ov.alpha_composite(self.layer); self.header(d, f"{self.name} circles"); u = ease(t / 0.5)
        for x, y, r, ci in self.circles:
            if ci == self.target_i: d.ellipse((x - r - 10, y - r - 10, x + r + 10, y + r + 10), outline=WHITE + (int(255 * u),), width=6)
        d.rounded_rectangle((W // 2 - 190, 1560, W // 2 + 190, 1760), radius=50, fill=(10, 12, 34, 230), outline=self.th[2] + (255,), width=6)
        d.text((W // 2, 1660), str(self.k), font=font(SANS, 150, 800), fill=self.th[2] + (int(255 * u),), anchor="mm")


class Track(Base):
    SWAPS, SWAP_T, SHOW, GUESS = 8, 0.5, 1.6, 3.0

    def setup(self):
        self.ball = self.rng.randrange(3); self.slots = [270, 540, 810]
        order = [0, 1, 2]; self.swaps = []; self.orders = [list(order)]
        prev = None
        for _ in range(self.SWAPS):
            a, b = self.rng.sample(range(3), 2)
            while (a, b) == prev or (b, a) == prev: a, b = self.rng.sample(range(3), 2)
            prev = (a, b); self.swaps.append((a, b))
            order[a], order[b] = order[b], order[a]; self.orders.append(list(order))
        self.final_slot = self.orders[-1].index(self.ball)  # slot where the ball's cup ends
        self.play_len = self.SHOW + 0.5 + self.SWAPS * self.SWAP_T + 0.3 + self.GUESS
        self.t_shuffle = self.SHOW + 0.5
        self.hook_line, self.hook_sub = "WHERE IS THE BALL?", "watch the cups closely"
        self.answer = f"cup {self.final_slot + 1}"
        self.cy = 1000

    def swoosh_times(self): return [self.t_play + self.t_shuffle + i * self.SWAP_T for i in range(self.SWAPS)]
    def tick_times(self):
        g0 = self.t_play + self.t_shuffle + self.SWAPS * self.SWAP_T + 0.3
        return [g0 + i for i in range(int(self.GUESS))]

    def cup_pos(self, cup, lt):
        """x, y-offset of the cup that started in slot `cup` at local time lt."""
        ts = lt - self.t_shuffle
        if ts <= 0: return self.slots[cup], 0
        i = min(int(ts / self.SWAP_T), self.SWAPS); u = ease((ts - i * self.SWAP_T) / self.SWAP_T)
        if i >= self.SWAPS: return self.slots[self.orders[-1].index(cup)], 0
        before = self.orders[i]; sa = before.index(cup); a, b = self.swaps[i]
        if sa not in (a, b): return self.slots[sa], 0
        sb = b if sa == a else a
        x = self.slots[sa] + (self.slots[sb] - self.slots[sa]) * u
        return x, (-70 if sa == a else 70) * math.sin(math.pi * u)

    def draw_cup(self, d, x, y, lift=0):
        w, h = 230, 270; top = y - h // 2 - lift
        d.polygon([(x - w * 0.36, top), (x + w * 0.36, top), (x + w * 0.5, top + h), (x - w * 0.5, top + h)], fill=self.th[2] + (255,))
        d.rounded_rectangle((x - w * 0.42, top - 18, x + w * 0.42, top + 18), radius=16, fill=(255, 255, 255, 70))
        d.polygon([(x - w * 0.2, top + 30), (x - w * 0.1, top + 30), (x - w * 0.18, top + h - 20), (x - w * 0.3, top + h - 20)], fill=(255, 255, 255, 60))

    def draw_ball(self, d, x, y):
        r = 44; d.ellipse((x - r, y - r + 6, x + r, y + r + 6), fill=(0, 0, 0, 60)); d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255))
        d.ellipse((x - r * 0.5, y - r * 0.6, x - r * 0.1, y - r * 0.2), fill=(255, 255, 255, 255)); d.ellipse((x - r, y - r, x + r, y + r), outline=self.th[3] + (255,), width=6)

    def scene(self, d, lt, reveal_u=0.0):
        base_y = self.cy
        lift0 = 0
        if lt < self.SHOW: lift0 = 150 * (ease(lt / 0.3) if lt < self.SHOW - 0.35 else 1 - ease((lt - (self.SHOW - 0.35)) / 0.35))
        # ball sits under whichever cup it started with; follow that cup
        bx, by = self.cup_pos(self.ball, lt)
        if lt < self.SHOW + 0.01 or reveal_u > 0 or True: pass
        show_ball = lt < self.SHOW or reveal_u > 0
        for cup in range(3):
            x, yo = self.cup_pos(cup, lt)
            if cup == self.ball and show_ball:
                self.draw_ball(d, x, base_y + yo + 90)
            lift = lift0 if cup == self.ball else 0
            if reveal_u > 0 and cup == self.ball: lift = 170 * reveal_u
            self.draw_cup(d, x, base_y + yo, lift)

    def play(self, ov, d, t):
        self.header(d, "Where is the ball?", "follow the cups" if t < self.t_shuffle + self.SWAPS * self.SWAP_T else "pick a cup: 1, 2 or 3")
        self.scene(d, t)
        g0 = self.t_shuffle + self.SWAPS * self.SWAP_T + 0.3
        if t >= g0:
            for i, x in enumerate(self.slots): d.text((x, 1260), str(i + 1), font=font(SANS, 90, 800), fill=WHITE + (255,), anchor="mm")
            self.countdown(d, self.GUESS - (t - g0), self.GUESS)

    def reveal(self, ov, d, t):
        self.header(d, "It was here!", f"{self.answer}")
        u = ease(t / 0.5); self.scene(d, self.play_len, reveal_u=u)
        x = self.slots[self.final_slot]; d.text((x, 1260), str(self.final_slot + 1), font=font(SANS, 110, 800), fill=self.th[2] + (255,), anchor="mm")


class Hunt(Base):
    """Dense, overlapping, rotated birds (own vector shape). One bird has a slightly different green."""
    play_len = 10.0
    PX0, PY0, PX1, PY1 = 40, 380, 1040, 1580

    def sprite(self, col, size=190):
        S = size * 3; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); u = S / 100.0
        dark = tuple(max(0, c - 55) for c in col[:3]) + (255,)
        d.polygon([(8 * u, 80 * u), (46 * u, 52 * u), (52 * u, 62 * u), (14 * u, 92 * u)], fill=dark)       # tail
        d.ellipse((24 * u, 34 * u, 76 * u, 78 * u), fill=col)                                                 # body
        d.ellipse((58 * u, 14 * u, 88 * u, 44 * u), fill=col)                                                 # head
        d.polygon([(84 * u, 22 * u), (99 * u, 32 * u), (84 * u, 38 * u)], fill=(238, 238, 240, 255))        # beak
        d.polygon([(30 * u, 44 * u), (62 * u, 40 * u), (52 * u, 70 * u), (28 * u, 64 * u)], fill=dark)       # wing
        d.ellipse((70 * u, 22 * u, 76 * u, 28 * u), fill=(255, 255, 255, 255))
        return im.resize((size, size), Image.LANCZOS)

    def setup(self):
        BLACK = (22, 22, 26, 255); GREEN = (96, 176, 52, 255)
        diff = [(122, 190, 40, 255), (70, 170, 82, 255), (110, 160, 40, 255)][self.rng.randrange(3)]
        sp = {"k": self.sprite(BLACK), "g": self.sprite(GREEN), "o": self.sprite(diff)}
        n = 92; items = []
        for i in range(n):
            items.append((self.rng.choice("kgg"), self.rng.uniform(0, 360), self.rng.uniform(0.85, 1.15),
                          self.rng.randint(self.PX0 + 20, self.PX1 - 20), self.rng.randint(self.PY0 + 20, self.PY1 - 20)))
        ox = self.rng.randint(self.PX0 + 140, self.PX1 - 140); oy = self.rng.randint(self.PY0 + 140, self.PY1 - 140)
        items.append(("o", self.rng.uniform(0, 360), 1.0, ox, oy))   # last = on top, fully visible
        self.odd_xy = (ox, oy)
        panel = Image.new("RGBA", (W, H), (0, 0, 0, 0)); pd = ImageDraw.Draw(panel)
        mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).rounded_rectangle((self.PX0, self.PY0, self.PX1, self.PY1), radius=36, fill=255)
        pd.rounded_rectangle((self.PX0, self.PY0, self.PX1, self.PY1), radius=36, fill=(250, 250, 248, 255))
        for k, ang, sc, x, y in items:
            im = sp[k]; im = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS).rotate(ang, expand=True, resample=Image.BICUBIC)
            panel.paste(im, (x - im.width // 2, y - im.height // 2), im)
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0)); out.paste(panel, (0, 0), mask)
        self.layer = out
        self.hook_line, self.hook_sub = "FIND THE ODD BIRD", f"one green is different - {int(self.play_len)} seconds"
        self.answer = "the lighter green bird"

    def tick_times(self): return [self.t_play + i for i in range(int(self.play_len))]

    def play(self, ov, d, t):
        ov.alpha_composite(self.layer); self.header(d, "Spot the different bird", "one green is a different shade")
        self.countdown(d, self.play_len - t, self.play_len)

    def reveal(self, ov, d, t):
        ov.alpha_composite(self.layer); self.header(d, "Found it?"); x, y = self.odd_xy; u = ease(t / 0.4); pulse = 1 + 0.08 * math.sin(t * 8)
        for rr, w in ((95 * pulse, 10), (125 * pulse, 4)):
            d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=(255, 70, 90, int(255 * u)), width=w)


def fit_text(d, y, text, size, weight, fill, maxw=W - 120):
    """centred text that shrinks until it fits the screen width"""
    while size > 24 and d.textlength(text, font=font(SANS, size, weight)) > maxw: size -= 4
    d.text((W // 2, y), text, font=font(SANS, size, weight), fill=fill, anchor="mm")


class Stop(Hunt):
    """Pause-at-the-perfect-moment, 3 rounds that get faster. Starts straight on the action (no title card):
    kind 'fit' = bird sweeps and spins into its outline; 'match' = two birds cross and overlap exactly once."""
    HOOK, OUTRO = 0.0, 3.0
    SZ, CY, A, OM = 300, 1000, 330, 60.0
    ROUND_LEN, REV_LEN = 6.0, 2.2
    SPEEDS = [(1.5, "ROUND 1 of 3", "slow"), (1.05, "ROUND 2 of 3", "faster"), (0.75, "ROUND 3 of 3", "insane")]
    kind = "fit"

    def setup(self):
        cols = [(96, 176, 52, 255), (240, 150, 40, 255), (70, 150, 230, 255), (230, 80, 120, 255)]
        self.rounds = []
        for r, (half, label, speed) in enumerate(self.SPEEDS):
            spr = self.sprite(cols[(self.rng.randrange(4) + r) % 4], self.SZ)
            tgt = self.rng.uniform(0, 360)
            al = spr.split()[3].rotate(tgt, expand=True, resample=Image.BICUBIC)
            edge = ImageChops.subtract(al.filter(ImageFilter.MaxFilter(13)), al)
            self.rounds.append(dict(spr=spr, tgt=tgt, dirn=self.rng.choice((-1, 1)), half=half, label=label, speed=speed,
                                    tm=round(self.rng.uniform(2.6, 4.6), 1), om=40.0 if self.kind == "match" else self.OM,
                                    edge=edge, fillm=al.point(lambda v: 70 if v > 128 else 0)))
        self.cx = W // 2
        self.play_len = len(self.rounds) * (self.ROUND_LEN + self.REV_LEN) - self.REVEAL
        self.hook_line = "PAUSE AT THE PERFECT FIT" if self.kind == "fit" else "PAUSE WHEN THEY MATCH"
        self.answer = " / ".join(f"{r['tm']:.1f}s" for r in self.rounds)

    def starts(self): return [self.t_play + i * (self.ROUND_LEN + self.REV_LEN) for i in range(len(self.rounds))]
    def tick_times(self): return []
    def swoosh_times(self): return self.starts()
    def ding_times(self): return [s + self.ROUND_LEN for s in self.starts()]

    def pos(self, R, lt, which=0):
        k = lt - R["tm"]; sg = 1 if which == 0 else -1; hf = R["half"]
        if self.kind == "fit":
            return (self.cx + R["dirn"] * self.A * math.sin(math.pi * k / hf), self.CY + 80 * math.sin(math.pi * k / (hf * 0.5)),
                    R["tgt"] + R["om"] * k * R["dirn"] / hf * 1.5)
        return (self.cx + sg * R["dirn"] * self.A * math.sin(math.pi * k / hf), self.CY + sg * 90 * math.sin(math.pi * k / (hf * 0.5)),
                R["tgt"] + sg * R["om"] * k / hf * 1.5)

    def blit(self, ov, R, x, y, ang):
        im = R["spr"].rotate(ang, expand=True, resample=Image.BICUBIC)
        ov.paste(im, (int(x - im.width / 2), int(y - im.height / 2)), im)

    def outline(self, ov, R, col):
        w, h = R["edge"].size; ox, oy = int(self.cx - w / 2), int(self.CY - h / 2)
        fill = Image.new("RGBA", (w, h), (255, 255, 255, 0)); fill.putalpha(R["fillm"]); ov.paste(fill, (ox, oy), fill)
        ln = Image.new("RGBA", (w, h), col); ln.putalpha(R["edge"]); ov.paste(ln, (ox, oy), ln)

    def scene(self, ov, R, lt, col=(255, 255, 255, 235)):
        if self.kind == "fit": self.outline(ov, R, col); self.blit(ov, R, *self.pos(R, lt))
        else: self.blit(ov, R, *self.pos(R, lt, 0)); self.blit(ov, R, *self.pos(R, lt, 1))

    def frame(self, t):
        im = self.bg.convert("RGBA"); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        if t >= self.t_out:
            return self.outro_frame(im, t - self.t_out)
        st = self.starts(); i = max(k for k in range(len(st)) if t >= st[k]); R = self.rounds[i]; lt = t - st[i]
        acc = self.th[2]
        # round pill + dots (small, fits the screen)
        d.rounded_rectangle((W // 2 - 200, 90, W // 2 + 200, 160), radius=35, fill=acc + (255,))
        d.text((W // 2, 125), R["label"], font=font(SANS, 38, 800), fill=(24, 20, 60, 255), anchor="mm")
        fit_text(d, 215, R["speed"].upper(), 44, 700, MUTE + (255,))
        if lt < self.ROUND_LEN:
            self.scene(ov, R, lt)
            d.text((W // 2, 1560), f"{lt:0.1f}s", font=font(SANS, 120, 800), fill=WHITE + (255,), anchor="mm")
            # closeness meter: fills up as the perfect moment approaches, then drains again
            close = max(0.0, 1 - abs(lt - R["tm"]) / 1.2)
            d.rounded_rectangle((240, 1660, 840, 1690), radius=15, fill=(255, 255, 255, 40))
            if close > 0:
                c = (80, 230, 140) if close > 0.85 else acc
                d.rounded_rectangle((240, 1660, 240 + 600 * close, 1690), radius=15, fill=c + (255,))
            fit_text(d, 1745, "pause now?" if close > 0.85 else "pause at the perfect moment", 42, 700, MUTE + (255,))
        else:
            u = ease((lt - self.ROUND_LEN) / 0.35); g = (80, 230, 140, 255)
            if self.kind == "fit": self.outline(ov, R, g); self.blit(ov, R, *self.pos(R, R["tm"]))
            else: self.scene(ov, R, R["tm"])
            d.text((W // 2, 1560), f"{R['tm']:.1f}s", font=font(SANS, 130, 800), fill=g[:3] + (int(255 * u),), anchor="mm")
            fit_text(d, 1690, "PERFECT! Did you get it?", 52, 800, WHITE + (int(255 * u),))
        if t < 2.6:  # hook over the action, never a separate title card
            a = min(1.0, t / 0.25, (2.6 - t) / 0.3); a8 = int(255 * max(0.0, a))
            d.rounded_rectangle((70, 300, W - 70, 470), radius=36, fill=(255, 255, 255, int(235 * max(0.0, a))))
            fit_text(d, 350, "Only 1 in 20 nail all 3", 62, 800, (24, 20, 60, a8), maxw=W - 200)
            fit_text(d, 425, "pause the video at the perfect moment", 40, 700, (70, 60, 110, a8), maxw=W - 200)
        return Image.alpha_composite(im, ov).convert("RGB")

    def outro_frame(self, im, u):
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov); a = int(255 * ease(u / 0.4))
        fit_text(d, 640, "How close did you get?", 92, 800, WHITE + (a,))
        fit_text(d, 790, "Comment your 3 times", 64, 800, self.th[2] + (a,))
        fit_text(d, 880, "Which round got you?", 50, 700, MUTE + (a,))
        fit_text(d, 1120, "Follow QuizNova for daily challenges", 46, 700, MUTE + (a,))
        return Image.alpha_composite(im, ov).convert("RGB")


class Match(Stop): kind = "match"


TEMPLATES = {"odd": Odd, "count": Count, "track": Track, "hunt": Hunt, "fit": Stop, "match": Match}


def render(kind, seed, out_dir, preview=False):
    os.makedirs(out_dir, exist_ok=True)
    ch = TEMPLATES[kind](seed)
    if preview:
        pts = (("a", ch.t_play + 0.5), ("b", ch.t_play + ch.play_len - 1.2), ("c", ch.t_rev + 1.5))
        if isinstance(ch, Stop):
            st = ch.starts(); pts = (("a", 1.0), ("b", st[1] + ch.rounds[1]["tm"] - 0.1), ("c", st[2] + ch.ROUND_LEN + 1), ("d", ch.t_out + 1.5))
        for name, t in pts:
            ch.frame(t).save(os.path.join(out_dir, f"{kind}_{name}.png"))
        return ch
    wav = os.path.join(out_dir, "c.wav"); ch.audio(wav)
    silent = os.path.join(out_dir, "c.silent.mp4"); final = os.path.join(out_dir, "challenge.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for i in range(int(ch.total * FPS)): p.stdin.write(ch.frame(i / FPS).tobytes())
    p.stdin.close(); assert p.wait() == 0, "ffmpeg video encode failed"
    tmp = os.path.join(out_dir, "c.tmp.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-shortest", tmp], check=True)
    os.replace(tmp, final); os.remove(silent)
    json.dump(dict(kind=kind, seed=seed, answer=ch.answer, hook=ch.hook_line, duration=round(ch.total, 1)), open(os.path.join(out_dir, "meta.json"), "w"))
    print("wrote", final, "duration", round(ch.total, 1), "answer", ch.answer)
    return ch


if __name__ == "__main__":
    render(sys.argv[1], int(sys.argv[2]), sys.argv[3], preview=len(sys.argv) > 4 and sys.argv[4] == "preview")
