"""Fullscreen click-through multi-monitor pixel VFX overlay for Mahoraga."""

from __future__ import annotations

import ctypes
import math
import random
import time
import tkinter as tk
from typing import Callable

from PIL import ImageTk

from arena import get_virtual_screen
from sprites import CHROMA_KEY_HEX, load_death_wheel_frames


def _make_clickthrough(window: tk.Toplevel) -> None:
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = window.winfo_id()
        GWL_EXSTYLE = -20
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | 0x00080000 | 0x00000020 | 0x00000080 | 0x08000000)
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
    except Exception:
        pass


class MahoragaVFXOverlay:
    """Manages fullscreen multi-monitor VFX for Mahoraga: Sword Wave, Swim Splash, Adaptation Flash & Wheel Death Roll."""

    def __init__(self, root: tk.Tk, on_raise_pet: Callable[[], None]) -> None:
        self.root = root
        self.on_raise_pet = on_raise_pet
        self.pw = root.winfo_screenwidth()
        self.ph = root.winfo_screenheight()
        self.vx, self.vy, self.sw, self.sh = get_virtual_screen(root)

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-transparentcolor", CHROMA_KEY_HEX)
        self.win.configure(bg=CHROMA_KEY_HEX)
        self.win.geometry(f"{self.sw}x{self.sh}+{self.vx}+{self.vy}")

        self.canvas = tk.Canvas(
            self.win,
            width=self.sw,
            height=self.sh,
            bg=CHROMA_KEY_HEX,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)
        _make_clickthrough(self.win)
        self.win.withdraw()

        self._death_wheels = [ImageTk.PhotoImage(im) for im in load_death_wheel_frames(92)]

        self._active_effects: list[dict] = []
        self._running = False
        self._visible = False
        self._tick_job: str | None = None

    def _to_local(self, x: int, y: int) -> tuple[int, int]:
        try:
            return x - self.canvas.winfo_rootx(), y - self.canvas.winfo_rooty()
        except Exception:
            return x - self.vx, y - self.vy

    def _add_effect(self, eff: dict) -> None:
        self._active_effects.append(eff)
        if not self._visible:
            self.win.deiconify()
            self.win.geometry(f"{self.sw}x{self.sh}+{self.vx}+{self.vy}")
            self.win.attributes("-topmost", True)
            self.win.attributes("-transparentcolor", CHROMA_KEY_HEX)
            _make_clickthrough(self.win)
            self._visible = True
            self.on_raise_pet()
        if not self._running:
            self._running = True
            self._loop()

    def _hide_if_idle(self) -> None:
        if not self._active_effects and self._visible:
            self.canvas.delete("all")
            self.win.withdraw()
            self._visible = False
            self._running = False

    def _loop(self) -> None:
        if not self._running:
            return
        now = time.perf_counter()
        self.canvas.delete("all")

        alive: list[dict] = []
        for eff in self._active_effects:
            t = now - eff["start"]
            if t <= eff["duration"]:
                try:
                    eff["draw"](t, eff)
                except Exception:
                    pass
                alive.append(eff)
            elif eff.get("on_done"):
                try:
                    eff["on_done"]()
                except Exception:
                    pass

        self._active_effects = alive
        if alive:
            self._tick_job = self.root.after(16, self._loop)
        else:
            self._tick_job = None
            self._hide_if_idle()

    # ------------------------------------------------------------------
    # 0. 出場動畫：十種影法術・黑影湧出＋金色法輪降臨＋「布瑠部由良由良」
    # ------------------------------------------------------------------
    def play_entrance(self, ox: int, oy: int, on_reveal: Callable[[], None]) -> None:
        """Anime-style Ten Shadows Mahoraga entrance: black shadow pool -> golden wheel -> pillar -> reveal."""
        lx, ly = self._to_local(ox, oy)
        revealed = [False]
        wisps = [
            {
                "x_off": random.uniform(-140, 140),
                "spd": random.uniform(160, 420),
                "sz": random.choice([8, 12, 16, 22]),
                "col": random.choice(["#0B0812", "#1F142B", "#FFD23F", "#FFF6C4"]),
            }
            for _ in range(42)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            # 1. Pitch-black Ten Shadows liquid pool expanding on ground
            pool_p = min(1.0, t / 0.45)
            fade = max(0.0, 1.0 - max(0.0, t - 1.55) / 0.70)
            rx = int(175 * pool_p * (0.4 + 0.6 * fade))
            ry = int(42 * pool_p * (0.4 + 0.6 * fade))
            if rx > 10:
                c.create_oval(lx - rx, ly + 72 - ry, lx + rx, ly + 72 + ry, fill="#09070F", outline="#FFD23F", width=4)
                c.create_oval(lx - int(rx * 0.65), ly + 72 - int(ry * 0.65), lx + int(rx * 0.65), ly + 72 + int(ry * 0.65), fill="#1A1124", outline="")

            # 2. Rising shadow wisps & golden sparks
            if t < 1.85:
                for w in wisps:
                    wx = lx + w["x_off"] * (0.5 + 0.5 * pool_p)
                    wy = ly + 72 - w["spd"] * (t % 0.9)
                    sz = max(2, int(w["sz"] * fade))
                    c.create_rectangle(wx - sz, wy - sz, wx + sz, wy + sz, fill=w["col"], outline="")

            # 3. Golden light pillar & rising Dharma Wheel (0.30 - 1.15s)
            if 0.28 <= t <= 1.25:
                pt = (t - 0.28) / 0.97
                pw_col = int(110 * math.sin(math.pi * pt))
                if pw_col > 6:
                    c.create_rectangle(lx - pw_col, 0, lx + pw_col, ly + 80, fill="#1E1404", outline="")
                    c.create_rectangle(lx - int(pw_col * 0.55), 0, lx + int(pw_col * 0.55), ly + 80, fill="#FFD23F", outline="")
                    c.create_rectangle(lx - int(pw_col * 0.22), 0, lx + int(pw_col * 0.22), ly + 80, fill="#FFFCE6", outline="")

            # Reveal Mahoraga body right at the climax flash (t >= 0.85s)!
            if t >= 0.85 and not revealed[0]:
                revealed[0] = True
                on_reveal()

            if 0.85 <= t <= 1.35:
                rt = (t - 0.85) / 0.50
                rad = 50 + rt * 520
                c.create_oval(lx - rad, ly - rad, lx + rad, ly + rad, outline="#FFE066", width=max(2, int(14 * (1 - rt))))

            # Iconic anime summoning banner!
            if 0.15 <= t <= 2.15:
                bx = max(320, min(self.sw - 320, lx))
                by = max(110, ly - 175)
                c.create_rectangle(bx - 300, by - 46, bx + 300, by + 46, fill="#0D0A14", outline="#FFD23F", width=4)
                c.create_text(bx, by - 16, text="布 瑠 部 由 良 由 良", font=("Microsoft JhengHei UI", 15, "bold"), fill="#FFF6C4")
                c.create_text(bx, by + 16, text="八握劍  異戒神將  魔虛羅", font=("Microsoft JhengHei UI", 24, "bold"), fill="#FFD23F")

        self._add_effect({"start": time.perf_counter(), "duration": 2.25, "draw": draw})

    # ------------------------------------------------------------------
    # 1. 單擊：退魔之劍・劍氣 (Scales dynamically with Mahoraga's growth_scale!)
    # ------------------------------------------------------------------
    def play_sword_wave(self, ox: int, oy: int, tx: int, ty: int, scale: float = 1.0) -> None:
        ox, oy = self._to_local(ox, oy)
        tx, ty = self._to_local(tx, ty)
        ang = math.atan2(ty - oy, tx - ox)
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy, dx
        dist_total = max(240.0, math.hypot(tx - ox, ty - oy))
        speed = max(1650.0, dist_total / 0.30)
        sc = max(0.8, scale)

        sparks = [
            {
                "vx": random.uniform(-420, 420) * min(2.2, sc),
                "vy": random.uniform(-420, 420) * min(2.2, sc),
                "sz": int(random.choice([5, 7, 10]) * min(2.5, sc)),
                "col": random.choice(["#FFFFFF", "#FFE066", "#FFB800"]),
            }
            for _ in range(min(55, int(26 * sc)))
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            if t <= 0.45:
                dist = t * speed
                cx = ox + dx * dist
                cy = oy + dy * dist
                fade = max(0.0, 1.0 - t / 0.45)
                half = 135 * sc * (0.7 + 0.5 * (t / 0.45))
                tip_len = 58 * sc
                aura_pad = 18 * sc
                p1 = (cx - px * half, cy - py * half)
                p2 = (cx + dx * tip_len, cy + dy * tip_len)
                p3 = (cx + px * half, cy + py * half)
                p4 = (cx + dx * (16 * sc), cy + dy * (16 * sc))
                c.create_polygon(
                    p1[0] - dx * aura_pad, p1[1] - dy * aura_pad,
                    p2[0] + dx * aura_pad, p2[1] + dy * aura_pad,
                    p3[0] - dx * aura_pad, p3[1] - dy * aura_pad,
                    p4[0] - dx * (12 * sc), p4[1] - dy * (12 * sc),
                    fill="#FF9900" if fade > 0.35 else "#995C00",
                    outline="",
                )
                c.create_polygon(p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], p4[0], p4[1], fill="#FFF9D6", outline="")

            impact_t = min(0.28, dist_total / speed)
            if impact_t <= t <= impact_t + 0.38:
                it = t - impact_t
                ifade = max(0.0, 1.0 - it / 0.38)
                if it < 0.14:
                    r = (45 + it * 900) * min(2.4, sc)
                    c.create_oval(tx - r, ty - r, tx + r, ty + r, outline="#FFD23F", width=max(4, int(6 * sc)))
                for sp in sparks:
                    sx = tx + sp["vx"] * it
                    sy = ty + sp["vy"] * it
                    sz = max(2, int(sp["sz"] * ifade))
                    c.create_rectangle(sx - sz, sy - sz, sx + sz, sy + sz, fill=sp["col"], outline="")

        self._add_effect({"start": time.perf_counter(), "duration": 0.68, "draw": draw})

    # ------------------------------------------------------------------
    # 2. 雙擊：澀谷蝶泳衝鋒氣浪＋碎石衝擊特效 (Scales with Mahoraga's growth_scale!)
    # ------------------------------------------------------------------
    def play_swim_burst(self, x: int, y: int, scale: float = 1.0) -> None:
        lx, ly = self._to_local(x, y)
        sc = max(0.8, scale)
        debris = [
            {
                "vx": random.uniform(-340, 340) * min(2.2, sc),
                "vy": random.uniform(-320, 80) * min(2.2, sc),
                "sz": int(random.choice([6, 9, 13, 16]) * min(2.4, sc)),
                "col": random.choice(["#FFFFFF", "#D9E6F2", "#4A4E59", "#24272E", "#FFE066"]),
            }
            for _ in range(min(48, int(24 * sc)))
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            fade = max(0.0, 1.0 - t / 0.45)
            if t < 0.22:
                r = (35 + t * 540) * min(2.4, sc)
                c.create_oval(
                    lx - r, ly - r * 0.65, lx + r, ly + r * 0.65,
                    outline="#E6F7FF", width=max(2, int(8 * sc * (1 - t / 0.22))),
                )
            for b in debris:
                bx = lx + b["vx"] * t
                by = ly + b["vy"] * t + 420 * t * t
                sz = max(2, int(b["sz"] * fade))
                c.create_rectangle(bx - sz, by - sz, bx + sz, by + sz, fill=b["col"], outline="")

        self._add_effect({"start": time.perf_counter(), "duration": 0.45, "draw": draw})

    # ------------------------------------------------------------------
    # 3. 死亡動畫：本體消散，只剩金色法輪掉落並滾落在地上消失！
    # ------------------------------------------------------------------
    def play_death_wheel_roll(self, ox: int, oy: int, on_complete: Callable[[], None]) -> None:
        lx, ly = self._to_local(ox, oy)
        roll_dir = random.choice([-1, 1])
        floor_y = min(self.sh - 56, ly + 72)

        ash = [
            {
                "vx": random.uniform(-280, 280),
                "vy": random.uniform(-340, -60),
                "sz": random.choice([5, 8, 12]),
                "col": random.choice(["#FFFFFF", "#FFE066", "#D9D9D9", "#808080"]),
            }
            for _ in range(48)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas

            # Phase 1: Golden-white vaporization flash & rising ash (0.0 - 0.8s)
            if t < 0.85:
                fade = 1.0 - t / 0.85
                if t < 0.25:
                    r = 40 + t * 900
                    c.create_oval(lx - r, ly - r, lx + r, ly + r, outline="#FFF8CC", width=max(2, int(14 * (1 - t / 0.25))))
                for a in ash:
                    ax = lx + a["vx"] * t
                    ay = ly + a["vy"] * t
                    sz = max(2, int(a["sz"] * fade))
                    c.create_rectangle(ax - sz, ay - sz, ax + sz, ay + sz, fill=a["col"], outline="")

            # Phase 2: Golden Dharma Wheel falls, bounces, rolls along the ground, slows down, and vanishes!
            if t < 2.55:
                # Decelerating horizontal roll distance: v0*t - 0.5*a*t^2
                roll_t = min(t, 2.30)
                wx = lx + roll_dir * (210.0 * roll_t - 42.0 * roll_t * roll_t)
                if t < 0.42:
                    # Falling from head height to ground
                    wy = (ly - 70) + (floor_y - (ly - 70)) * ((t / 0.42) ** 2)
                else:
                    # Bouncing gently on the floor as it rolls
                    bt = t - 0.42
                    bounce = abs(math.sin(bt * 9.5)) * 34.0 * math.exp(-bt * 2.1)
                    wy = floor_y - bounce

                # Spin angle matches roll distance!
                angle = (roll_dir * (210.0 * roll_t - 42.0 * roll_t * roll_t)) * 1.4
                idx = int((angle % 360) // 15) % 24

                # Blink/fade out during the last 0.45s before vanishing
                if t < 2.10 or int(t * 24) % 2 == 0:
                    c.create_image(wx, wy, image=self._death_wheels[idx], anchor="center")

                if t < 1.35:
                    c.create_text(lx, ly - 105 - t * 18, text="魔虛羅・調伏消散", font=("Microsoft JhengHei UI", 16, "bold"), fill="#FFE066")

        self._add_effect({"start": time.perf_counter(), "duration": 2.65, "draw": draw, "on_done": on_complete})
