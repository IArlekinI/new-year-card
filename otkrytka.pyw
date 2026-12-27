"""
Новогодняя открытка с купоном внутри.
Запуск: двойной клик по otkrytka.pyw
Отдельная программа: двойной клик по build_exe.bat, появится Otkrytka.exe

Управление: клик по обложке - раскрыть, клик по купону - достать,
клик по кружке - дзынь!, клик мимо купона - убрать обратно,
клик по левой странице - закрыть открытку.
F5 - сбросить таймер купона (пригодится после проверки), Esc - выход.
"""
import json
import math
import random
import sys
import time
import tkinter as tk
from tkinter import font as tkfont
from pathlib import Path

# ------------------ ЭТО МОЖНО МЕНЯТЬ ПОД СЕБЯ ------------------
NAME = ""                 # имя получателя, можно оставить пустым
YEAR = "2027"
MESSAGE = (
    "Спасибо за этот год: за разговоры, помощь и хорошее настроение.\n\n"
    "Пусть в новом году будет больше поводов радоваться, рядом окажутся "
    "нужные люди, а планы сбываются без лишней суеты.\n\n"
    "Тепла, удачи и отличных новостей!"
)
SIGNATURE = "С наилучшими\nпожеланиями"
WISHES_TITLE = "В новом году желаю"
WISHES = [
    "крепкого здоровья",
    "интересных дел",
    "легких понедельников",
    "отдыха без будильника",
]
COUPON_TITLE = "Кружка какао\nза мой счет"
COUPON_TERMS = "в течение 24 часов с момента открытия"
COUPON_HOURS = 24
# ---------------------------------------------------------------

SAVE_FILE = Path.home() / ".new_year_card.json"

VW, VH = 1000, 700            # условные размеры сцены
W, H = 400, 540               # размер одной страницы
SPINE, TOP = VW / 2, 70       # сгиб раскрытой открытки и ее верх
CW, CH = 760, 360             # размер купона
POCKET_Y = TOP + 425          # верхний край кармашка
SLOT = (SPINE + W / 2, POCKET_Y + 16, 0.42)   # купон в кармашке

NIGHT, HILL, HILL2 = "#12303b", "#1d4753", "#285c66"
RED, RED_DARK, RED_LIGHT = "#b4283c", "#8f1b2e", "#cf4456"
PAPER, PAPER2, INK = "#fbf2e3", "#f1e3cb", "#3a2a2c"
GOLD, GOLD_DARK, GREEN = "#f3bf50", "#d99a2b", "#1f5b4c"
COCOA, SHADOW = "#7a4632", "#0c232b"


def mix(a, b, t):
    """Плавный переход между двумя цветами."""
    t = max(0.0, min(1.0, t))
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))


def ease(t):
    return t * t * (3 - 2 * t)


def oval_points(cx, cy, rx, ry, n=28):
    return [(cx + rx * math.cos(2 * math.pi * i / n),
             cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


class Card:
    def __init__(self, root):
        self.root = root
        root.title("Новогодняя открытка")
        scale = min(root.winfo_screenwidth() / VW, root.winfo_screenheight() / VH)
        self.s = scale * 0.85
        root.resizable(False, False)
        self.c = tk.Canvas(root, width=round(VW * self.s), height=round(VH * self.s),
                           bg=NIGHT, highlightthickness=0)
        self.c.pack()

        have = set(tkfont.families(root))

        def pick(*names):
            return next((n for n in names if n in have), "TkDefaultFont")

        self.hand = pick("Segoe Print", "Comic Sans MS", "Noteworthy", "DejaVu Sans")
        self.serif = pick("Georgia", "Times New Roman", "DejaVu Serif")
        self.sizes = {}                     # подобранные размеры шрифтов

        self.open_t, self.open_to = 0.0, 0  # раскрытие открытки 0..1
        self.pull_t, self.pull_to = 0.0, 0  # вытаскивание купона 0..1
        self.clink = 0.0
        self.bits = []                      # конфетти и звездочки
        self.snow = [[random.uniform(0, VW), random.uniform(0, VH),
                      random.uniform(1.2, 3.8), random.random() * 6] for _ in range(90)]
        self.opened_at, self.clinks = self.load()

        self.c.bind("<Button-1>", self.click)
        self.c.bind("<Motion>", self.motion)
        root.bind("<Escape>", lambda e: root.destroy())
        root.bind("<F5>", self.reset)
        self.last = time.time()
        self.tick()

    # ---------- сохранение: таймер идет, даже если закрыть программу ----------
    def load(self):
        try:
            data = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
            return float(data["opened"]), int(data.get("clinks", 0))
        except (OSError, ValueError, KeyError, TypeError):
            return None, 0

    def save(self):
        try:
            SAVE_FILE.write_text(json.dumps(
                {"opened": self.opened_at, "clinks": self.clinks}), encoding="utf-8")
        except OSError:
            pass

    def reset(self, _event=None):
        try:
            SAVE_FILE.unlink()
        except OSError:
            pass
        self.opened_at, self.clinks = None, 0
        self.open_t = self.open_to = self.pull_t = self.pull_to = 0

    # ---------- рисование в условных координатах ----------
    def poly(self, pts, fill, **kw):
        self.c.create_polygon([v * self.s for p in pts for v in p], fill=fill, **kw)

    def line(self, pts, fill, width, **kw):
        self.c.create_line([v * self.s for p in pts for v in p], fill=fill,
                           width=max(1, width * self.s), capstyle="round",
                           joinstyle="round", **kw)

    def oval(self, x, y, rx, ry, fill, **kw):
        s = self.s
        kw.setdefault("outline", "")
        self.c.create_oval((x - rx) * s, (y - ry) * s, (x + rx) * s, (y + ry) * s,
                           fill=fill, **kw)

    def text(self, x, y, txt, size, fill, family=None, bold=False, **kw):
        px = max(1, round(size * self.s))
        if "width" in kw:
            kw["width"] = kw["width"] * self.s
        return self.c.create_text(x * self.s, y * self.s, text=txt, fill=fill,
                                  font=(family or self.serif, -px,
                                        "bold" if bold else "normal"), **kw)

    def fit(self, key, x, y, txt, size, fill, box_w, box_h, wrap=True, **kw):
        """Текст, который сам уменьшается, если не влезает."""
        size = self.sizes.get(key, size)
        if wrap:
            kw["width"] = box_w
        while True:
            item = self.text(x, y, txt, size, fill, **kw)
            x1, y1, x2, y2 = self.c.bbox(item)
            if size <= 8 or (y2 - y1 <= box_h * self.s and x2 - x1 <= box_w * self.s + 4):
                self.sizes[key] = size
                return
            self.c.delete(item)
            size -= 0.5

    def star(self, x, y, r, fill, turn=0.0):
        self.poly([(x + (r if i % 2 == 0 else r * 0.45) * math.sin(turn + i * math.pi / 5),
                    y - (r if i % 2 == 0 else r * 0.45) * math.cos(turn + i * math.pi / 5))
                   for i in range(10)], fill)

    # ---------- части сцены ----------
    def draw_background(self, now):
        self.oval(860, 95, 42, 42, "#f7e6b5")
        self.oval(842, 86, 38, 38, NIGHT)
        self.oval(180, 820, 560, 260, HILL)
        self.oval(800, 850, 640, 270, HILL2)
        for f in self.snow:
            self.oval(f[0] + 12 * math.sin(now + f[3]), f[1], f[2], f[2], "#e9f3f3")

    def spine_x(self):
        """Закрытая открытка стоит по центру, при раскрытии сгиб едет вправо."""
        return SPINE - W / 2 * (1 - ease(self.open_t))

    def draw_right_page(self, x):
        self.poly([(x + 8, TOP + 10), (x + W + 8, TOP + 10),
                   (x + W + 8, TOP + H + 10), (x + 8, TOP + H + 10)], SHADOW)
        self.poly([(x, TOP), (x + W, TOP), (x + W, TOP + H), (x, TOP + H)], PAPER)
        self.poly([(x, TOP), (x + 10, TOP), (x + 10, TOP + H), (x, TOP + H)], PAPER2)
        if self.open_t < 0.05:
            return
        self.fit("ptitle", x + W / 2, TOP + 52, WISHES_TITLE, 27, RED, W - 60, 60, bold=True)
        step = min(48, 205 / max(1, len(WISHES)))
        for i, p in enumerate(WISHES):
            y = TOP + 113 + i * step
            self.star(x + 42, y, 10, GOLD_DARK)
            self.fit(f"p{i}", x + 62, y, p, 18, INK, W - 84, step, wrap=False,
                     family=self.hand, anchor="w")
        self.text(x + W / 2, TOP + 316, "и еще кое-что в кармашке", 15, GREEN,
                  family=self.hand)

    def draw_pocket(self, x):
        l, r, b = x + 22, x + W - 22, TOP + H - 14
        mid = x + W / 2
        self.poly([(l, POCKET_Y), (mid - 45, POCKET_Y), (mid, POCKET_Y + 24),
                   (mid + 45, POCKET_Y), (r, POCKET_Y), (r, b), (l, b)], GREEN)
        self.line([(l + 8, POCKET_Y + 8), (l + 8, b - 8), (r - 8, b - 8),
                   (r - 8, POCKET_Y + 8)], "#7fb3a0", 1.6, dash=(6, 5))
        self.star(mid, POCKET_Y + 60, 20, GOLD)

    def draw_cover(self, x, now):
        """Обложка поворачивается вокруг сгиба с простой перспективой."""
        a = math.pi * ease(self.open_t)
        cos, sin = math.cos(a), math.sin(a)

        def p(px, py):
            k = 1 / (1 - px * sin / 1500)
            return x + px * cos * k, TOP + H / 2 + (py - H / 2) * k

        def shape(pts, fill, **kw):
            self.poly([p(*q) for q in pts], fill, **kw)

        def stroke(pts, fill, width, **kw):
            self.line([p(*q) for q in pts], fill, width, **kw)

        rect = [(0, 0), (W, 0), (W, H), (0, H)]
        if cos < 0:                                   # видна внутренняя сторона
            shape(rect, mix(PAPER, "#cdbfa8", sin))
            self.draw_left_page(x, (self.open_t - 0.86) / 0.14)
            return

        shape(rect, mix(RED, RED_DARK, sin))
        frame = [(16, 16), (W - 16, 16), (W - 16, H - 16), (16, H - 16), (16, 16)]
        stroke(frame, GOLD, 2)

        # пушистая елка: ярусы рисуются снизу вверх
        mid = W / 2
        shape([(mid - 15, 370), (mid + 15, 370), (mid + 15, 422), (mid - 15, 422)], "#6b3a2a")
        for gx, gy, gw, box, bow in ((mid - 98, 391, 52, GOLD, GREEN),
                                     (mid + 30, 387, 42, PAPER, GREEN),
                                     (mid + 78, 396, 34, "#8fd0bd", PAPER)):
            shape([(gx, gy), (gx + gw, gy), (gx + gw, 422), (gx, 422)], box)
            c = gx + gw / 2
            shape([(c - 4, gy), (c + 4, gy), (c + 4, 422), (c - 4, 422)], bow)
            shape([(c, gy), (c - 13, gy - 11), (c - 15, gy + 1)], bow)
            shape([(c, gy), (c + 13, gy - 11), (c + 15, gy + 1)], bow)

        balls = []
        tiers = [(238, 352, 140, 7), (182, 290, 112, 6), (134, 228, 84, 5), (94, 168, 56, 4)]
        for n, (top, bot, wide, waves) in enumerate(tiers):
            left, right, hem = [], [], []
            for i in range(13):
                t = i / 12
                dx = wide * (0.62 * t + 0.38 * t ** 3)      # ветки загибаются наружу
                left.append((mid - dx, top + (bot - top) * t))
                right.append((mid + dx, top + (bot - top) * t))
            steps = waves * 8
            for i in range(steps + 1):
                u = 2 * i / steps - 1
                hem.append((mid + wide * u, bot + 14 * (1 - u * u)
                            + 9 * abs(math.sin(math.pi * waves * i / steps))))
            shape(left + hem + right[::-1], mix(GREEN, "#3f9a72", n / 4))
            half = [q for q in hem if q[0] >= mid]
            shape([(mid, top)] + half + right[::-1], mix("#17483d", "#2f7d5e", n / 4))
            stroke(hem, "#ffffff", 5)                       # снег на кончиках веток
            # гирлянда провисает поперек яруса
            gy = top + (bot - top) * 0.62
            gw = wide * 0.44
            stroke([(mid + gw * (j / 8 - 1), gy + 13 * (1 - (j / 8 - 1) ** 2) - 5 * (j / 8 - 1))
                    for j in range(17)], GOLD, 2)
            count = 5 - n // 2
            for j in range(count):
                u = (2 * j / (count - 1) - 1) * 0.86
                balls.append((mid + gw * u, gy + 13 * (1 - u * u) - 5 * u + 4, 6 if n < 3 else 5))
        colors = [GOLD, "#ff8f80", "#ffffff", "#8fd0bd"]
        for i, (bx, by, r) in enumerate(balls):
            glow = 0.5 + 0.5 * math.sin(now * 3 + i * 1.7)
            shape(oval_points(bx, by, r + 1.5 * glow, r + 1.5 * glow, 16),
                  mix(GREEN, colors[i % 4], 0.78 + 0.22 * glow))
        star = []
        for i in range(10):
            r = 24 if i % 2 == 0 else 10
            ang = -math.pi / 2 + i * math.pi / 5
            star.append((W / 2 + r * math.cos(ang), 86 + r * math.sin(ang)))
        shape(star, GOLD)

        # надписи тают в самом начале поворота
        fade = a / 0.55
        if fade < 1:
            tx, _ = p(W / 2, 0)
            base = mix(RED, RED_DARK, sin)
            self.fit("cover", tx, TOP + 454, "С Новым годом!", 38, mix(PAPER, base, fade),
                     W - 60, 60, bold=True)
            self.text(tx, TOP + 496, YEAR, 28, mix(GOLD, base, fade), bold=True)

    def draw_left_page(self, x, fade):
        if fade <= 0:
            return
        l = x - W
        self.fit("hello", l + W / 2, TOP + 52, f"{NAME},\nс Новым годом!" if NAME else "С Новым годом!", 27,
                 mix(PAPER, RED, fade), W - 50, 60, bold=True, justify="center")
        self.fit("msg", l + 34, TOP + 96, MESSAGE, 19, mix(PAPER, INK, fade),
                 W - 68, 335, family=self.hand, anchor="nw")
        self.fit("sign", l + W - 34, TOP + H - 26, SIGNATURE, 18, mix(PAPER, GREEN, fade),
                 W - 68, 72, family=self.hand, anchor="se", justify="right")

    def coupon_place(self):
        """Где сейчас купон: сначала выезжает вверх, потом летит в центр."""
        x0, y0, k0 = SLOT
        t = self.pull_t
        up = y0 - 95 * ease(min(1, t / 0.35))
        f = ease(max(0, (t - 0.35) / 0.65))
        return x0 + (VW / 2 - x0) * f, up + (VH / 2 - up) * f, k0 + (1 - k0) * f

    def left_seconds(self):
        if self.opened_at is None:
            return COUPON_HOURS * 3600
        return max(0, self.opened_at + COUPON_HOURS * 3600 - time.time())

    def draw_coupon(self, now):
        cx, cy, k = self.coupon_place()

        def q(x, y):
            return cx + (x - CW / 2) * k, cy + (y - CH / 2) * k

        def txt(x, y, s, size, fill, **kw):
            px, py = q(x, y)
            self.text(px, py, s, size * k, fill, **kw)

        # контур билета с полукруглыми вырезами по бокам
        pts: list[tuple[float, float]] = [(0, 0), (CW, 0)]
        notch = 26
        pts += [(CW - notch * math.sin(math.pi * i / 10),
                 CH / 2 - notch * math.cos(math.pi * i / 10)) for i in range(11)]
        pts += [(CW, CH), (0, CH)]
        pts += [(notch * math.sin(math.pi * i / 10),
                 CH / 2 + notch * math.cos(math.pi * i / 10)) for i in range(11)]
        d = 10 * k
        self.poly([(a + d, b + d) for a, b in (q(*z) for z in pts)], SHADOW)
        self.poly([q(*z) for z in pts], GOLD)
        self.line([q(475, 22), q(475, CH - 22)], GOLD_DARK, 3 * k, dash=(8, 7))

        txt(255, 48, "КУПОН № 1", 26, RED, bold=True)
        txt(255, 122, COUPON_TITLE, 38, INK, bold=True, justify="center")
        txt(255, 192, COUPON_TERMS, 19, INK, justify="center")

        left = self.left_seconds()
        l, t = q(70, 224)
        r, b = q(440, 326)
        self.poly([(l, t), (r, t), (r, b), (l, b)], RED if left else GREEN)
        if left:
            sec = math.ceil(left)
            clock = f"{sec // 3600:02d}:{sec // 60 % 60:02d}:{sec % 60:02d}"
            txt(255, 264, clock, 44, PAPER, bold=True)
            if self.opened_at:
                until = time.strftime("%d.%m в %H:%M", time.localtime(
                    self.opened_at + COUPON_HOURS * 3600))
                txt(255, 306, f"купон действует до {until}", 17, PAPER)
        else:
            txt(255, 260, "Срок купона вышел", 26, PAPER, bold=True)
            txt(255, 298, "но какао можно выпить и так", 17, PAPER)

        self.draw_mug(q, k, now)
        if self.clinks:
            txt(615, 336, f"дзынь: {self.clinks}", 18, INK, family=self.hand)
        elif self.pull_t >= 1:
            txt(615, 336, "нажми на кружку", 18, INK, family=self.hand)

    def draw_mug(self, q, k, now):
        """Кружка какао: пар колышется, от клика кружка подпрыгивает."""
        shift = 9 * self.clink * math.sin(now * 38)
        jump = -16 * self.clink

        def at(x, y):
            return q(608 + x + shift, 205 + y + jump)

        def blob(x, y, rx, ry, fill):
            px, py = at(x, y)
            self.oval(px, py, rx * k, ry * k, fill)

        px, py = q(608, 300)
        self.oval(px, py, 92 * k, 13 * k, GOLD_DARK)
        for i in (-1, 0, 1):                            # пар
            self.line([at(i * 30 + 7 * math.sin(now * 2.2 + i + j * 0.8), -72 - j * 9)
                       for j in range(8)], "#fff3d6", 6 * k, smooth=True)
        self.line([at(62 + 40 * math.sin(math.pi * j / 14),
                      2 - 32 * math.cos(math.pi * j / 14)) for j in range(15)],
                  RED_DARK, 15 * k, smooth=True)        # ручка
        body = [(-70, -45)]
        body += [(-70 + 24 * (1 - math.cos(math.pi / 2 * j / 8)),
                  66 + 24 * math.sin(math.pi / 2 * j / 8)) for j in range(9)]
        body += [(-x, y) for x, y in reversed(body)]
        self.poly([at(*z) for z in body], RED)
        blob(0, -45, 70, 19, PAPER)
        blob(0, -44, 61, 14, COCOA)
        blob(-22, -47, 15, 9, "#ffffff")                # зефирки
        blob(12, -42, 15, 9, "#ffffff")
        blob(33, -50, 12, 7, "#ffe1dc")
        sx, sy = at(0, 26)
        self.star(sx, sy, 32 * k, PAPER)
        if self.clink > 0.1:
            x, y = q(540, 84 - 26 * (1 - self.clink))
            self.text(x, y, "дзынь!", 30 * k, RED, family=self.hand, bold=True, angle=14)

    # ---------- действия ----------
    def burst(self, x, y, n, stars=False):
        for _ in range(n):
            a = random.uniform(0, 2 * math.pi)
            v = random.uniform(80, 420)
            self.bits.append({"x": x, "y": y, "vx": v * math.cos(a),
                              "vy": v * math.sin(a) - 180, "life": 1.0,
                              "star": stars, "r": random.uniform(5, 11),
                              "a": random.uniform(0, 6),
                              "color": random.choice(["#ffffff", RED_LIGHT, "#ffe3a1"]
                                                     if stars else
                                                     [RED_LIGHT, "#8fd0bd", "#ffffff", GOLD])})

    def zone(self, event):
        """На что показывает мышь."""
        x, y = event.x / self.s, event.y / self.s
        inside_y = TOP <= y <= TOP + H
        if self.open_t == 0:
            return "cover" if inside_y and abs(x - SPINE) <= W / 2 else None
        if self.open_t < 1 or 0 < self.pull_t < 1:
            return None
        if self.pull_t == 1:
            if math.hypot(x - (VW / 2 + 608 - CW / 2), y - (VH / 2 + 205 - CH / 2)) < 88:
                return "mug"
            if abs(x - VW / 2) < CW / 2 and abs(y - VH / 2) < CH / 2:
                return None
            return "put_back"
        if SPINE < x < SPINE + W and TOP + 335 < y < TOP + H:
            return "coupon"
        if SPINE - W < x < SPINE and inside_y:
            return "close"
        return None

    def motion(self, event):
        hot = self.zone(event) in ("cover", "mug", "coupon", "close")
        self.c.configure(cursor="hand2" if hot else "")

    def click(self, event):
        z = self.zone(event)
        if z == "cover":
            self.open_to = 1
        elif z == "close":
            self.open_to = 0
        elif z == "put_back":
            self.pull_to = 0
        elif z == "coupon":
            self.pull_to = 1
            if self.opened_at is None:          # отсчет пошел
                self.opened_at = time.time()
                self.save()
        elif z == "mug":
            self.clink = 1.0
            self.clinks += 1
            self.save()
            self.burst(VW / 2 + 608 - CW / 2, VH / 2 + 160 - CH / 2, 16, stars=True)

    # ---------- кадр ----------
    def update(self, dt):
        self.open_t += max(-dt / 1.3, min(dt / 1.3, self.open_to - self.open_t))
        before = self.pull_t
        self.pull_t += max(-dt / 1.1, min(dt / 1.1, self.pull_to - self.pull_t))
        if before < 1 <= self.pull_t:
            self.burst(VW / 2, VH / 2 - 60, 90)
        self.clink = max(0.0, self.clink - dt * 1.4)
        for f in self.snow:
            f[1] += (14 + f[2] * 14) * dt
            if f[1] > VH + 5:
                f[0], f[1] = random.uniform(0, VW), -5
        for b in self.bits:
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
            b["vy"] += 420 * dt
            b["a"] += 6 * dt
            b["life"] -= dt * 0.55
        self.bits = [b for b in self.bits if b["life"] > 0 and b["y"] < VH + 20]

    def draw(self, now):
        self.c.delete("all")
        self.draw_background(now)
        x = self.spine_x()
        self.draw_right_page(x)
        out = self.pull_t > 0.35                # купон уже вылетел из кармашка
        if self.open_t > 0.05:
            if not out:
                # пока страница едет, купон едет вместе с ней
                dx = (x - SPINE) * self.s
                first = self.c.create_line(0, 0, 0, 0)
                self.draw_coupon(now)
                for item in self.c.find_all():
                    if item > first:
                        self.c.move(item, dx, 0)
            self.draw_pocket(x)
        self.draw_cover(x, now)
        if out:
            self.draw_coupon(now)
        for b in self.bits:
            r = b["r"] * min(1, b["life"] * 2)
            if b["star"]:
                self.star(b["x"], b["y"], r * 1.4, b["color"], b["a"])
            else:
                c, s = math.cos(b["a"]) * r, math.sin(b["a"]) * r
                self.poly([(b["x"] + c, b["y"] + s), (b["x"] - s / 2, b["y"] + c / 2),
                           (b["x"] - c, b["y"] - s), (b["x"] + s / 2, b["y"] - c / 2)], b["color"])
        hint = ""
        if self.open_t == 0:
            hint = "нажми на открытку"
        elif self.open_t == 1 and self.pull_t == 0:
            hint = "загляни в кармашек"
        elif self.pull_t == 1:
            hint = "нажми мимо купона, чтобы убрать его"
        self.text(VW / 2, VH - 38, hint, 18, "#ffffff", family=self.hand)

    def tick(self):
        now = time.time()
        self.update(min(0.05, max(0.0, now - self.last)))
        self.last = now
        self.draw(now)
        self.root.after(25, self.tick)


def main():
    try:                                        # четкая картинка на Windows
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, AttributeError, OSError):
        pass
    root = tk.Tk()
    if getattr(sys, "frozen", False):           # значок окна в exe-версии
        try:
            root.iconbitmap(sys.executable)
        except tk.TclError:
            pass
    Card(root)
    root.mainloop()


if __name__ == "__main__":
    main()
