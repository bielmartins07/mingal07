"""Reel completo (~1min25): gancho, antes, processo acelerado com legendas, resultado, comparação, CTA."""
import sys, math, subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
import reel_antes_depois as R

D, OUT = sys.argv[1], sys.argv[2]
SEG = D + "/seg/"
W, H, FPS = R.W, R.H, R.FPS

def step_scene(clips, title, caps, badge):
    """clips: [(arquivo, inicio, duração_saida, velocidade)], caps: [(t0, t1, texto)]"""
    total = sum(c[2] for c in clips)
    state = {"i": -1, "r": None, "t0": 0.0}
    bounds, acc = [], 0.0
    for c in clips: bounds.append(acc); acc += c[2]
    def f(lt):
        idx = max(i for i, b in enumerate(bounds) if lt >= b - 1e-6)
        if idx != state["i"]:
            if state["r"]: state["r"].close()
            fn, st, du, sp = clips[idx]
            state["r"] = R.Reader(SEG + fn, st, sp); state["i"] = idx
        img = state["r"].next()
        clt = lt - bounds[idx]
        img = R.zoom(img, 1.0 + 0.05 * clt / clips[idx][2], 0.5, 0.45).convert("RGBA")
        # selo da etapa + barra de velocidade
        R.place(img, R.pill(badge, "anton", 58, R.RED, R.WHITE), W / 2, 230, scale=R.eb(lt / 0.3) if lt < 0.4 else 1.0)
        sp = clips[idx][3]
        R.place(img, R.pill(f"{sp:g}x ▶▶".replace(" ▶▶", ""), "mont9", 36, (20, 20, 20), R.YEL), W - 120, 230)
        if lt < 2.6:
            R.pop_text(img, title, lt - 0.1, 400, "mont9", 82, 2.6)
        for a, b, txt in caps:
            if a <= lt < b: R.pop_text(img, txt, lt - a, 400, "mont9", 78, b - a)
        R.flash(img, 0.85 * (1 - clt / 0.1))      # corte com flash a cada clipe
        # barra de progresso da etapa
        d = ImageDraw.Draw(img)
        d.rectangle((0, H - 14, int(W * lt / total), H), fill=R.YEL + (255,))
        return img
    class Closer:
        def close(self):
            if state["r"]: state["r"].close()
    return total, f, Closer()

def sc_step1(): return step_scene(
    [("a1.mp4", 2, 5.0, 5), ("a2.mp4", 0, 5.5, 5)],
    "Primeiro o *CONTORNO* na máquina",
    [(2.6, 10.5, "Tudo feito *À MÃO*")], "PASSO 1")

def sc_step2(): return step_scene(
    [("a3.mp4", 0, 6.5, 6), ("a4.mp4", 0, 5.0, 6), ("a5.mp4", 0, 4.5, 6), ("b1.mp4", 0, 5.0, 4)],
    "Agora a *NAVALHA*",
    [(2.6, 11.0, "Pra deixar o desenho *CRAVADO*"), (11.0, 21.0, "Cada linha *NO DETALHE*")], "PASSO 2")

def sc_step3(): return step_scene(
    [("c1.mp4", 14, 4.0, 4), ("c2.mp4", 0, 4.5, 4)],
    "*LÁPIS* pra realçar",
    [(2.6, 8.5, "Contorno *DEFINIDO* de longe")], "PASSO 3")

def sc_step4(): return step_scene(
    [("c3.mp4", 22, 2.6, 3), ("c4.mp4", 8, 5.6, 5)],
    "Acabamento no *DEGRADÊ*",
    [(2.6, 8.2, "Bem *DISFARÇADO*")], "PASSO 4")

def sc_result():
    r = R.Reader(R.AFTER, 1.5, 1.0)
    def f(lt):
        img = R.zoom(r.next(), 1.0 + 0.10 * (0.5 + 0.5 * math.sin(lt * 0.6)), 0.55, 0.45).convert("RGBA")
        R.place(img, R.pill("DEPOIS", "anton", 70, R.RED, R.WHITE), W / 2, 260, scale=R.eb(lt / 0.3))
        R.pop_text(img, "E o resultado *FICOU ASSIM*", lt - 0.1, 450, "mont9", 84)
        R.flash(img, 1 - lt / 0.18)
        return img
    return 6.0, f, r

SCENES = [R.sc_hook, R.sc_before, sc_step1, sc_step2, sc_step3, sc_step4, sc_result, R.sc_photo, R.sc_compare, R.sc_cta]

if __name__ == "__main__":
    preview = len(sys.argv) > 3
    enc = None if preview else subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    T = 0.0
    for si, mk in enumerate(SCENES):
        dur, fn, rd = mk(); n = int(round(dur * FPS))
        for i in range(n):
            if preview and i not in (int(n * 0.1), int(n * 0.6)):
                if rd is not None and hasattr(rd, "next"): pass
            fr = fn(i / FPS).convert("RGB")
            if preview and i in (int(n * 0.1), int(n * 0.6)): fr.resize((270, 480)).save(f"{R.S}/rc_{si:02d}_{i:04d}.jpg", quality=85)
            if enc: enc.stdin.write(fr.tobytes())
        if rd: rd.close()
        T += dur; print("cena", si, round(T, 1), flush=True)
    if enc: enc.stdin.close(); enc.wait()
    print("ok", OUT, round(T, 1), "s")
