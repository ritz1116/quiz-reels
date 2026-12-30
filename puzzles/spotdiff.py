"""'Spot the Difference' Short: two emoji scenes, the bottom one has 3 changes, 12 seconds to find them, then the changes
are circled one by one. Works on mute. Research (Dec 2026): "find 3 differences" puzzles are one of the most repeated
viral formats on Reels/Shorts/Spotlight; people pause, look, and comment how many they found.
Env: PUZZLE_K (scene number), PUZZLE_OUT, PUZZLE_PREV (optional "Yesterday's answer: ..." for the end card)."""
import sys, os, random, json
from kit import *
import numpy as np

K = int(os.environ.get("PUZZLE_K", "0"))
PREV = os.environ.get("PUZZLE_PREV", "")
rnd = random.Random(5000 + K)
THEMES = [
    ("GARDEN", ["🌻", "🌷", "🌹", "🐝", "🦋", "🐞", "🍄", "🌿", "🐌", "🌼"], ["🌸", "🐛", "🍀", "🪻"]),
    ("OCEAN", ["🐠", "🐟", "🐙", "🦀", "🐚", "🐬", "🦈", "🪸", "🐡", "🦑"], ["🐳", "🦞", "🐢", "⭐"]),
    ("SPACE", ["🪐", "🌙", "⭐", "🚀", "🛸", "☄️", "🌍", "👽", "🛰️", "🌟"], ["🌕", "👨‍🚀", "🔭", "🌞"]),
    ("KITCHEN", ["🍎", "🍌", "🍇", "🥕", "🍞", "🧀", "🥚", "🍩", "🥛", "🍓"], ["🍋", "🥐", "🧁", "🍪"]),
    ("FARM", ["🐄", "🐖", "🐑", "🐔", "🐴", "🌾", "🚜", "🐐", "🦆", "🌽"], ["🐇", "🐓", "🥚", "🐕"]),
    ("PARTY", ["🎈", "🎂", "🎁", "🎉", "🍭", "🧁", "🎊", "🍬", "🥳", "🎀"], ["🍰", "🪅", "🎶", "🍿"]),
    ("JUNGLE", ["🐒", "🦜", "🐍", "🐯", "🌴", "🦎", "🐘", "🍌", "🦍", "🐸"], ["🦓", "🦒", "🐆", "🌺"]),
    ("WINTER", ["⛄", "❄️", "🧣", "🧤", "☕", "🎿", "🌲", "🦌", "🔥", "🧦"], ["🐧", "🍪", "🛷", "🏔️"]),
]
THEME, POOL, EXTRA = THEMES[K % len(THEMES)]
COLS, ROWS, CELL = 7, 5, 124
PX0 = (W - COLS * CELL) // 2
PANELS = (262, 952)          # top y of the original and the changed scene
SEARCH = 12.0

# the scene: one emoji per cell, with a little jitter and size variation so it looks hand-placed, not a grid
scene = []
for r in range(ROWS):
    for c in range(COLS):
        scene.append(dict(e=rnd.choice(POOL), dx=rnd.randint(-22, 22), dy=rnd.randint(-16, 16), s=rnd.randint(84, 108), r=r, c=c, flip=False, rot=0))
changed = [dict(x) for x in scene]
cells = list(range(len(scene))); rnd.shuffle(cells)
picks = []  # three changes, spread out (no two in neighbouring cells)
for i in cells:
    if all(abs(scene[i]["r"] - scene[j]["r"]) > 1 or abs(scene[i]["c"] - scene[j]["c"]) > 1 for j in picks): picks.append(i)
    if len(picks) == 3: break
# Hard on purpose (30 Dec feedback: v1 was too easy). No blanks and no new kinds of emoji: every change uses emojis
# already in the scene: one turned upside-down-ish (rotated), one mirrored or shrunk, one swapped for a neighbour's kind.
def asym(e):  # does mirroring visibly change this emoji?
    im = emoji(e, 60); a = np.asarray(im.convert("RGBA"), dtype=int); return np.abs(a - a[:, ::-1]).mean() > 18
kinds = ["rot", "mirror", "swap"]; rnd.shuffle(kinds)
for i, kd in zip(picks, kinds):
    it = changed[i]
    if kd == "rot": it["rot"] = rnd.choice([-35, 35, 180]) if it["e"] not in ("🌻", "🌼", "⭐", "🌟") else 90
    elif kd == "mirror":
        if asym(it["e"]): it["flip"] = True
        else: it["s"] = int(it["s"] * 0.62)
    else:
        near = [scene[j]["e"] for j in range(len(scene)) if abs(scene[j]["r"] - it["r"]) <= 1 and abs(scene[j]["c"] - it["c"]) <= 1 and scene[j]["e"] != it["e"]]
        it["e"] = rnd.choice(near or [x for x in POOL if x != it["e"]])

def cell_xy(it, top):
    return PX0 + it["c"] * CELL + CELL // 2 + it["dx"], top + 20 + it["r"] * CELL + CELL // 2 + it["dy"]

BG = make_bg(*[((30, 60, 110), (8, 16, 36)), ((90, 40, 110), (24, 10, 34)), ((20, 90, 80), (6, 28, 26)), ((120, 60, 30), (36, 16, 8))][K % 4])
def panel(img, items, top, a):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((PX0 - 16, top, PX0 + COLS * CELL + 16, top + ROWS * CELL + 40), 32, fill=A((250, 246, 236), a))
    for it in items:
        if it["e"]:
            x, y = cell_xy(it, top); e = emoji(it["e"], it["s"])
            if it["flip"]: e = e.transpose(Image.FLIP_LEFT_RIGHT)
            if it["rot"]: e = e.rotate(it["rot"], expand=True, resample=Image.BICUBIC)
            img.alpha_composite(e, (int(x - e.size[0] / 2), int(y - e.size[1] / 2)))

T0, T1 = 0.4, 0.4 + SEARCH            # search window
REV = [T1 + 0.3 + 0.7 * k for k in range(3)]   # circles pop in one by one
END0 = REV[-1] + 2.2; TOTAL = END0 + 3.2

STATIC = None
def frame(t):
    global STATIC
    if t >= END0: return end_frame(t - END0)
    if STATIC is None:
        STATIC = BG.copy().convert("RGBA"); panel(STATIC, scene, PANELS[0], 1); panel(STATIC, changed, PANELS[1], 1); STATIC = STATIC.convert("RGB")
    img = STATIC.copy(); d = ImageDraw.Draw(img)
    spaced(d, 120, f"SPOT THE DIFFERENCE · {THEME}", F('Bold', 40), YEL, sp=6)
    text_c(d, 175, "Find 3 changes in the bottom picture", F('ExtraBold', 54), CREAM)
    if T0 <= t < T1:  # countdown bar between the two pictures
        fr = 1 - (t - T0) / SEARCH; y = PANELS[1] - 25
        d.rounded_rectangle((PX0, y - 12, PX0 + COLS * CELL, y + 12), 12, fill=(60, 60, 80))
        d.rounded_rectangle((PX0, y - 12, PX0 + int(COLS * CELL * fr), y + 12), 12, fill=(255, 200, 60) if fr > .3 else (240, 80, 80))
        text_c(d, 1680, str(int(T1 - t) + 1), F('ExtraBold', 90), CREAM)
    if t < 2.4:  # hook
        a = eout(seg(t, 0, .3)) * (1 - seg(t, 2.0, 2.4))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        od.rounded_rectangle((110, 1640, W - 110, 1800), 50, fill=A((255, 210, 70), a))
        text_c(od, 1690, "Only 1 in 50 find all 3", F('ExtraBold', 62), A((20, 20, 40), a))
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB"); d = ImageDraw.Draw(img)
    for k, i in enumerate(picks):
        if t >= REV[k]:
            p = back(seg(t, REV[k], REV[k] + .35)); r = int(66 * max(.2, p))
            for top in PANELS:
                x, y = cell_xy(scene[i], top)
                d.ellipse((x - r, y - r, x + r, y + r), outline=(230, 40, 60), width=10)
    done = sum(t >= r for r in REV)
    if done: text_c(d, 1680, f"{done} of 3", F('ExtraBold', 80), (120, 230, 140))
    return img

def end_frame(u):
    img = BG.copy().convert("RGB"); d = ImageDraw.Draw(img)
    text_c(d, 640, "How many did you find?", F('ExtraBold', 78), A(CREAM, back(seg(u, 0, .4))))
    text_c(d, 800, "Comment 0, 1, 2 or 3 👇".replace(" 👇", ""), F('Bold', 60), A(YEL, eout(seg(u, .3, .7))))
    text_c(d, 1000, "FOLLOW QUIZNOVA", F('ExtraBold', 76), A(CREAM, eout(seg(u, .7, 1.1))))
    if PREV:
        a = eout(seg(u, 1.0, 1.4)); f = F('Bold', 44)
        while f.getlength(PREV) > W - 220: f = F('Bold', f.size - 2)
        tw = f.getlength(PREV)
        d.rounded_rectangle(((W - tw) / 2 - 30, 1130, (W + tw) / 2 + 30, 1210), 40, fill=A((255, 210, 70), a))
        text_c(d, 1148, PREV, f, A((20, 20, 40), a))
    return img

META = dict(title=f"Spot 3 Differences in 12 Seconds 👀 {THEME.title()} Edition #Shorts",
            caption=f"Spot the difference 👀 3 things changed in the bottom picture. You have 12 seconds!\n\nHow many did you find? Comment 0, 1, 2 or 3 👇",
            hashtags=["#spotthedifference", "#findthedifference", "#eyetest", "#brainteaser", "#quiznova"], open_answer="")

if __name__ == "__main__":
    if sys.argv[1:] == ["preview"]:
        for tt in (1.0, 6.0, REV[-1] + 0.6, END0 + 2.0): frame(tt).save(f"{D}/sd_{tt:.1f}.jpg", quality=85)
    else:
        ev = [("whoosh", 0.05)] + [("tick", T0 + k) for k in range(int(SEARCH))] + [("ding", r) for r in REV] + [("whoosh", END0)]
        out = render("puzzle", TOTAL, frame, ev, mood="bright", seed=11 + K)
        json.dump(META, open(f"{D}/meta.json", "w"), ensure_ascii=False, indent=1); print(out)
