import json, math, os, subprocess
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
D = os.environ.get('PUZZLE_OUT', 'out_puzzle'); os.makedirs(D, exist_ok=True)
VO = {}
INTER = '/usr/share/fonts/opentype/inter/Inter-%s.otf'
EMOJI = '/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'
CREAM = (250, 244, 230); YEL = (255, 201, 74); GREEN = (61, 220, 151); RED = (255, 107, 107); MUTE = (150, 175, 180)

_fc = {}
def F(w, s):
    k = (w, s)
    if k not in _fc: _fc[k] = ImageFont.truetype(INTER % w, s)
    return _fc[k]

_em = {}
def emoji(ch, size):
    k = (ch, size)
    if k not in _em:
        f = ImageFont.truetype(EMOJI, 109); im = Image.new('RGBA', (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=f, embedded_color=True)
        bb = im.getbbox() or (0, 0, 1, 1); im = im.crop(bb)
        s = size / max(im.size); _em[k] = im.resize((max(1, int(im.size[0] * s)), max(1, int(im.size[1] * s))), Image.LANCZOS)
    return _em[k]

def paste_emoji(img, ch, cx, cy, size, alpha=1.0):
    e = emoji(ch, size)
    if alpha < 1:
        e = e.copy(); a = e.getchannel('A').point(lambda v: int(v * alpha)); e.putalpha(a)
    img.alpha_composite(e, (int(cx - e.size[0] / 2), int(cy - e.size[1] / 2)))

def clamp(x, a=0., b=1.): return max(a, min(b, x))
def seg(t, a, b): return clamp((t - a) / (b - a)) if b > a else float(t >= a)
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def eout(x): x = clamp(x); return 1 - (1 - x) ** 3
def back(x):
    x = clamp(x); c = 1.6; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def lerp(a, b, t): return a + (b - a) * t

def make_bg(c1, c2):
    yy = np.linspace(0, 1, H)[:, None]; xx = np.linspace(0, 1, W)[None, :]
    r = np.clip(np.sqrt((xx - 0.5) ** 2 + (yy - 0.42) ** 2 * 0.6) * 1.6, 0, 1)[..., None]
    a = np.array(c1, np.float32); b = np.array(c2, np.float32)
    return Image.fromarray((a * (1 - r) + b * r).astype(np.uint8)).convert('RGBA')

def A(c, a): return c + (int(255 * clamp(a)),)

def text_c(d, y, s, font, fill, x=W / 2):
    tw = d.textlength(s, font=font); d.text((x - tw / 2, y), s, font=font, fill=fill)

def spaced(d, y, s, font, fill, sp=6, x=W / 2):
    tw = sum(d.textlength(c, font=font) + sp for c in s) - sp; x0 = x - tw / 2
    for c in s: d.text((x0, y), c, font=font, fill=fill); x0 += d.textlength(c, font=font) + sp

def wrap(d, text, font, maxw):
    words, lines, cur = text.split(), [], ''
    for w_ in words:
        t = (cur + ' ' + w_).strip()
        if d.textlength(t, font=font) <= maxw: cur = t
        else: lines.append(cur); cur = w_
    lines.append(cur); return lines

def para_c(d, y, text, font, fill, maxw=900, lh=1.25):
    ls = wrap(d, text, font, maxw)
    for i, l in enumerate(ls): text_c(d, y + i * font.size * lh, l, font, fill)
    return y + len(ls) * font.size * lh

def header(d, label, accent, a=1.0):
    spaced(d, 150, label, F('Bold', 34), A(accent, a), 6)

def timer(d, t, t0, t1, cx, cy, R=58, a=1.0):
    if a <= 0: return
    p = clamp((t - t0) / (t1 - t0)); n = max(1, math.ceil((t1 - t) - 1e-6)) if t >= t0 else round(t1 - t0)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(255, 255, 255, int(50 * a)), width=10)
    col = YEL if p < 0.75 else RED
    d.arc([cx - R, cy - R, cx + R, cy + R], -90, -90 + 360 * (1 - p), fill=A(col, a), width=10)
    f = F('Bold', 56); s = str(n); tw = d.textlength(s, font=f)
    d.text((cx - tw / 2, cy - 36), s, font=f, fill=A(CREAM, a))

def button(d, box, label, t, appear, reveal=None, right=False, letter=None, size=44):
    oa = back(seg(t, appear, appear + 0.45))
    if oa <= 0: return
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2; w, h = box[2] - box[0], box[3] - box[1]
    bx = [cx - w / 2 * oa, cy - h / 2 * oa, cx + w / 2 * oa, cy + h / 2 * oa]
    rr = ease(seg(t, reveal, reveal + 0.3)) if reveal is not None else 0
    if right and rr > 0:
        fill = (int(lerp(255, 61, rr)), int(lerp(255, 220, rr)), int(lerp(255, 151, rr)), int(lerp(30, 230, rr))); outl = A(GREEN, 1)
        tc = (10, 30, 25, 255) if rr > 0.5 else A(CREAM, 1)
    else:
        fill = (255, 255, 255, int(lerp(30, 12, rr))); outl = (255, 255, 255, int(lerp(90, 40, rr))); tc = A(CREAM, lerp(1, 0.45, rr))
    d.rounded_rectangle(bx, 26, fill=fill, outline=outl, width=3)
    if oa > 0.6:
        f = F('SemiBold', size)
        if letter:
            d.text((bx[0] + 28, cy - 22), letter, font=F('Bold', 34), fill=(tc[0], tc[1], tc[2], int(tc[3] * 0.6)))
            d.text((bx[0] + 72, cy - size * 0.6), label, font=f, fill=tc)
        else:
            text_c(d, cy - size * 0.6, label, f, tc, x=cx)

def end_card(img, t, T, line1, line2, line3, accent):
    d = ImageDraw.Draw(ov := Image.new('RGBA', (W, H), (0, 0, 0, 0)))
    a = back(seg(t, 0, 0.45)); f = F('ExtraBold', 88)
    ls = wrap(d, line1, f, 900)
    for i, l in enumerate(ls):
        text_c(d, 700 + i * 108 + (1 - clamp(a)) * 40, l, f, A(CREAM, a))
    y = 700 + len(ls) * 108 + 40
    text_c(d, y, line2, F('SemiBold', 54), A(accent, eout(seg(t, 0.5, 0.9))))
    text_c(d, y + 90, line3, F('Medium', 40), A(MUTE, eout(seg(t, 0.9, 1.3))))
    img.alpha_composite(ov)

def fade(img, t, T, fin=0.25, fout=0.35):
    f = min(ease(seg(t, 0, fin)), ease(seg(T - t, 0, fout)))
    img = img.convert('RGB')
    if f < 1: img = Image.blend(Image.new('RGB', (W, H)), img, f)
    return img

# ---------- audio ----------
SR = 48000
def tone(f, dur, decay):
    tt = np.arange(int(dur * SR)) / SR
    return np.sin(2 * np.pi * f * tt) * np.exp(-tt * decay)

def build_audio(name, total, events, mood='bright', seed=1):
    N = int(total * SR); mix = np.zeros(N); rng = np.random.default_rng(seed); t = np.arange(N) / SR
    def put(sig, at, g=1.0):
        a = int(at * SR)
        if a >= N: return
        b = min(N, a + len(sig)); mix[a:b] += sig[:b - a] * g
    tick = tone(1400, 0.06, 60) * 0.5 + tone(2800, 0.06, 90) * 0.2
    ding = tone(880, 0.9, 5) * 0.5 + tone(1318.5, 0.9, 4) * 0.4 + tone(1760, 0.9, 6) * 0.2
    nz = rng.standard_normal(int(0.45 * SR)); env = np.sin(np.pi * np.linspace(0, 1, len(nz))) ** 2
    whoosh = np.convolve(nz, np.ones(25) / 25, 'same') * env * 0.5
    for ev in events:
        kind, at = ev[0], ev[1]
        if kind == 'vo':
            s, sr = sf.read(f'{D}/vo_{ev[2]}.wav')
            s = np.interp(np.arange(int(len(s) * SR / sr)) * sr / SR, np.arange(len(s)), s)
            put(s / np.max(np.abs(s)) * 0.9, at)
        elif kind == 'tick': put(tick, at, 0.8)
        elif kind == 'ticks':
            for k in range(int(round(ev[2]))): put(tick, at + k, 0.8)
        elif kind == 'ding': put(ding, at, 0.7)
        elif kind == 'whoosh': put(whoosh, at, 0.6)
    music = np.zeros(N)
    if mood == 'dark':
        notes, step, dec = [45, 48, 50, 52, 55, 57], 0.5, 5
    elif mood == 'space':
        notes, step, dec = [50, 57, 62, 64, 69, 74], 0.75, 3
    else:
        notes, step, dec = [57, 60, 62, 64, 67, 69, 72], 0.25, 9
    for k in range(int(total / step)):
        if k % 2 == 1 and rng.random() < 0.4: continue
        m = notes[rng.integers(len(notes))]; f = 440 * 2 ** ((m - 69) / 12)
        s = tone(f, 0.8, dec) + 0.3 * tone(2 * f, 0.8, dec * 1.5)
        a = int(k * step * SR); b = min(N, a + len(s)); music[a:b] += s[:b - a]
    bass = np.zeros(N); prog = [45, 41, 48, 43] if mood != 'dark' else [45, 45, 41, 40]
    for k in range(int(total / 2) + 1):
        f = 440 * 2 ** ((prog[k % 4] - 69) / 12); s = tone(f, 2.0, 1.2)
        a = int(k * 2 * SR); b = min(N, a + len(s)); bass[a:b] += s[:b - a] if a < N else 0
    music = music / np.max(np.abs(music)) * 0.09 + bass / np.max(np.abs(bass)) * 0.08
    mix += music * np.clip(np.minimum(t / 0.5, (total - t) / 1.0), 0, 1)
    mix /= max(1, np.max(np.abs(mix)) / 0.95)
    sf.write(f'{D}/{name}.wav', np.stack([mix, mix], 1).astype(np.float32), SR)

def render(name, total, frame, events, mood='bright', seed=1):
    build_audio(name, total, events, mood, seed)
    n = int(round(total * FPS)); tmp = f'{D}/{name}.v.part.mp4'
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', tmp]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in range(n): pr.stdin.write(frame(fr / FPS).tobytes())
    pr.stdin.close()
    if pr.wait() != 0: raise SystemExit('encode failed')
    out = f'{D}/{name}.mp4'; tmp2 = f'{D}/{name}.part.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', tmp, '-i', f'{D}/{name}.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                    '-c:a', 'aac', '-b:a', '192k', '-shortest', tmp2], check=True)
    os.replace(tmp2, out); os.remove(tmp)
    return out
