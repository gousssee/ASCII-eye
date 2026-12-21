"""Occhio di caratteri che segue il mouse e balla con l'audio del PC.
Installazione:  pip install numpy pillow soundcard
Sinistro: trascina. Doppio clic: ammicca. Destro: chiude.
"""
import math, random, sys, threading, time
import tkinter as tk
from tkinter import messagebox
try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont, ImageTk
except ImportError:
    tk.Tk().withdraw()
    messagebox.showerror("Occhio", "Apri il Prompt e scrivi:\npip install numpy pillow soundcard")
    sys.exit()

if sys.platform == "win32":
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        ctypes.windll.winmm.timeBeginPeriod(1)     # timer precisi: più fluido
    except Exception:
        pass

CW, CH = 6, 10
COL, RIG = 85, 45
W, H = COL * CW, RIG * CH
A, B = W / 2 - 14, H * 0.29
R = B * 0.72

# ---------- caratteri pre-disegnati ----------
SIMBOLI = " .:-=+*#%@$&|/\\~^'oO0x;"
for nome in ("consolab.ttf", "DejaVuSansMono-Bold.ttf", "Menlo.ttc", "cour.ttf"):
    try:
        font = ImageFont.truetype(nome, 11)
        break
    except OSError:
        font = ImageFont.load_default()
atlante = np.zeros((len(SIMBOLI), CH, CW), np.float32)
for i, s in enumerate(SIMBOLI):
    g = Image.new("L", (CW, CH))
    ImageDraw.Draw(g).text((0, -1), s, fill=255, font=font)
    atlante[i] = np.asarray(g) / 255
atlante8 = (atlante * 255).astype(np.uint16)
def I(s): return SIMBOLI.index(s)
def serie(t): return np.array([I(c) for c in t])

X, Y = np.meshgrid(np.arange(COL) * CW + CW / 2 - W / 2,
                   np.arange(RIG) * CH + CH / 2 - H / 2)
PX, PY = np.meshgrid(np.arange(W) - W / 2, np.arange(H) - H / 2)
rumore = np.random.default_rng(3).random(X.shape)

# vene ramificate, calcolate una volta sola
vene = np.zeros((H, W), np.float32)
def ramo(x, y, ang, lung, forza):
    for passo in range(lung):
        ang += random.uniform(-0.35, 0.35)
        x += math.cos(ang) * 4
        y += math.sin(ang) * 4
        ix, iy = int(x + W / 2), int(y + H / 2)
        if 3 <= ix < W - 3 and 3 <= iy < H - 3:
            vene[iy - 3:iy + 3, ix - 2:ix + 2] = forza * (1 - passo / lung * 0.6)
        if random.random() < 0.08 and forza > 0.5:
            ramo(x, y, ang + random.choice((-0.9, 0.9)), lung // 2, forza * 0.7)
for lato in (-1, 1):
    for k in range(6):
        ramo(lato * A * 0.93, (k - 2.5) * 13, math.pi if lato > 0 else 0, 30, 1.0)

# ---------- audio ----------
audio = {"bassi": 0.0, "medi": 0.0, "alti": 0.0, "colpo": False,
         "bande": np.zeros(48), "quando": 0.0, "errore": ""}

def ascolta():
    try:
        import soundcard as sc
        if sys.platform == "win32":
            ctypes.windll.ole32.CoInitializeEx(None, 0)
        mic = sc.get_microphone(str(sc.default_speaker().id), include_loopback=True)
        buf, hann = np.zeros(2048), np.hanning(2048)
        f = np.fft.rfftfreq(2048, 1 / 44100)
        lim = np.geomspace(40, 12000, 49)
        fette = [(f >= a) & (f < max(b, a + 22)) for a, b in zip(lim[:-1], lim[1:])]
        zone = [(f >= a) & (f < b) for a, b in ((30, 160), (160, 2000), (2000, 12000))]
        massimi, media, ultimo = [0.002] * 3, 0.0, 0.0
        with mic.recorder(samplerate=44100, blocksize=256) as rec:
            while True:
                d = rec.record(numframes=512).mean(axis=1)
                buf = np.concatenate((buf[len(d):], d))
                sp = np.abs(np.fft.rfft(buf * hann)) / 512
                v = []
                for i, z in enumerate(zone):
                    x = float(np.sqrt(np.mean(sp[z] ** 2)))
                    massimi[i] = max(x, massimi[i] * 0.997, 0.002)
                    v.append(x / massimi[i])
                audio["bassi"], audio["medi"], audio["alti"] = v
                ora = time.time()
                if v[0] > 0.45 and v[0] > media * 1.3 and ora - ultimo > 0.18:
                    audio["colpo"], ultimo = True, ora
                media = media * 0.93 + v[0] * 0.07
                audio["bande"] = np.clip([sp[m].max() / (massimi[0] * 2) for m in fette], 0, 1)
                audio["quando"] = ora
    except Exception as e:
        audio["errore"] = f"audio non disponibile: {e}"[:70]

# ---------- finestra ----------
root = tk.Tk()
root.overrideredirect(True)
root.attributes("-topmost", True)
if sys.platform == "win32":
    root.attributes("-transparentcolor", "#010101")
root.geometry(f"{W}x{H}+{(root.winfo_screenwidth()-W)//2}+{(root.winfo_screenheight()-H)//2}")
canvas = tk.Canvas(root, width=W, height=H, bg="#010101", highlightthickness=0)
canvas.pack()
foto = ImageTk.PhotoImage("RGB", (W, H))
canvas.create_image(0, 0, image=foto, anchor="nw")
avviso = canvas.create_text(W / 2, H - 8, fill="#ff0000", font=("Courier", -11))

s = dict(x=0.0, y=0.0, bassi=0.0, furia=0.0, salto=0.0, vel=0.0, giro=0.0,
         pupilla=0.4, battito=-9.0, onda=9.0, mx=0, my=0, t=time.perf_counter())
bande = np.zeros(48)

def disegna(apertura, t):
    idx = np.zeros(X.shape, int)
    col = np.zeros(X.shape + (3,), np.float32)
    def strato(m, simbolo, r, g=0, b=0):
        idx[m] = simbolo[m] if isinstance(simbolo, np.ndarray) else simbolo
        for k, c in enumerate((r, g, b)):
            col[..., k][m] = c[m] if isinstance(c, np.ndarray) else c

    y = Y - s["salto"]
    u = X / A
    curva = np.clip(1 - u * u, 0, None) ** 0.85
    alto, basso = -B * curva * apertura, B * curva * apertura * 0.92
    dentro = (np.abs(u) < 1) & (y > alto) & (y < basso)

    # colature che scendono dalla palpebra
    colonna = rumore[0]
    scia = (t * (0.25 + colonna * 0.5) + colonna * 7) % 1.6
    lunga = 25 + 45 * colonna + 40 * s["bassi"]
    testa = basso + scia * 75
    sotto = y - basso
    cola = (colonna > 0.7) & (np.abs(u) < 0.85) & (sotto > 6) & (y < testa) & (y > testa - lunga)
    sfuma = np.clip(1 - (testa - y) / lunga, 0, 1)
    strato(cola, serie(":;|0$")[(rumore * 5).astype(int)], 60 + 180 * sfuma)
    strato(cola & (testa - y < CH), I("o"), 255, 40, 40)
    # bulbo ombreggiato e vene
    luce = np.clip(1 - (u * u + (y / (B * 1.2)) ** 2), 0, 1)
    strato(dentro, serie(".::;")[np.clip(((1 - luce) * 4).astype(int), 0, 3)], 40 + 60 * luce)
    v = vene[np.clip((y + H / 2).astype(int), 0, H - 1), (X + W / 2).astype(int)]
    soglia = 1 - min(0.3 + s["furia"] + audio["alti"] * 0.6, 1)
    strato(dentro & (v > 0) & (np.abs(u) > 0.35 + soglia * 0.5), I("~"), 110 + 145 * v)

    # iride: fibre, anelli, equalizzatore
    dx, dy = X - s["x"], y - s["y"]
    d = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    banda = bande[np.clip((np.abs(np.arctan2(dx, dy)) / math.pi * 48).astype(int), 0, 47)]
    strato(dentro & (d >= R) & (d < R * (1 + banda * 0.9)),
           serie("|+*#")[(d / 9).astype(int) % 4], 150 + 105 * banda, 40 * banda ** 3)
    fibre = 0.5 + 0.5 * np.sin(ang * 23 + s["giro"] + np.sin(d / 7) * 2)
    direzione = serie("-\\|/")[((ang + math.pi / 8) / (math.pi / 4)).astype(int) % 4]
    iride = dentro & (d < R)
    strato(iride, np.where(rumore > 0.8, I("%"), direzione), 90 + 165 * fibre,
           50 * fibre * np.clip(1 - d / R, 0, 1))
    strato(iride & (d > R * 0.86), I("#"), 120)
    strato(iride & (np.abs(d - R * (s["pupilla"] + 0.16)) < 5), I("*"), 255, 70)

    rune = iride & (np.abs(d - R * 0.72) < 6)
    giri = ((ang + s["giro"] * 0.25) / math.tau * 36).astype(int)
    strato(rune, serie("$&@#%x0*")[giri % 8], np.where(giri % 2, 255, 110))
    # scintille sparate dai colpi di cassa
    if s["onda"] < 0.6:
        n = s["onda"]
        for i in range(36):
            a, vel = i * math.tau / 36 + i % 3 * 0.1, 260 + (i * 47) % 200
            ex = s["x"] + math.cos(a) * (R + vel * n)
            ey = s["y"] + math.sin(a) * (R * 0.8 + vel * n * 0.7) + 180 * n * n
            strato((np.abs(X - ex) < CW) & (np.abs(y - ey) < CH / 2), I("*"), 255 * (1 - n), 50 * (1 - n))
    # pupilla: diventa una fessura da gatto quando è agitato
    stretta = 1 - 0.6 * s["furia"]
    dp = np.hypot(dx / stretta, dy / (1 + 0.5 * s["furia"])) / R
    strato(dentro & (dp < s["pupilla"]), I("@"), 45)
    # onda d'urto sui colpi di cassa
    if s["onda"] < 0.3:
        raggio = R * (0.5 + s["onda"] * 6)
        strato(dentro & (np.abs(d - raggio) < 5), I("o"), 255, 60, 60)
    # riflessi
    for ox, oy, rr, c in ((-0.3, -0.32, 0.17, 255), (0.27, 0.25, 0.08, 200)):
        strato(dentro & (np.hypot(dx - ox * R, dy - oy * R) < rr * R), I("O"), c, c * 0.8, c * 0.8)

    # palpebre
    strato((np.abs(u) < 1) & (np.abs(y - alto) < 8), I("#"), 255, 25, 25)
    strato((np.abs(u) < 1) & (np.abs(y - alto + 9) < 4), I("="), 150)
    strato((np.abs(u) < 1) & (np.abs(y - basso) < 6), I("="), 200, 10, 10)

    punte = (np.abs(u) >= 0.9) & (np.abs(u) < 1.1) & (np.abs(y - (np.abs(u) - 1) * 30) < 7)
    strato(punte, I("#"), 255, 20, 20)
    strato((np.abs(u) < 0.85) & (np.abs(y - alto + 24 + 8 * s["bassi"]) < 5), I("^"), 90 + 140 * s["bassi"])
    # composizione veloce dell'immagine
    alfa = atlante8[idx].transpose(0, 2, 1, 3).reshape(H, W)
    colore = col.astype(np.uint16).repeat(CH, 0).repeat(CW, 1)
    img = ((colore * alfa[:, :, None]) >> 8).astype(np.uint8)
    pu = PX[0] / A
    pc = np.clip(1 - pu * pu, 0, None) ** 0.85 * B * apertura
    py = PY - s["salto"]
    bulbo = (np.abs(pu) < 1) & (py > -pc) & (py < pc * 0.92)
    lettere = alfa > 64
    img[~bulbo & ~lettere] = 1          # trasparente
    img[bulbo & ~lettere] = 0           # nero pieno
    foto.paste(Image.fromarray(img))

def aggiorna():
    global bande
    t = time.perf_counter()
    dt, s["t"] = min(t - s["t"], 0.05), t
    morbido = lambda velocita: 1 - math.exp(-velocita * dt)

    if time.time() - audio["quando"] > 0.15:
        audio.update(bassi=0.0, medi=0.0, alti=0.0, bande=np.zeros(48))
    colpo, audio["colpo"] = audio["colpo"], False
    bande = np.maximum(audio["bande"], bande - dt * 3.5)
    s["bassi"] = max(audio["bassi"], s["bassi"] - dt * 4)

    px, py = root.winfo_pointerx(), root.winfo_pointery()
    mx = px - root.winfo_rootx() - W / 2
    my = py - root.winfo_rooty() - H / 2
    dist = math.hypot(mx, my) or 1
    forza = min(dist / 180, 1)
    k = morbido(40)
    s["x"] += (mx / dist * A * 0.44 * forza - s["x"]) * k
    s["y"] += (my / dist * B * 0.42 * forza - s["y"]) * k

    rapidita = math.hypot(px - s["mx"], py - s["my"]) / max(dt, 0.001)
    s["mx"], s["my"] = px, py
    s["furia"] = max(s["furia"] - dt * 1.5, min(rapidita / 5000, 1))
    bersaglio = 0.58 - 0.3 * min(dist / 700, 1) + s["bassi"] * 0.18
    s["pupilla"] += (bersaglio - s["pupilla"]) * morbido(25)

    if colpo:
        s["vel"], s["onda"] = -800.0, 0.0
    s["onda"] += dt
    s["vel"] += (-s["salto"] * 420 - s["vel"] * 18) * dt
    s["salto"] = max(-30, min(30, s["salto"] + s["vel"] * dt))
    s["giro"] += dt * (1 + audio["medi"] * 14)

    if random.random() < dt * 0.25:
        s["battito"] = t
    fase = (t - s["battito"]) / 0.18
    apertura = 1.0 + s["furia"] * 0.16 - s["bassi"] * 0.25
    if 0 <= fase < 1:
        apertura *= max(0.05, abs(fase * 2 - 1))

    disegna(apertura, t)
    canvas.itemconfigure(avviso, text=audio["errore"])
    root.after(max(1, int(16 - (time.perf_counter() - t) * 1000)), aggiorna)

presa = [0, 0]
def afferra(e): presa[:] = e.x, e.y
def ammicca(e): s["battito"] = time.perf_counter()
canvas.bind("<Button-1>", afferra)
canvas.bind("<B1-Motion>", lambda e: root.geometry(f"+{e.x_root-presa[0]}+{e.y_root-presa[1]}"))
canvas.bind("<Double-Button-1>", ammicca)
canvas.bind("<Button-3>", lambda e: root.destroy())
root.bind("<Escape>", lambda e: root.destroy())

threading.Thread(target=ascolta, daemon=True).start()
aggiorna()
root.mainloop()
