"""Emoji puzzle Short: guess the country from 3 emojis. 5 revealed rounds + 1 open round for the comments."""
import sys
import os
from kit import *
K = int(os.environ.get("PUZZLE_K", "0"))

BG = make_bg(*[((34, 40, 92), (12, 14, 36)), ((88, 36, 120), (22, 10, 40)), ((14, 84, 96), (6, 28, 36)), ((120, 40, 40), (34, 10, 14)),
               ((20, 90, 60), (6, 30, 20)), ((60, 60, 70), (14, 14, 20))][K % 6])  # a different colour every video
SETS = [  # (category, title word, rounds); the last round has no answer on screen: it is left for the comments
    ("GUESS THE COUNTRY", "country", [("🍕🍝🛵", "Italy"), ("🦘🐨🏄", "Australia"), ("🍣🗻🌸", "Japan"), ("🌮🌵🎺", "Mexico"), ("🍁🏒🫎", "Canada"), ("🧀🍫⌚", "Switzerland")]),
    ("GUESS THE WORD", "word", [("🌲🍎", "Pineapple"), ("🐄👦", "Cowboy"), ("⭐🐟", "Starfish"), ("🧈🦋", "Butterfly"), ("🌙💡", "Moonlight"), ("🐶🏠", "Doghouse")]),
    ("GUESS THE JOB", "job", [("🩺💊🏥", "Doctor"), ("🔥🚒🧯", "Firefighter"), ("🍳🔪🍲", "Chef"), ("📚🍎🏫", "Teacher"), ("🎨🖼🧑", "Artist"), ("🚀🌑🪐", "Astronaut")]),
    ("GUESS THE COUNTRY", "country", [("🗽🍔🦅", "USA"), ("🐼🏮🥟", "China"), ("🌷🚲🧀", "Netherlands"), ("🥨🍺🏰", "Germany"), ("☕🦜⚽", "Brazil"), ("🦙🌽🏔", "Peru")]),
]
CAT, WORD, RAW = SETS[K % len(SETS)]
ROUNDS = [(em, ans) for em, ans in RAW[:-1]] + [(RAW[-1][0], None)]
OPEN_ANSWER = RAW[-1][1]
THINK, SHOW = 3.0, 1.5
T = []; t = 0.0
for em, ans in ROUNDS:
    if ans: T.append((t, t + 0.6, t + 0.6 + THINK, t + 0.6 + THINK + SHOW)); t = T[-1][3]
    else: T.append((t, t + 0.6, t + 0.6 + THINK, t + 0.6 + THINK + 2.6)); t = T[-1][3]
END0 = t; TOTAL = END0 + 3.8

def emo_row(img, em, t, s0):
    chars = list(em); n = len(chars); size = 200; gap = 290
    for k, ch in enumerate(chars):
        a = back(seg(t, s0 + 0.12 * k, s0 + 0.12 * k + 0.4))
        if a <= 0: continue
        bob = math.sin((t - s0) * 3 + k) * 8
        paste_emoji(img, ch, W / 2 + (k - (n - 1) / 2) * gap, 820 + bob, max(1, int(size * min(1.15, a))))

def frame(t):
    if t >= END0: return end_frame(t - END0)
    i = max(k for k in range(len(T)) if t >= T[k][0]); s0, s1, s2, s3 = T[i]; em, ans = ROUNDS[i]
    img = BG.copy(); d = ImageDraw.Draw(img)
    spaced(d, 150, CAT, F('Bold', 46), YEL, sp=8)
    text_c(d, 230, f"Round {i + 1} of {len(ROUNDS)}" if ans else "Final round: you decide", F('SemiBold', 50), MUTE)
    # progress dots
    for k in range(len(ROUNDS)):
        x = W / 2 + (k - 2.5) * 56; c = GREEN if k < i else (YEL if k == i else (120, 96, 150))
        d.ellipse((x - 13, 330 - 13, x + 13, 330 + 13), fill=c)
    emo_row(img, em, t, s0)
    if t < s2:
        timer(d, t, s1, s2, W / 2, 1180, R=70, a=ease(seg(t, s0 + 0.3, s1)))
    elif ans:
        a = back(seg(t, s2, s2 + 0.35))
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        f = F('ExtraBold', 110); tw = od.textlength(ans, font=f)
        cx, cy = W / 2, 1180
        bw, bh = (tw + 120) * a, 190 * a
        od.rounded_rectangle((cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2), 50, fill=A(GREEN, 0.95))
        if a > 0.6: od.text((cx - tw / 2, cy - 72), ans, font=f, fill=(12, 30, 24, 255))
        img.alpha_composite(ov)
    else:
        a = eout(seg(t, s2, s2 + 0.4))
        text_c(d, 1110, "This one's on you", F('ExtraBold', 84), A(CREAM, a))
        text_c(d, 1225, f"Comment the {WORD}", F('Bold', 62), A(YEL, eout(seg(t, s2 + 0.3, s2 + 0.7))))
    # hook in the first seconds
    if t < 2.4:
        a = min(ease(seg(t, 0.1, 0.35)), ease(seg(2.4 - t, 0, 0.3)))
        ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        od.rounded_rectangle((120, 1520, 960, 1640), 30, fill=A(YEL, a))
        text_c(od, 1542, "Get 5 right = genius", F('ExtraBold', 62), A((30, 16, 50), a))
        img.alpha_composite(ov)
    return img.convert('RGB')

def end_frame(u):
    img = BG.copy(); d = ImageDraw.Draw(img)
    text_c(d, 560, "Your score?", F('ExtraBold', 110), A(CREAM, back(seg(u, 0, 0.45))))
    rows = [("5/5", "Genius", GREEN), ("3-4", "Sharp", YEL), ("0-2", "Rookie", RED)]
    for k, (sc, name, c) in enumerate(rows):
        a = eout(seg(u, 0.4 + 0.2 * k, 0.8 + 0.2 * k)); y = 760 + k * 120
        d.text((250, y), sc, font=F('ExtraBold', 70), fill=A(c, a)); d.text((470, y), name, font=F('Bold', 70), fill=A(CREAM, a))
    text_c(d, 1180, f"Comment your rank + the last {WORD}", F('SemiBold', 46), A(MUTE, eout(seg(u, 1.2, 1.6))))
    out = img.convert('RGB')
    x = seg(u, 3.8 - 0.35, 3.8)
    if x > 0: out = Image.blend(out, FIRST, ease(x))
    return out

FIRST = frame(0.8)
META = dict(title=f"{CAT.title()} From Emojis: Can You Get 5/5? #Shorts",
            caption=f"{CAT.capitalize()} from the emojis 🤔 5 rounds, then the last one is on you.\n\nComment the last {WORD} + your score out of 5 👇",
            hashtags=["#emojichallenge", "#emojiquiz", "#guessthe" + WORD, "#brainteaser", "#quiz", "#quiznova"], open_answer=OPEN_ANSWER)
if __name__ == "__main__":
    if sys.argv[1:] == ["preview"]:
        for k, tt in enumerate((0.5, 4.4, T[5][2] + 1.5, END0 + 2.0)):
            frame(tt).save(f'{D}/eg_{k}.jpg', quality=85)
    else:
        ev = []
        for s0, s1, s2, s3 in T:
            ev += [('whoosh', s0), ('ding', s2)] + [('tick', s1 + k) for k in range(int(THINK))]
        ev.append(('whoosh', END0))
        out = render('puzzle', TOTAL, frame, ev, mood='bright', seed=5 + K)
        import json; json.dump(META, open(f'{D}/meta.json', 'w'), ensure_ascii=False, indent=1); print(out)
