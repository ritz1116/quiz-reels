"""'Find it' puzzle Short: 3 levels of spot-the-odd-one-out, countdown, reveal, loop ending. Works on mute."""
import sys, random
import os
from kit import *

K = int(os.environ.get("PUZZLE_K", "0"))   # puzzle number: picks the level set, so no two videos repeat
random.seed(1000 + K)
EASY = [("😀", "😃"), ("🙂", "😊"), ("😐", "😑"), ("🍏", "🍐"), ("🐭", "🐹"), ("💙", "💜"), ("🔴", "🟠"), ("🟦", "🟪"),
        ("🍊", "🍑"), ("🐨", "🐼"), ("🌕", "🌝"), ("🐶", "🐕"), ("😗", "😙"), ("😺", "😸"), ("🐑", "🐏"), ("🍒", "🍓"),
        ("🌲", "🌳"), ("🚙", "🚗"), ("🐳", "🐋"), ("🐔", "🐓"), ("😴", "😪"), ("😥", "😓"), ("🌖", "🌗"), ("🕐", "🕑"), ("🕒", "🕓")]
PREV = os.environ.get("PUZZLE_PREV", "")   # "Yesterday's answer: ..." (optional), shown on the end card
SPEED = os.environ.get("PUZZLE_MODE") == "speed"   # evening variant: 5 emoji levels, 4 seconds each
MED = [("869", "896"), ("181", "118"), ("525", "552"), ("606", "609"), ("717", "771"), ("383", "338"), ("959", "995"), ("242", "224")]
HARD = [("O", "Q"), ("m", "rn"), ("E", "F"), ("P", "R"), ("C", "G"), ("V", "U"), ("8", "B"), ("6", "8")]
e, m, h = EASY[K % len(EASY)], MED[K % len(MED)], HARD[(K * 3) % len(HARD)]
# Christmas week (16-26 Dec): festive look-alike emojis on the emoji levels and a Christmas hook in the title.
# Seasonal searches peak in December; Find it is our best format, so it carries the theme.
import datetime as _dt
_PD = os.environ.get("PUZZLE_DATE", "")
XMAS = bool(_PD) and "12-16" <= _PD[5:] <= "12-26"
XMAS_EMOJI = [("🎄", "🌲"), ("🎅", "🤶"), ("⭐", "🌟"), ("🔔", "🔕"), ("⛄", "☃"), ("🎁", "📦"), ("🦌", "🐐"), ("🧤", "🧦")]
if XMAS: e = XMAS_EMOJI[K % len(XMAS_EMOJI)]
# New Year week (27 Dec-2 Jan): party look-alikes on level 1 and a 2026/2027 number grid on level 2.
# The Christmas edition was the best reel of 14-20 Dec (1,763 views; the plain one before it got 328).
NEWYEAR = bool(_PD) and (_PD[5:] >= "12-27" or _PD[5:] <= "01-02")
NY_EMOJI = [("🎆", "🎇"), ("🕛", "🕐"), ("🎉", "🎊"), ("🌟", "⭐"), ("🥳", "🤩"), ("🥂", "🍻"), ("🎈", "🏮"), ("⏰", "🕰")]
if NEWYEAR:
    _y = int(_PD[:4]) + (_PD[5:7] == "12"); old, new = str(_y - 1), str(_y)
    e = NY_EMOJI[K % len(NY_EMOJI)]
    m = [(old, new), (new, old), (new, new[:2] + new[:1:-1]), (old, str(_y - 2)), (new, new[:2] + str(_y + 1)[2:])][K % 5]
BG = make_bg(*[((34, 40, 92), (12, 14, 36)), ((88, 36, 120), (22, 10, 40)), ((14, 84, 96), (6, 28, 36)), ((120, 40, 40), (34, 10, 14)),
               ((20, 90, 60), (6, 30, 20)), ((60, 60, 70), (14, 14, 20))][K % 6])  # a different colour every video
GX0, GX1, GY0, GY1 = 60, 1020, 430, 1600
ORANGE = (255, 150, 60)

LEVELS = [  # kind, crowd, odd, cols, rows, size, search seconds, label
    ("emoji", e[0], e[1], 8, 11, 90, 5, "Find the " + e[1]),
    ("text", m[0], m[1], 7, 14, 46 if len(m[0]) > 3 else 58, 6, "Find the " + m[1]),
    ("text", h[0], h[1], 12, 17, 52, 6, "Find the " + h[1]),
]
if SPEED:
    rs = random.Random(5000 + K); picks = rs.sample(EASY, 5)
    if XMAS: picks = rs.sample(XMAS_EMOJI, 5)
    if NEWYEAR: picks = rs.sample(NY_EMOJI, 5)
    LEVELS = [("emoji", c, o, 8, 11, 90, 4, "Find the " + o) for c, o in picks]
# Loop variant (Instagram/Facebook, from 30 Dec): ONE hard level, 5 seconds, the answer flashes for ~1 s and the video
# cuts straight back to its first frame. ~8 s long, built to be replayed: research (Dec 2026) found sub-20 s reels that
# people rewatch "to check their guess" get far more reach, and replays are what push a reel to non-followers.
LOOP = os.environ.get("PUZZLE_MODE") == "loop"
LOOP_PAIRS = [("😐", "😑"), ("🕒", "🕓"), ("🌖", "🌗"), ("😥", "😓"), ("😗", "😙"), ("🐑", "🐏"), ("🐳", "🐋"), ("🙂", "😊"),
              ("😺", "😸"), ("🐶", "🐕"), ("🚙", "🚗"), ("🌲", "🌳"), ("🐔", "🐓"), ("😴", "😪"), ("🍊", "🍑"), ("💙", "💜")]
if LOOP:
    lp = LOOP_PAIRS[K % len(LOOP_PAIRS)]
    if XMAS: lp = XMAS_EMOJI[K % len(XMAS_EMOJI)]
    if NEWYEAR: lp = NY_EMOJI[K % len(NY_EMOJI)]
    LEVELS = [("emoji", lp[0], lp[1], 9, 13, 78, 5, "Find the " + lp[1])]
T = []; t = 0.0
for L in LEVELS:
    rev = 1.3 if LOOP else 2.2
    T.append((t, t + L[6], t + L[6] + rev)); t += L[6] + rev
END0 = t; TOTAL = END0 + (0.35 if LOOP else 3.6)

def build(L):
    kind, crowd, odd, cols, rows, size = L[:6]
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    cw, ch = (GX1 - GX0) / cols, (GY1 - GY0) / rows
    oc, orow = random.randint(1, cols - 2), random.randint(2, rows - 2)
    f = F('Bold', size)
    for r in range(rows):
        for c in range(cols):
            cx, cy = GX0 + (c + .5) * cw, GY0 + (r + .5) * ch
            s = odd if (c, r) == (oc, orow) else crowd
            if kind == "emoji": paste_emoji(img, s, cx, cy, size)
            else:
                tw = d.textlength(s, font=f); d.text((cx - tw / 2, cy - size * 0.62), s, font=f, fill=CREAM)
    return img, (GX0 + (oc + .5) * cw, GY0 + (orow + .5) * ch, max(cw, ch) * 0.62)

GRIDS = [build(L) for L in LEVELS]

def label(d, img, y, s, font, fill, x=W / 2):
    """centre a line that may end with one emoji"""
    if ord(s[-1]) > 0x2500:   # ends with an emoji
        txt = s[:-1].rstrip(); tw = d.textlength(txt, font=font) + 20 + 90; x0 = x - tw / 2
        d.text((x0, y), txt, font=font, fill=fill); paste_emoji(img, s[-1], x0 + d.textlength(txt, font=font) + 20 + 45, y + 48, 86)
    else: text_c(d, y, s, font, fill, x)

def frame(t):
    img = BG.copy()
    if t >= END0:
        if LOOP:  # straight back into the first frame: the replay starts before people notice
            return Image.blend(frame(END0 - 0.01).convert('RGB'), FIRST, ease(seg(t, END0, TOTAL)))
        return end_frame(t - END0)
    i = max(k for k in range(len(LEVELS)) if t >= T[k][0]); s0, s1, s2 = T[i]; L = LEVELS[i]
    grid, (ox, oy, R) = GRIDS[i]
    lt = t - s0
    a_in = ease(seg(lt, 0, 0.3))
    reveal = t >= s1
    g = grid
    if reveal:  # dim the crowd, keep the odd one bright
        dim = ease(seg(t, s1, s1 + 0.35)) * 0.72
        g = grid.copy(); ov = Image.new('RGBA', (W, H), (8, 10, 28, int(255 * dim)))
        hole = Image.new('L', (W, H), 255); ImageDraw.Draw(hole).ellipse((ox - R, oy - R, ox + R, oy + R), fill=0)
        ov.putalpha(Image.fromarray((np.array(ov.getchannel('A'), np.float32) * np.array(hole, np.float32) / 255).astype(np.uint8)))
        g.alpha_composite(ov)
    if a_in < 1:
        g = g.copy(); g.putalpha(g.getchannel('A').point(lambda v: int(v * a_in)))
    img.alpha_composite(g)
    d = ImageDraw.Draw(img)
    # header: level + target
    spaced(d, 120, "5-SECOND CHALLENGE" if LOOP else f"LEVEL {i + 1} OF {len(LEVELS)}", F('Bold', 40), YEL, sp=8)
    label(d, img, 185, L[7], F('ExtraBold', 92), CREAM)
    # timer bar
    rem = max(0.0, s1 - t); frac = rem / L[6]
    d.rounded_rectangle((90, 340, 990, 372), 16, fill=(255, 255, 255, 40))
    if frac > 0:
        col = RED if rem <= 3 else GREEN
        d.rounded_rectangle((90, 340, 90 + 900 * frac, 372), 16, fill=col)
    if not reveal:
        n = str(int(math.ceil(rem))); f = F('ExtraBold', 64)
        text_c(d, 1650, n, f, RED if rem <= 3 else CREAM)
    else:
        p = seg(t, s1, s1 + 0.4); pulse = 1 + 0.08 * math.sin((t - s1) * 9)
        rr = R * (1.6 - 0.6 * eout(p)) * pulse
        for w_ in range(10): d.ellipse((ox - rr - w_, oy - rr - w_, ox + rr + w_, oy + rr + w_), outline=ORANGE)
        text_c(d, 1650, "Did you find it? ✓", F('ExtraBold', 64), A(GREEN, eout(seg(t, s1 + 0.2, s1 + 0.6))))
    # hook for the first seconds
    if t < 2.6:
        a = min(ease(seg(t, 0.15, 0.4)), ease(seg(2.6 - t, 0, 0.3)))
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        od.rounded_rectangle((110, 1730, 970, 1850), 30, fill=A((255, 201, 74), a))
        text_c(od, 1752, "Most people can't. Can you?" if LOOP else f"Only 1 in 50 find all {len(LEVELS)}", F('ExtraBold', 60 if not LOOP else 54), A((20, 20, 40), a))
        img.alpha_composite(ov)
    return fade(img, t, TOTAL, fin=0.01, fout=0.01)

FIRST = None
def end_frame(u):
    img = BG.copy(); d = ImageDraw.Draw(img)
    a = back(seg(u, 0, 0.45))
    text_c(d, 640, "How many did", F('ExtraBold', 100), A(CREAM, a))
    text_c(d, 760, "you find?", F('ExtraBold', 100), A(CREAM, a))
    text_c(d, 930, f"Comment your score /{len(LEVELS)}", F('Bold', 64), A(YEL, eout(seg(u, 0.5, 0.9))))
    text_c(d, 1040, "Tag a friend who'd miss level 3", F('Medium', 46), A(MUTE, eout(seg(u, 0.9, 1.3))))
    text_c(d, 1250, "↻ Watch again", F('Bold', 56), A(GREEN, eout(seg(u, 1.4, 1.8))))
    if PREV:  # the puzzle before may have left its last item open and promised the answer here
        f = F('ExtraBold', 46)
        while f.getlength(PREV) > W - 260 and f.size > 30: f = F('ExtraBold', f.size - 2)
        h = eout(seg(u, 0.3, 0.7)); tw = f.getlength(PREV)
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        od.rounded_rectangle((W / 2 - tw / 2 - 40, 1395, W / 2 + tw / 2 + 40, 1485), 45, fill=A(YEL, h))
        text_c(od, 1440 - f.size * 0.62, PREV, f, A((24, 20, 40), h)); img.alpha_composite(ov)
    out = img.convert('RGB')
    x = seg(u, 3.6 - 0.35, 3.6)  # cross-fade into the first frame so the loop is seamless
    if x > 0: out = Image.blend(out, FIRST, ease(x))
    return out

FIRST = frame(0.5)
# caption starts with the search words ("find the odd one out"), like the quiz captions: Instagram now ranks Reels by
# topic fit and search, and the first words are what show under the Reel
META = dict(title="Find the Odd One Out: Only 1 in 50 Get All 3 #Shorts",
            caption=f"Find the odd one out 👀 Only 1 in 50 find all 3. Level 3 is the hard one: find the {h[1]}.\n\nComment your score out of 3 👇 and tag a friend to try it!",
            hashtags=["#findit", "#brainteaser", "#puzzle", "#eyetest", "#opticalillusion", "#quiznova"], target=h[1])
if SPEED:
    META = dict(title="Find It Speed Round: 5 Levels, 4 Seconds Each #Shorts",
                caption=f"Speed round ⚡ 5 levels, 4 seconds each. Level 5: find the {LEVELS[-1][2]} 👀\n\nComment your score out of 5 👇 and tag the friend who'd get 5/5!",
                hashtags=["#findit", "#speedround", "#brainteaser", "#puzzle", "#eyetest", "#quiznova"])
if XMAS:
    META = dict(META, title=META["title"].replace("Find the Odd One Out:", "Christmas Find It:").replace("Find It Speed Round:", "Christmas Find It Speed Round:"),
                caption="🎄 Christmas edition! " + META["caption"], hashtags=["#christmas"] + [x for x in META["hashtags"] if x != "#opticalillusion"])
if NEWYEAR:
    META = dict(META, title=META["title"].replace("Find the Odd One Out:", "New Year Find It:").replace("Find It Speed Round:", "New Year Find It Speed Round:"),
                caption="🎆 New Year edition! " + META["caption"], hashtags=["#newyear"] + [x for x in META["hashtags"] if x != "#opticalillusion"])
if LOOP:
    META = dict(title=f"5-Second Challenge: Find the {LEVELS[0][2]} 👀 #Shorts",
                caption=f"5 seconds. Find the {LEVELS[0][2]} 👀 Did you get it first time, or did you have to watch again?\n\nComment FOUND or MISSED 👇",
                hashtags=["#findit", "#5secondchallenge", "#eyetest", "#brainteaser", "#quiznova"])
if __name__ == "__main__":
    if sys.argv[1:] == ["preview"]:
        for tt in ((0.5, 3.0, 5.4, 6.2, TOTAL - 0.1) if LOOP else (0.5, 5.0, 13.0, 24.0, T[-1][1] + 0.6) if SPEED else (0.5, 7.0, 16.0, 26.0)):
            frame(tt).convert('RGB').save(f'{D}/fi_{tt}.jpg', quality=85)
    else:
        ev = [('whoosh', s0) for s0, _, _ in T] + [('ding', s1) for _, s1, _ in T] + [('whoosh', END0)]
        for s0, s1, _ in T:
            for k in range(int(s1 - s0)): ev.append(('tick', s0 + k + (s1 - s0 - int(s1 - s0))))
        out = render('puzzle', TOTAL, frame, ev, mood='bright', seed=3 + K)
        import json; json.dump(META, open(f'{D}/meta.json', 'w'), ensure_ascii=False, indent=1); print(out)
