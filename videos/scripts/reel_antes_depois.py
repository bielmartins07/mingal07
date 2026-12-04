"""Reel antes/depois (1080x1920, 30fps, sem áudio) – gancho, antes, depois, resultado, comparação, CTA."""
import math, subprocess, sys, os
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps

D = sys.argv[1]            # pasta com px/3170.mp4, px/3177.mp4, px/3178.jpg
OUT = sys.argv[2]
S = os.path.dirname(os.path.abspath(__file__)); F = S + "/fonts"
W, H, FPS = 1080, 1920, 30
YEL, WHITE, RED, BLACK = (255, 212, 0), (255, 255, 255), (214, 16, 24), (0, 0, 0)
FONT = {"anton": F + "/anton/files/anton-latin-400-normal.woff2",
        "mont9": F + "/montserrat/files/montserrat-latin-900-normal.woff2",
        "mont8": F + "/montserrat/files/montserrat-latin-800-normal.woff2"}

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo(t): t = clamp(t); return 1 - (1 - t) ** 3
def eb(t, s=2.0): t = clamp(t) - 1; return t * t * ((s + 1) * t + s) + 1

@lru_cache(None)
def font(n, s): return ImageFont.truetype(FONT[n], s)

@lru_cache(None)
def words_img(spec, fname, size, stroke=8, maxw=980):
    """spec: texto com *palavras* em amarelo. Quebra em linhas centralizadas."""
    f = font(fname, size)
    words, on = [], False
    for w in spec.split():
        if w.startswith("*"): on = True
        words.append((w.strip("*"), on))
        if w.endswith("*"): on = False
    lines, cur = [], []
    for w in words:
        if cur and f.getlength(" ".join(x for x, _ in cur + [w])) > maxw: lines.append(cur); cur = [w]
        else: cur.append(w)
    lines.append(cur)
    asc, desc = f.getmetrics(); lh = int((asc + desc) * 1.02); pad = stroke + 30
    im = Image.new("RGBA", (W, lh * len(lines) + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(im), ImageDraw.Draw(sh)
    for i, ln in enumerate(lines):
        x = (W - f.getlength(" ".join(w for w, _ in ln))) / 2; y = pad + i * lh
        for w, hl in ln:
            ds.text((x + 6, y + 10), w, font=f, fill=(0, 0, 0, 200), stroke_width=stroke, stroke_fill=(0, 0, 0, 200))
            d.text((x, y), w, font=f, fill=(YEL if hl else WHITE) + (255,), stroke_width=stroke, stroke_fill=BLACK + (255,))
            x += f.getlength(w + " ")
    out = sh.filter(ImageFilter.GaussianBlur(8)); out.alpha_composite(im)
    return out

@lru_cache(None)
def pill(text, fname, size, bg, fg):
    f = font(fname, size); tw = f.getlength(text); asc, desc = f.getmetrics()
    w, h = int(tw + 70), int(asc + desc + 24)
    im = Image.new("RGBA", (w + 30, h + 30), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((15, 22, w + 15, h + 22), h // 2, fill=(0, 0, 0, 140))
    im = im.filter(ImageFilter.GaussianBlur(6)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((15, 15, w + 15, h + 15), h // 2, fill=bg + (255,))
    d.text((15 + 35, 15 + 10), text, font=f, fill=fg + (255,))
    return im

def place(c, img, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    if alpha <= 0.01 or scale <= 0.01: return
    if abs(scale - 1) > 1e-3: img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BICUBIC)
    if abs(rot) > 0.05: img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999: img = img.copy(); img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    c.paste(img, (int(cx - img.width / 2), int(cy - img.height / 2)), img)

def pop_text(c, spec, lt, cy, fname="mont9", size=92, dur=None):
    if lt < 0: return
    k = eb(lt / 0.25, 2.4)
    a = 1.0 if dur is None else clamp((dur - lt) / 0.12)
    place(c, words_img(spec, fname, size), W / 2, cy, scale=0.5 + 0.5 * k, alpha=min(clamp(lt / 0.08), a))

def zoom(img, z, fx=0.5, fy=0.5):
    if z <= 1.0005: return img
    w, h = img.size; cw, ch = w / z, h / z
    x0 = clamp(fx * w - cw / 2, 0, w - cw); y0 = clamp(fy * h - ch / 2, 0, h - ch)
    return img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((w, h), Image.BICUBIC)

def flash(c, k, col=WHITE):
    if k > 0.01: c.alpha_composite(Image.new("RGBA", (W, H), col + (int(255 * clamp(k)),)))

def shake(lt, amp=24, dur=0.3):
    if lt < 0 or lt > dur: return 0, 0
    k = 1 - lt / dur; return math.sin(lt * 90) * amp * k, math.cos(lt * 70) * amp * k

class Reader:
    def __init__(self, src, start, speed=1.0):
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(start), "-i", src, "-vf", f"setpts=PTS/{speed},fps={FPS}",
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None
    def next(self):
        b = self.p.stdout.read(W * H * 3)
        if len(b) == W * H * 3: self.last = Image.frombytes("RGB", (W, H), b)
        return self.last.copy()
    def close(self): self.p.kill()

BEFORE = D + "/px/3170.mp4"; AFTER = D + "/px/3177.mp4"
PHOTO = Image.open(D + "/px/3178.jpg").convert("RGB")
PHOTO = ImageOps.fit(PHOTO, (W, H), Image.LANCZOS, centering=(0.5, 0.5))
def still(src, t):
    b = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", src, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return Image.frombytes("RGB", (W, H), b)
BEFORE_STILL = still(BEFORE, 3.0)

# ---------------------------------------------------------------- cenas: (duração, função(frame_idx, t_local) -> Image)
def sc_hook():
    r = Reader(AFTER, 3.0, 0.9)
    def f(lt):
        img = zoom(r.next(), 1.32 - 0.22 * eo(lt / 0.5), 0.55, 0.45).convert("RGBA")
        sx, sy = shake(lt - 0.35, 30)
        pop_text(img, "OLHA O QUE EU FIZ", lt - 0.05, 330 + sy, "mont9", 86)
        if lt > 0.35:
            k = eb((lt - 0.35) / 0.25, 2.6)
            place(img, words_img("*NA CABEÇA DELE*", "anton", 150, 9), W / 2 + sx, 480 + sy, scale=2.2 - 1.2 * k, alpha=clamp((lt - 0.35) / 0.08))
        flash(img, 1 - lt / 0.15); flash(img, 0.6 * (1 - (lt - 0.35) / 0.15) if lt > 0.35 else 0)
        return img
    return 2.3, f, r

def sc_before():
    r = Reader(BEFORE, 0.8, 1.5)
    def f(lt):
        img = r.next()
        img = ImageEnhance.Color(img).enhance(0.55)
        img = zoom(img, 1.0 + 0.06 * lt / 3.4, 0.5, 0.5).convert("RGBA")
        place(img, pill("ANTES", "anton", 70, (40, 40, 40), WHITE), W / 2, 260, scale=eb(lt / 0.3))
        pop_text(img, "Ele chegou *ASSIM...*", lt - 0.25, 420, "mont9", 80)
        flash(img, 0.9 * (1 - lt / 0.12))
        return img
    return 3.4, f, r

def sc_after():
    r = Reader(AFTER, 1.5, 1.0)
    caps = [(0.0, 3.0, "E saiu *ASSIM* 🔥".replace(" 🔥", "")), (3.0, 6.2, "*DEGRADÊ* + *FREESTYLE*"), (6.2, 9.5, "Desenho feito *À MÃO*")]
    def f(lt):
        img = zoom(r.next(), 1.0 + 0.10 * (0.5 + 0.5 * math.sin(lt * 0.6)), 0.55, 0.45).convert("RGBA")
        place(img, pill("DEPOIS", "anton", 70, RED, WHITE), W / 2, 260, scale=eb(lt / 0.3))
        for a, b, txt in caps:
            if a <= lt < b: pop_text(img, txt, lt - a, 450, "mont9", 84, b - a)
        flash(img, 1 - lt / 0.18)
        return img
    return 9.5, f, r

def sc_photo():
    def f(lt):
        z = 1.0 + 0.45 * eo(lt / 3.5)
        img = zoom(PHOTO, z, 0.53, 0.47).convert("RGBA")
        pop_text(img, "RESULTADO *FINAL*", lt - 0.1, 330, "anton", 130)
        flash(img, 0.8 * (1 - lt / 0.15))
        return img
    return 3.5, f, None

def sc_compare():
    left = ImageOps.fit(BEFORE_STILL, (W // 2, H), Image.LANCZOS, centering=(0.42, 0.5))
    right = ImageOps.fit(still(AFTER, 4.5), (W // 2, H), Image.LANCZOS, centering=(0.52, 0.5))
    def f(lt):
        img = Image.new("RGBA", (W, H), BLACK + (255,))
        k = eo(lt / 0.4)
        img.paste(left, (int(-W / 2 * (1 - k)), 0)); img.paste(right, (int(W / 2 + W / 2 * (1 - k)), 0))
        d = ImageDraw.Draw(img); d.rectangle((W // 2 - 4, 0, W // 2 + 4, H), fill=YEL + (255,))
        place(img, pill("ANTES", "anton", 60, (40, 40, 40), WHITE), W / 4, 300, scale=eb((lt - 0.3) / 0.3))
        place(img, pill("DEPOIS", "anton", 60, RED, WHITE), 3 * W / 4, 300, scale=eb((lt - 0.45) / 0.3))
        pop_text(img, "Qual você *PREFERE?*", lt - 0.8, 1450, "mont9", 84)
        return img
    return 3.5, f, None

def sc_cta():
    r = Reader(AFTER, 8.0, 0.8)
    def f(lt):
        img = r.next().filter(ImageFilter.GaussianBlur(10))
        img = ImageEnhance.Brightness(img).enhance(0.45).convert("RGBA")
        sx, sy = shake(lt - 0.1, 26)
        if lt > 0.1:
            k = eb((lt - 0.1) / 0.25, 2.6)
            place(img, words_img("QUER UM *DESSE?*", "anton", 170, 9), W / 2 + sx, 560 + sy, scale=2.0 - 1.0 * k, alpha=clamp((lt - 0.1) / 0.08))
        if lt > 0.6:
            place(img, pill("@barbearia_dimaria", "mont9", 64, RED, WHITE), W / 2, 830, scale=eb((lt - 0.6) / 0.3))
        pop_text(img, "Agende pelo *DIRECT*", lt - 1.0, 1000, "mont9", 70)
        pop_text(img, "Comenta *\"EU QUERO\"* que eu te respondo", lt - 1.5, 1250, "mont8", 58)
        flash(img, 0.9 * (1 - lt / 0.15))
        return img
    return 4.0, f, r

SCENES = [sc_hook, sc_before, sc_after, sc_photo, sc_compare, sc_cta]

if __name__ == "__main__":
    preview = len(sys.argv) > 3
    enc = None
    if not preview:
        enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    T = 0.0
    for si, mk in enumerate(SCENES):
        dur, fn, rd = mk()
        n = int(round(dur * FPS))
        for i in range(n):
            fr = fn(i / FPS).convert("RGB")
            if preview and i in (int(n * 0.15), int(n * 0.7)):
                fr.resize((360, 640)).save(f"{S}/rv_{si}_{i}.jpg", quality=85)
            if enc: enc.stdin.write(fr.tobytes())
        if rd: rd.close()
        T += dur; print("cena", si, "ok", round(T, 1), flush=True)
    if enc: enc.stdin.close(); enc.wait()
    print("ok", OUT, round(T, 1), "s")
