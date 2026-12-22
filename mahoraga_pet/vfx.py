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
        return x - self.vx, y - self.vy

    def _monitor_center_local(self, global_x: int, global_y: int) -> tuple[int, int]:
        """Return canvas-local (cx, cy) of the monitor containing (global_x, global_y)."""
        try:
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

            class RECT(ctypes.Structure):
                _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

            class MONITORINFO(ctypes.Structure):
                _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", ctypes.c_ulong)]

            hm = ctypes.windll.user32.MonitorFromPoint(POINT(int(global_x), int(global_y)), 2)
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if ctypes.windll.user32.GetMonitorInfoW(hm, ctypes.byref(mi)):
                mcx = (mi.rcMonitor.left + mi.rcMonitor.right) // 2
                mcy = (mi.rcMonitor.top + mi.rcMonitor.bottom) // 2
                return self._to_local(mcx, mcy)
        except Exception:
            pass
        lx, ly = self._to_local(global_x, global_y)
        return max(320, min(self.sw - 320, lx)), self.sh // 2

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
    # 0. 出場動畫：十種影法術造物包圍＋影子中以木乃伊姿態由下至上浮現＋召喚詞
    #    召喚詞：布瑠部由良由良 → 八握劍 → 異戒神將 → 魔虛羅
    # ------------------------------------------------------------------
    def play_entrance(
        self,
        ox: int,
        oy: int,
        on_reveal: Callable[[], None],
        on_chant: Callable[[str], None] | None = None,
    ) -> None:
        """Anime Ten Shadows entrance: surrounded by shadow shikigami, rising bottom-to-top like a mummy."""
        mcx, mcy = self._monitor_center_local(ox, oy)
        lx, ly = self._to_local(ox, oy)
        floor_y = ly + 95
        revealed = [False]
        triggered: set[str] = set()

        chants = [
            (0.10, "布 瑠 部 由 良 由 良", "#FFE066", "c1"),
            (0.85, "八  握  劍", "#FFFFFF", "c2"),
            (1.50, "異 戒 神 將", "#FFD23F", "c3"),
            (2.15, "魔  虛  羅", "#FFF6C4", "c4"),
        ]

        # Swirling Ten Shadows ink droplets
        ink_drops = [
            {
                "x_off": random.uniform(-165, 165),
                "spd": random.uniform(90, 260),
                "sz": random.choice([6, 10, 14, 18]),
                "col": random.choice(["#07050C", "#181024", "#281C38", "#FFD23F"]),
            }
            for _ in range(44)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            # 1. Expanding pitch-black Ten Shadows liquid pool at Mahoraga's exact feet
            pool_p = min(1.0, t / 0.45)
            fade = max(0.0, 1.0 - max(0.0, t - 2.75) / 0.65)
            rx = int(195 * pool_p * (0.35 + 0.65 * fade))
            ry = int(46 * pool_p * (0.35 + 0.65 * fade))
            if rx > 12:
                c.create_oval(lx - rx, floor_y - ry, lx + rx, floor_y + ry, fill="#08060D", outline="#2E1F42", width=4)
                c.create_oval(lx - int(rx * 0.72), floor_y - int(ry * 0.72), lx + int(rx * 0.72), floor_y + int(ry * 0.72), fill="#140D20", outline="")

            # 2. Surrounding Ten Shadows constructs (flanking Shadow Toads + Shadow Serpent tendrils + Winged Nue!)
            if 0.20 <= t <= 2.95:
                s_rise = min(1.0, (t - 0.20) / 0.55) * fade
                if s_rise > 0.08:
                    # Left & Right flanking Shadow Toad / Shikigami silhouettes with eerie glowing white eyes
                    for side in (-1, 1):
                        sx = lx + side * int(135 * pool_p)
                        sy = floor_y - int(48 * s_rise)
                        c.create_oval(sx - 44, sy - 34, sx + 44, sy + 42, fill="#0A0712", outline="#2A1D3D", width=3)
                        # Glowing white shikigami eyes
                        c.create_rectangle(sx - 16, sy - 12, sx - 6, sy - 4, fill="#FFFCE6", outline="")
                        c.create_rectangle(sx + 6, sy - 12, sx + 16, sy - 4, fill="#FFFCE6", outline="")
                        # Rising shadow serpent/tendril arcs curving inward around Mahoraga
                        tx1, ty1 = sx + side * 24, floor_y
                        tx2, ty2 = sx + side * 52, floor_y - int(145 * s_rise)
                        tx3, ty3 = lx + side * 62, floor_y - int(190 * s_rise)
                        c.create_line(tx1, ty1, tx2, ty2, tx3, ty3, fill="#0B0814", width=16, smooth=True)
                        c.create_line(tx1, ty1, tx2, ty2, tx3, ty3, fill="#2A1E3D", width=6, smooth=True)

                    # Winged Shadow Nue silhouette hovering behind upper circle
                    ny = floor_y - int(225 * s_rise)
                    c.create_polygon(
                        lx, ny + 18,
                        lx - 135, ny - 36,
                        lx - 75, ny + 6,
                        lx, ny - 10,
                        lx + 75, ny + 6,
                        lx + 135, ny - 36,
                        fill="#0A0712", outline="#382852", width=2,
                    )

            # 3. Mahoraga rising BOTTOM-TO-TOP from shadows in rigid mummy-shroud posture! (0.45s -> 2.65s)
            if 0.45 <= t < 2.68:
                rp = min(1.0, (t - 0.45) / 1.95)
                body_h = int(195 * rp)
                top_y = floor_y - body_h
                bw = 44

                # Rigid pale-white mummy silhouette ascending straight out of the shadow pool
                if body_h > 10:
                    c.create_rectangle(lx - bw, top_y + 28, lx + bw, floor_y, fill="#E8E4DC", outline="#1A1524", width=3)
                    # Head & winged silhouette emerging at top
                    if body_h > 42:
                        c.create_oval(lx - 26, top_y, lx + 26, top_y + 44, fill="#F2EFE8", outline="#1A1524", width=3)
                        # Crossed mummy-like arms folded rigidly over chest
                        arm_y = top_y + 56
                        if arm_y + 30 < floor_y:
                            c.create_line(lx - 38, arm_y, lx + 38, arm_y + 26, fill="#D4CEC4", width=14)
                            c.create_line(lx + 38, arm_y, lx - 38, arm_y + 26, fill="#EAE6DE", width=14)
                    # Crisscrossing dark shadow bandages wrapping the ascending mummy body
                    for by_b in range(top_y + 34, floor_y - 6, 18):
                        c.create_line(lx - bw - 4, by_b, lx + bw + 4, by_b + 8, fill="#120B1F", width=4)
                        c.create_line(lx + bw + 4, by_b, lx - bw - 4, by_b + 8, fill="#241638", width=2)

                    # Golden Dharma Wheel rising behind the mummy head!
                    if rp > 0.35:
                        wy = top_y - 26
                        w_idx = int((t * 90) % 360 // 15) % 24
                        c.create_image(lx, wy, image=self._death_wheels[w_idx], anchor="center")

            # Rising ink droplets
            if t < 2.75:
                for w in ink_drops:
                    wx = lx + w["x_off"] * (0.45 + 0.55 * pool_p)
                    wy = floor_y - w["spd"] * ((t + abs(w["x_off"]) * 0.01) % 1.0)
                    sz = max(2, int(w["sz"] * fade))
                    c.create_rectangle(wx - sz, wy - sz, wx + sz, wy + sz, fill=w["col"], outline="")

            # 4. Canonical Summoning Chants on Mahoraga's current monitor (same logic as Gojo/Sukuna!)
            if t <= 2.95:
                for idx, (ct0, text, col, cid) in enumerate(chants):
                    if t >= ct0:
                        if cid not in triggered:
                            triggered.add(cid)
                            if on_chant:
                                on_chant(text)
                        cy_ch = int(self.sh * 0.14) + idx * 54
                        cx_ch = mcx + ((-170 if idx % 2 == 0 else 170) if idx < 3 else 0)
                        c.create_rectangle(cx_ch - 185, cy_ch - 22, cx_ch + 185, cy_ch + 22, fill="#0D0A14", outline=col, width=3)
                        c.create_text(cx_ch, cy_ch, text=f"『 {text} 』", font=("Microsoft JhengHei UI", 21, "bold"), fill=col)

            # 5. Climax burst: shadow wrappings shatter -> reveal full Mahoraga right at (lx, ly)!
            if t >= 2.65 and not revealed[0]:
                revealed[0] = True
                on_reveal()

            if 2.65 <= t <= 3.25:
                rt = (t - 2.65) / 0.60
                rad = 45 + rt * 520
                c.create_oval(lx - rad, ly - rad, lx + rad, ly + rad, outline="#FFE066", width=max(2, int(14 * (1 - rt))))
                c.create_oval(lx - rad * 0.65, ly - rad * 0.65, lx + rad * 0.65, ly + rad * 0.65, outline="#FFFFFF", width=max(2, int(8 * (1 - rt))))

        self._add_effect({"start": time.perf_counter(), "duration": 3.35, "draw": draw})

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
    # 2. 雙擊：蓄力聚能 → 澀谷蝶泳高速衝鋒氣浪＋碎石衝擊特效 (Scales with Mahoraga's growth_scale!)
    # ------------------------------------------------------------------
    def play_swim_charge(self, x: int, y: int, scale: float = 1.0, duration: float = 0.36) -> None:
        """Contracting golden-cyan energy gather & ground tremor before high-speed dash."""
        lx, ly = self._to_local(x, y)
        sc = max(0.8, min(2.4, scale))
        rays = [
            {
                "ang": (i / 14.0) * math.tau + random.uniform(-0.12, 0.12),
                "dist": random.uniform(95, 165) * sc,
                "col": random.choice(["#66F2FF", "#FFE066", "#FFFFFF"]),
            }
            for i in range(14)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            p = min(1.0, t / duration)
            inv = 1.0 - p
            # Contracting charge ring
            r_outer = (18 + 115 * inv) * sc
            c.create_oval(
                lx - r_outer, ly - r_outer * 0.72, lx + r_outer, ly + r_outer * 0.72,
                outline="#66F2FF" if int(t * 30) % 2 == 0 else "#FFE066",
                width=max(2, int(5 * sc * (0.4 + p * 0.8))),
            )
            # Inward energy streaks
            for ry in rays:
                d_start = ry["dist"] * inv + 16 * sc
                d_end = max(10 * sc, d_start - 36 * sc)
                x1 = lx + math.cos(ry["ang"]) * d_start
                y1 = ly + math.sin(ry["ang"]) * d_start * 0.75
                x2 = lx + math.cos(ry["ang"]) * d_end
                y2 = ly + math.sin(ry["ang"]) * d_end * 0.75
                c.create_line(x1, y1, x2, y2, fill=ry["col"], width=max(2, int(3 * sc)))

        self._add_effect({"start": time.perf_counter(), "duration": duration, "draw": draw})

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

    # ------------------------------------------------------------------
    # 4. 670% 被動技能：滅世怒吼（全螢幕金紅音爆衝擊波＋閃電＋無差別抹除全場！）
    # ------------------------------------------------------------------
    def play_apocalypse_roar(self, ox: int, oy: int, on_impact: Callable[[], None] | None = None) -> None:
        lx, ly = self._to_local(ox, oy)
        mcx, mcy = self._monitor_center_local(ox, oy)
        max_r = max(self.sw, self.sh) * 1.35

        rays = [
            {
                "ang": (i / 36.0) * math.tau + random.uniform(-0.04, 0.04),
                "w": random.choice([3, 5, 8]),
                "col": random.choice(["#FFF8CC", "#FFD23F", "#FF3B30", "#FFFFFF"]),
            }
            for i in range(36)
        ]
        bolts = []
        for _ in range(16):
            ang = random.uniform(0, math.tau)
            pts = [lx, ly]
            dist = 0.0
            for _seg in range(8):
                dist += random.uniform(90, 210)
                j = random.uniform(-0.28, 0.28)
                pts.extend([lx + math.cos(ang + j) * dist, ly + math.sin(ang + j) * dist])
            bolts.append({"pts": pts, "t0": random.uniform(0.18, 1.55)})

        impact_fired = [False]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            shake_x = random.randint(-20, 20) if (0.20 <= t <= 2.10) else 0
            shake_y = random.randint(-20, 20) if (0.20 <= t <= 2.10) else 0

            # Trigger indiscriminate erase-all at sonic-boom peak!
            if t >= 0.62 and not impact_fired[0]:
                impact_fired[0] = True
                if on_impact:
                    on_impact()

            # Stage 1: Inhale compression ring (0.00 - 0.24s)
            if t < 0.28:
                inv = max(0.0, 1.0 - t / 0.28)
                rr = 40 + inv * 320
                c.create_oval(lx - rr, ly - rr, lx + rr, ly + rr, outline="#FFE066", width=8)
                c.create_oval(lx - rr * 0.6, ly - rr * 0.6, lx + rr * 0.6, ly + rr * 0.6, outline="#FF2E52", width=5)

            # Stage 2: Cataclysmic multi-ring sonic boom across ALL monitors (0.20 - 2.60s)
            if t >= 0.20:
                rt = t - 0.20
                fade = max(0.0, 1.0 - rt / 2.40)

                # Pulsing crimson-gold border across entire virtual screen
                if rt < 1.95:
                    bcol = "#FFF8CC" if (rt < 0.14 or int(rt * 22) % 3 == 0) else ("#FFD23F" if int(rt * 22) % 2 == 0 else "#FF1E42")
                    c.create_rectangle(0, 0, self.sw, self.sh, outline=bcol, width=max(4, int(34 * fade)))

                # Radial sonic speed-lines blasting outward from Mahoraga
                if rt < 1.85:
                    for ry in rays:
                        r0 = 90 + (rt * 1400) % (max_r * 0.65)
                        r1 = r0 + 260 * fade
                        c.create_line(
                            lx + math.cos(ry["ang"]) * r0 + shake_x,
                            ly + math.sin(ry["ang"]) * r0 + shake_y,
                            lx + math.cos(ry["ang"]) * r1 + shake_x,
                            ly + math.sin(ry["ang"]) * r1 + shake_y,
                            fill=ry["col"], width=max(1, int(ry["w"] * fade)),
                        )

                # 6 massive concentric sonic-boom shockwave rings sweeping every screen!
                for ri in range(6):
                    st = rt - ri * 0.16
                    if 0.0 < st < 1.55:
                        rad = st * max_r * 1.15
                        col = ("#FFFFFF", "#FFE066", "#FF3B30", "#FFD23F", "#FF1E42", "#FFF8CC")[ri]
                        rw = max(2, int(26 * (1.0 - st / 1.55)))
                        c.create_oval(
                            lx - rad + shake_x, ly - rad + shake_y,
                            lx + rad + shake_x, ly + rad + shake_y,
                            outline=col, width=rw,
                        )

                # Jagged divine-crimson lightning arcs
                for b in bolts:
                    bt = t - b["t0"]
                    if 0.0 <= bt <= 0.28:
                        c.create_line(*b["pts"], fill="#1A0404", width=11)
                        c.create_line(*b["pts"], fill="#FFD23F", width=5)
                        if bt < 0.10:
                            c.create_line(*b["pts"], fill="#FFFFFF", width=2)

                # Apocalyptic banner on Mahoraga's monitor
                if rt < 2.15:
                    bx, by = mcx + shake_x, int(self.sh * 0.20) + shake_y
                    c.create_rectangle(bx - 430, by - 58, bx + 430, by + 58, fill="#160303", outline="#FFD23F", width=5)
                    c.create_rectangle(bx - 420, by - 48, bx + 420, by + 48, fill="", outline="#FF1E42", width=2)
                    c.create_text(bx, by - 22, text="6 7 0 %   完  全  適  應  ・  無  差  別  抹  除", font=("Microsoft JhengHei UI", 16, "bold"), fill="#FFD23F")
                    c.create_text(bx + 4, by + 19, text="魔 虛 羅 ・ 滅 世 怒 吼", font=("Microsoft JhengHei UI", 38, "bold"), fill="#3D0404")
                    c.create_text(bx, by + 16, text="魔 虛 羅 ・ 滅 世 怒 吼", font=("Microsoft JhengHei UI", 38, "bold"), fill="#FFF8CC")

        self._add_effect({"start": time.perf_counter(), "duration": 2.65, "draw": draw})
