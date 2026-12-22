"""Fullscreen click-through pixel-styled anime VFX overlay for 解, 捌, 伏魔御廚子 & 竈開."""

from __future__ import annotations

import ctypes
import math
import random
import time
import tkinter as tk
from typing import Callable

from PIL import ImageTk

from arena import get_virtual_screen
from sprites import CHROMA_KEY_HEX, load_finger_image, load_shrine_image


def _make_clickthrough(window: tk.Toplevel) -> None:
    """Make a Tkinter Toplevel completely click-through on Windows without hiding it."""
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = window.winfo_id()
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        WS_EX_TRANSPARENT = 0x00000020
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_NOACTIVATE = 0x08000000
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
        )
        SWP_NOMOVE = 0x0002
        SWP_NOSIZE = 0x0001
        SWP_NOZORDER = 0x0004
        SWP_NOACTIVATE = 0x0010
        SWP_FRAMECHANGED = 0x0020
        ctypes.windll.user32.SetWindowPos(
            hwnd, 0, 0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED,
        )
    except Exception:
        pass


class VFXOverlay:
    """Manages fullscreen animated pixel-art VFX for Sukuna's techniques."""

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

        # Massive pixel-art Malevolent Shrine (sized to primary monitor)
        shrine_w = min(680, int(self.pw * 0.45))
        shrine_h = int(shrine_w * 0.88)
        shrine_pil = load_shrine_image(shrine_w, shrine_h)
        self._shrine_photo = ImageTk.PhotoImage(shrine_pil)
        self._finger_photo = ImageTk.PhotoImage(load_finger_image(68))

        self._active_effects: list[dict] = []
        self._running = False
        self._visible = False
        self._tick_job: str | None = None

        # Live aiming reticle state ("指哪打哪")
        self._aim_state: dict | None = None

    def set_aim_reticle(self, mode: str | None, ox: int = 0, oy: int = 0, mx: int = 0, my: int = 0) -> None:
        """Show/update or clear the live crimson pixel targeting reticle."""
        if mode is None:
            self._aim_state = None
            if not self._active_effects:
                self._hide_if_idle()
            return
        self._aim_state = {"mode": mode, "ox": ox, "oy": oy, "mx": mx, "my": my}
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

    def _add_effect(self, eff: dict) -> None:
        """Append effect FIRST, then show overlay and start 60 FPS loop."""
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
        if not self._active_effects and self._aim_state is None and self._visible:
            self.canvas.delete("all")
            self.win.withdraw()
            self._visible = False
            self._running = False

    def _draw_aim_reticle(self, now: float) -> None:
        st = self._aim_state
        if not st:
            return
        c = self.canvas
        ox, oy, mx, my = st["ox"], st["oy"], st["mx"], st["my"]
        pulse = int(math.sin(now * 14.0) * 6)

        if st["mode"] == "dismantle":
            # Dashed trajectory line from Sukuna to cursor
            c.create_line(ox, oy, mx, my, fill="#8F0B24", width=3, dash=(10, 8))
            c.create_line(ox, oy, mx, my, fill="#FF2E52", width=1, dash=(10, 8))
            # Sharp crimson pixel crosshair at cursor
            r = 26 + pulse // 2
            c.create_oval(mx - r, my - r, mx + r, my + r, outline="#FF1E42", width=3)
            c.create_line(mx - r - 12, my, mx - 8, my, fill="#FFFFFF", width=3)
            c.create_line(mx + 8, my, mx + r + 12, my, fill="#FFFFFF", width=3)
            c.create_line(mx, my - r - 12, mx, my - 8, fill="#FFFFFF", width=3)
            c.create_line(mx, my + 8, mx, my + r + 12, fill="#FFFFFF", width=3)
            c.create_text(mx, my - r - 22, text="【解】點擊斬擊", font=("Microsoft JhengHei UI", 12, "bold"), fill="#FF2E52")
        elif st["mode"] == "cleave":
            # Pulsing Cleave spiderweb lock-on box around cursor
            r = 56 + pulse
            c.create_rectangle(mx - r, my - r, mx + r, my + r, outline="#FF1E42", width=3, dash=(8, 6))
            c.create_line(mx - r, my - r, mx + r, my + r, fill="#B80D2B", width=2)
            c.create_line(mx + r, my - r, mx - r, my + r, fill="#B80D2B", width=2)
            # Corner brackets
            for sx in (-1, 1):
                for sy in (-1, 1):
                    bx, by = mx + sx * (r + 6), my + sy * (r + 6)
                    c.create_line(bx, by, bx - sx * 16, by, fill="#FFFFFF", width=3)
                    c.create_line(bx, by, bx, by - sy * 16, fill="#FFFFFF", width=3)
            c.create_text(mx, my - r - 22, text="【捌】點擊鎖定斬碎", font=("Microsoft JhengHei UI", 12, "bold"), fill="#FF1E42")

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

        if self._aim_state is not None:
            try:
                self._draw_aim_reticle(now)
            except Exception:
                pass

        self._active_effects = alive
        if alive or self._aim_state is not None:
            self._tick_job = self.root.after(16, self._loop)
        else:
            self._tick_job = None
            self._hide_if_idle()

    # ------------------------------------------------------------------
    # 1. 單擊：解 (Dismantle) — Aimed pixel-art razor slashes flying to (target_x, target_y)
    # ------------------------------------------------------------------
    def _to_local(self, x: int, y: int) -> tuple[int, int]:
        return x - self.vx, y - self.vy

    def _monitor_center_local(self, global_x: int, global_y: int) -> tuple[int, int]:
        """Return the canvas-local (cx, cy) of the monitor containing (global_x, global_y)."""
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

    def play_dismantle(self, origin_x: int, origin_y: int, target_x: int | None = None, target_y: int | None = None) -> None:
        origin_x, origin_y = self._to_local(origin_x, origin_y)
        if target_x is None or target_y is None:
            direction = -1 if origin_x > self.sw * 0.55 else 1
            target_x = origin_x + direction * 420
            target_y = origin_y + random.randint(-80, 80)
        else:
            target_x, target_y = self._to_local(target_x, target_y)

        dx_t = target_x - origin_x
        dy_t = target_y - origin_y
        dist_to_target = max(80.0, math.hypot(dx_t, dy_t))
        base_angle = math.atan2(dy_t, dx_t)
        impact_t = min(0.22, dist_to_target / 2400.0)

        slashes = [
            {
                "delay": i * 0.035,
                "angle": base_angle + random.uniform(-0.14, 0.14),
                "speed": max(1900.0, dist_to_target / max(0.08, impact_t)),
                "length": random.uniform(220, 360),
                "offset_perp": random.uniform(-38, 38),
            }
            for i in range(5)
        ]

        sparks = [
            {
                "x": target_x + random.uniform(-30, 30),
                "y": target_y + random.uniform(-30, 30),
                "vx": random.uniform(-520, 520),
                "vy": random.uniform(-520, 520),
                "size": random.choice([4, 6, 8, 10]),
                "color": random.choice(["#FFFFFF", "#FF2247", "#FF8FA3", "#1A050A"]),
            }
            for _ in range(30)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            if t < 0.65:
                rise = t * 44
                kx, ky = target_x, target_y - 70 - rise
                c.create_text(kx + 4, ky + 4, text="解", font=("Microsoft JhengHei UI", 42, "bold"), fill="#140206")
                c.create_text(kx, ky, text="解", font=("Microsoft JhengHei UI", 42, "bold"), fill="#FF2247")

            for sl in slashes:
                st = t - sl["delay"]
                if st < 0 or st > 0.45:
                    continue
                dist = st * sl["speed"]
                dx, dy = math.cos(sl["angle"]), math.sin(sl["angle"])
                px, py = -dy, dx

                cx = origin_x + dx * dist + px * sl["offset_perp"]
                cy = origin_y + dy * dist + py * sl["offset_perp"]
                half = sl["length"] * 0.5
                fade = max(0.0, 1.0 - st / 0.45)

                p1 = (cx - px * half, cy - py * half)
                p2 = (cx + dx * (38 * fade), cy + dy * (38 * fade))
                p3 = (cx + px * half, cy + py * half)
                p4 = (cx - dx * (20 * fade), cy - dy * (20 * fade))

                c.create_polygon(
                    p1[0] - dx * 16, p1[1] - dy * 16,
                    p2[0] + dx * 16, p2[1] + dy * 16,
                    p3[0] - dx * 16, p3[1] - dy * 16,
                    p4[0] - dx * 26, p4[1] - dy * 26,
                    fill="#1E0309" if fade < 0.35 else "#D90F35",
                    outline="",
                )
                c.create_polygon(
                    p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], p4[0], p4[1],
                    fill="#FFF5F7" if fade > 0.30 else "#FF6B85",
                    outline="",
                )
                tail_x = origin_x + dx * max(0, dist - 280) + px * sl["offset_perp"]
                tail_y = origin_y + dy * max(0, dist - 280) + py * sl["offset_perp"]
                c.create_line(tail_x, tail_y, cx, cy, fill="#FF2E52", width=max(2, int(5 * fade)))

            # Impact X-slash & pixel spark burst right at target_x, target_y!
            if impact_t <= t <= impact_t + 0.46:
                it = t - impact_t
                ifade = max(0.0, 1.0 - it / 0.46)
                if it < 0.28:
                    r = 140 * min(1.0, it / 0.06)
                    for ang in (base_angle + 0.65, base_angle - 0.65):
                        adx, ady = math.cos(ang) * r, math.sin(ang) * r
                        c.create_line(target_x - adx, target_y - ady, target_x + adx, target_y + ady, fill="#140206", width=14)
                        c.create_line(target_x - adx, target_y - ady, target_x + adx, target_y + ady, fill="#FF1E42", width=8)
                        c.create_line(target_x - adx, target_y - ady, target_x + adx, target_y + ady, fill="#FFFFFF", width=3)
                for sp in sparks:
                    sx = sp["x"] + sp["vx"] * it
                    sy = sp["y"] + sp["vy"] * it
                    sz = max(2, int(sp["size"] * ifade))
                    c.create_rectangle(sx - sz, sy - sz, sx + sz, sy + sz, fill=sp["color"], outline="")

        self._add_effect({"start": time.perf_counter(), "duration": 0.72, "draw": draw})

    # ------------------------------------------------------------------
    # 2. 雙擊：捌 (Cleave) — Intersecting pixel spiderweb grid right on (target_x, target_y)
    # ------------------------------------------------------------------
    def play_cleave(self, origin_x: int, origin_y: int, target_x: int | None = None, target_y: int | None = None) -> None:
        origin_x, origin_y = self._to_local(origin_x, origin_y)
        if target_x is None or target_y is None:
            tx = int(origin_x + (self.sw * 0.5 - origin_x) * 0.45)
            ty = int(origin_y + (self.sh * 0.5 - origin_y) * 0.35)
        else:
            tx, ty = self._to_local(target_x, target_y)
        tx = max(120, min(self.sw - 120, tx))
        ty = max(120, min(self.sh - 120, ty))

        lines = []
        radius = 270
        base_rot = random.uniform(-0.35, 0.35)
        for grid_set in (0, 1):
            ang = base_rot + grid_set * (math.pi / 2 + random.uniform(-0.18, 0.18))
            dx, dy = math.cos(ang), math.sin(ang)
            px, py = -dy, dx
            for k in range(-3, 4):
                off = k * 58 + random.uniform(-10, 10)
                half_len = radius * random.uniform(0.85, 1.15)
                lines.append(
                    {
                        "x1": tx + px * off - dx * half_len,
                        "y1": ty + py * off - dy * half_len,
                        "x2": tx + px * off + dx * half_len,
                        "y2": ty + py * off + dy * half_len,
                        "delay": random.uniform(0.0, 0.15),
                    }
                )
        for ang in (base_rot + 0.78, base_rot - 0.78):
            dx, dy = math.cos(ang), math.sin(ang)
            lines.append(
                {
                    "x1": tx - dx * 340, "y1": ty - dy * 340,
                    "x2": tx + dx * 340, "y2": ty + dy * 340,
                    "delay": 0.18,
                    "heavy": True,
                }
            )

        shards = [
            {
                "x": tx + random.uniform(-160, 160),
                "y": ty + random.uniform(-160, 160),
                "vx": random.uniform(-420, 420),
                "vy": random.uniform(-420, 420),
                "size": random.choice([6, 8, 12, 16]),
                "color": random.choice(["#FF1E42", "#1A050A", "#FFFFFF", "#B80F2E"]),
            }
            for _ in range(42)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            if t < 0.90:
                kx, ky = tx, ty - 265 - t * 24
                c.create_text(kx + 4, ky + 4, text="捌", font=("Microsoft JhengHei UI", 48, "bold"), fill="#140308")
                c.create_text(kx, ky, text="捌", font=("Microsoft JhengHei UI", 48, "bold"), fill="#FF1E42")

            for ln in lines:
                lt = t - ln["delay"]
                if lt < 0 or lt > 0.75:
                    continue
                prog = min(1.0, lt / 0.07)
                x2 = ln["x1"] + (ln["x2"] - ln["x1"]) * prog
                y2 = ln["y1"] + (ln["y2"] - ln["y1"]) * prog
                fade = max(0.0, 1.0 - max(0.0, lt - 0.35) / 0.40)
                w_outer = (16 if ln.get("heavy") else 9) * fade
                w_inner = (6 if ln.get("heavy") else 3) * fade

                if w_outer >= 1:
                    c.create_line(ln["x1"], ln["y1"], x2, y2, fill="#140206", width=int(w_outer) + 6)
                    c.create_line(ln["x1"], ln["y1"], x2, y2, fill="#E61238", width=max(1, int(w_outer)))
                if w_inner >= 1 and lt < 0.34:
                    c.create_line(ln["x1"], ln["y1"], x2, y2, fill="#FFF5F7", width=max(1, int(w_inner)))

            if 0.25 <= t <= 0.92:
                st = t - 0.25
                if st < 0.12:
                    r = 65 + st * 2000
                    c.create_oval(tx - r, ty - r, tx + r, ty + r, outline="#FF2E52", width=8)
                for sh in shards:
                    sx = sh["x"] + sh["vx"] * st
                    sy = sh["y"] + sh["vy"] * st + 280 * st * st
                    sz = max(2, int(sh["size"] * max(0.0, 1.0 - st / 0.67)))
                    if sz > 2:
                        c.create_rectangle(sx - sz, sy - sz, sx + sz, sy + sz, fill=sh["color"], outline="")

        self._add_effect({"start": time.perf_counter(), "duration": 0.98, "draw": draw})

    # ------------------------------------------------------------------
    # 3. 長按：領域展開「伏魔御廚子」 (Hold to sustain!) → 放開收尾「竈・開」
    # ------------------------------------------------------------------
    def play_domain_and_fuga(
        self,
        origin_x: int,
        origin_y: int,
        on_phase: Callable[[str], None],
        on_complete: Callable[[], None],
        is_clash: bool = False,
        sukuna_wins_clash: bool = True,
        clash_center: tuple[int, int] | None = None,
    ) -> Callable[[bool], None]:
        """
        Holdable 5-Stage Cinematic Domain Expansion:
          - While held: Stage 1 (Barrier+Lightning) -> Stage 2 (Pixel Shrine rises)
                        -> Stage 3 (INFINITE dynamic 解/捌 slash storm & kanji stamps!)
          - On release(): Transitions smoothly into Stage 4 (「■・開【竈】」 fire spiral + arrow)
                        -> Stage 5 (Colossal pixel thermobaric fire pillar + embers + clean exit).
        Returns a release() callback to trigger the 竈・開 finale.
        """
        origin_x, origin_y = self._to_local(origin_x, origin_y)
        if clash_center is not None:
            cx_screen, cy_screen = self._to_local(*clash_center)
            cy_screen = max(int(self.sh * 0.34), min(int(self.sh * 0.62), cy_screen))
        else:
            cx_screen = max(340, min(self.sw - 340, origin_x))
            cy_screen = self.sh // 2

        shrine_x = cx_screen
        shrine_target_y = min(int(self.sh * 0.64), cy_screen + 40)

        bolts = []
        for _ in range(14):
            ang = random.uniform(0, math.tau)
            pts = [origin_x, origin_y]
            dist = 0.0
            for _seg in range(7):
                dist += random.uniform(60, 140)
                jitter = random.uniform(-0.28, 0.28)
                pts.extend([origin_x + math.cos(ang + jitter) * dist, origin_y + math.sin(ang + jitter) * dist])
            bolts.append({"pts": pts, "t0": random.uniform(0.05, 0.75)})

        shrine_particles = [
            {
                "x": random.uniform(80, self.sw - 80),
                "y": random.uniform(self.sh * 0.55, self.sh),
                "vy": random.uniform(-160, -65),
                "sz": random.choice([6, 8, 10, 14]),
                "col": random.choice(["#FF1E42", "#990B24", "#FF7088", "#2B040C"]),
            }
            for _ in range(55)
        ]

        # Dynamic live lists for infinite slash storm while holding!
        live_slashes: list[dict] = []
        live_kanji: list[dict] = []
        last_spawn_t = [1.95]
        last_kanji_t = [2.0]

        fuga_orbs = [
            {
                "ang": random.uniform(0, math.tau),
                "r0": random.uniform(180, 520),
                "spin": random.uniform(3.2, 6.0) * random.choice([-1, 1]),
                "sz": random.choice([6, 8, 12, 16]),
                "col": random.choice(["#FFF6C4", "#FFD036", "#FF7B14", "#FF3B0A"]),
            }
            for _ in range(65)
        ]

        flame_strips = [
            {
                "x_off": (i - 18) * (self.sw * 0.015),
                "phase": random.uniform(0, math.tau),
                "speed": random.uniform(12, 22),
                "w": random.randint(18, 44),
            }
            for i in range(37)
        ]
        embers = [
            {
                "angle": random.uniform(0, math.tau),
                "speed": random.uniform(180, 1100),
                "sz": random.choice([5, 8, 12, 16]),
                "col": random.choice(["#FFFAD6", "#FFD23F", "#FF7F11", "#FF2E00", "#2A0A04"]),
                "drift_y": random.uniform(-240, -60),
            }
            for _ in range(140)
        ]

        triggered_phases: set[str] = set()
        state: dict[str, object] = {"fuga_start": None, "shatter": False}  # None while holding!

        def emit_phase(name: str) -> None:
            if name not in triggered_phases:
                triggered_phases.add(name)
                on_phase(name)

        eff_start = time.perf_counter()

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            fuga_start = state["fuga_start"]
            shattered = bool(state["shatter"])
            in_fuga = isinstance(fuga_start, float) and t >= fuga_start and not shattered
            in_shatter = isinstance(fuga_start, float) and t >= fuga_start and shattered
            ft = (t - fuga_start) if isinstance(fuga_start, float) and t >= fuga_start else 0.0

            # Screen shake during impacts
            shake_x = 0
            shake_y = 0
            if (
                (0.95 <= t <= 1.85)
                or (t >= 2.05 and not in_fuga and int(t * 24) % 3 == 0)
                or (in_fuga and 1.35 <= ft <= 2.25)
            ):
                amp = 14 if (in_fuga and 1.35 <= ft <= 2.00) else (8 if t < 2.0 else 5)
                shake_x = random.randint(-amp, amp)
                shake_y = random.randint(-amp, amp)

            # Widescreen Cinema Letterbox Bars
            bar_h = 68
            if t < 0.30:
                bh = int(bar_h * (t / 0.30))
            elif in_fuga and ft > 3.25:
                bh = int(bar_h * max(0.0, (3.75 - ft) / 0.50))
            else:
                bh = bar_h

            # ---- STAGE 1: Cursed Barrier Expansion & Lightning (0.00 - 1.55s) ----
            if t < 1.55:
                emit_phase("domain")
                for ri in range(4):
                    rt = t - ri * 0.14
                    if 0.0 < rt < 1.15:
                        rad = rt * max(self.sw, self.sh) * 1.15
                        col = "#160207" if ri % 2 == 0 else "#E61238"
                        c.create_oval(
                            origin_x - rad, origin_y - rad,
                            origin_x + rad, origin_y + rad,
                            outline=col,
                            width=max(3, int(22 * (1.0 - rt / 1.15))),
                        )
                for b in bolts:
                    bt = t - b["t0"]
                    if 0.0 <= bt <= 0.32:
                        c.create_line(*b["pts"], fill="#1A0208", width=11)
                        c.create_line(*b["pts"], fill="#FF1E42", width=5)
                        if bt < 0.12:
                            c.create_line(*b["pts"], fill="#FFFFFF", width=2)

            # Center-overlapping Domain Clash: Shrine & Unlimited Void repeatedly overlap & flicker at center screen!
            clash_show = True
            if is_clash and not in_fuga and not in_shatter:
                # Opposite phase to Gojo's flicker so they clash & overlap back-and-forth in center!
                phase_wave = -math.sin(t * 16.0)
                bias = min(0.85, max(0.0, (t - 2.6) / 2.0)) * (1.0 if sukuna_wins_clash else -1.0)
                clash_show = (phase_wave + bias) >= -0.15

            # ---- STAGE 2 & 3: Malevolent Shrine + Infinite Slash Storm while held ----
            if t >= 0.90 and (not in_fuga or ft < 1.40) and not (in_shatter and ft > 0.40) and clash_show:
                if t >= 11.8 and not in_fuga and not in_shatter:
                    emit_phase("domain_loop")

                border_col = "#D90F35" if not in_fuga else "#FF6B14"
                if int(t * 14) % 2 == 1:
                    border_col = "#7A071C" if not in_fuga else "#C43B00"
                c.create_rectangle(0, 0, self.sw, self.sh, outline=border_col, width=28)

                rise = min(1.0, (t - 0.90) / 0.95)
                ease = 1.0 - (1.0 - rise) ** 3
                sy = shrine_target_y + int((1.0 - ease) * 340) + shake_y
                sx = shrine_x + shake_x

                moon_r = int(260 * ease + math.sin(t * 7.0) * 12)
                if moon_r > 20:
                    c.create_oval(sx - moon_r, sy - moon_r - 20, sx + moon_r, sy + moon_r - 20, fill="#3D040E", outline="#B80D2B", width=6)
                    inner_r = int(moon_r * 0.72)
                    c.create_oval(sx - inner_r, sy - inner_r - 20, sx + inner_r, sy + inner_r - 20, fill="#7A091D", outline="")

                if ease > 0.35:
                    for mi in range(-7, 8):
                        mx = sx + mi * 72 + int(math.sin(t * 4 + mi) * 12)
                        my = sy + 180 + int(math.cos(t * 5 + mi) * 8)
                        c.create_rectangle(mx - 46, my - 26, mx + 46, my + 26, fill="#220309", outline="#8F0B24", width=2)

                c.create_image(sx, sy, image=self._shrine_photo, anchor="center")

                for sp in shrine_particles:
                    py = (sp["y"] + sp["vy"] * (t - 0.90)) % self.sh
                    px = sp["x"] + math.sin(t * 4.0 + sp["sz"]) * 14
                    sz = sp["sz"]
                    col = sp["col"] if not in_fuga else "#FF8C1A"
                    c.create_rectangle(px, py, px + sz, py + sz, fill=col, outline="")

                if is_clash and not in_fuga and not in_shatter:
                    r_cl = 150 + int((t * 520) % 360)
                    c.create_oval(cx_screen - r_cl, cy_screen - r_cl, cx_screen + r_cl, cy_screen + r_cl, outline="#FF1E42", width=6)

            # Cut-In Banner for Domain Expansion (solo only; during clash Gojo's overlay draws the VS banner)
            if 0.15 <= t <= 2.15 and not is_clash:
                bx = cx_screen + shake_x
                by = int(self.sh * 0.17) + shake_y
                c.create_rectangle(bx - 390, by - 58, bx + 390, by + 58, fill="#120206", outline="#FF1E42", width=4)
                c.create_rectangle(bx - 382, by - 50, bx + 382, by + 50, fill="", outline="#6E071A", width=2)
                c.create_text(bx, by - 22, text="領  域  展  開", font=("Microsoft JhengHei UI", 18, "bold"), fill="#FF99AA")
                c.create_text(bx + 3, by + 18, text="伏 魔 御 廚 子", font=("Microsoft JhengHei UI", 38, "bold"), fill="#42040F")
                c.create_text(bx, by + 15, text="伏 魔 御 廚 子", font=("Microsoft JhengHei UI", 38, "bold"), fill="#FF1E42")

            # ---- STAGE 3: Continuous Infinite Slash Storm while held! ----
            if t >= 2.00 and not in_fuga and not in_shatter:
                emit_phase("storm")
                # Spawn fresh slashes dynamically across screen!
                while t - last_spawn_t[0] >= 0.022:
                    last_spawn_t[0] += 0.022
                    sx_p = random.uniform(40, self.sw - 40)
                    sy_p = random.uniform(60, self.sh - 60)
                    ang = random.uniform(0, math.pi)
                    ln = random.uniform(240, 760)
                    live_slashes.append(
                        {
                            "t0": t,
                            "x1": sx_p - math.cos(ang) * ln * 0.5,
                            "y1": sy_p - math.sin(ang) * ln * 0.5,
                            "x2": sx_p + math.cos(ang) * ln * 0.5,
                            "y2": sy_p + math.sin(ang) * ln * 0.5,
                            "w": random.uniform(5, 14),
                            "heavy": random.random() < 0.25,
                        }
                    )
                if t - last_kanji_t[0] >= 0.16:
                    last_kanji_t[0] = t
                    live_kanji.append(
                        {
                            "t0": t,
                            "x": random.uniform(120, self.sw - 120),
                            "y": random.uniform(140, self.sh - 140),
                            "char": random.choice(["解", "捌"]),
                            "size": random.randint(36, 62),
                        }
                    )

                # Prune expired & render active slashes
                live_slashes[:] = [sl for sl in live_slashes if t - sl["t0"] <= 0.30]
                for sl in live_slashes:
                    lt = t - sl["t0"]
                    fade = 1.0 - lt / 0.30
                    w = max(2, int(sl["w"] * fade))
                    c.create_line(sl["x1"] + shake_x, sl["y1"] + shake_y, sl["x2"] + shake_x, sl["y2"] + shake_y, fill="#140206", width=w + 7)
                    c.create_line(sl["x1"] + shake_x, sl["y1"] + shake_y, sl["x2"] + shake_x, sl["y2"] + shake_y, fill="#FF1A40" if sl["heavy"] else "#D90F35", width=w)
                    if lt < 0.11:
                        c.create_line(sl["x1"] + shake_x, sl["y1"] + shake_y, sl["x2"] + shake_x, sl["y2"] + shake_y, fill="#FFFFFF", width=max(2, int(w * 0.45)))

                live_kanji[:] = [ks for ks in live_kanji if t - ks["t0"] <= 0.36]
                for ks in live_kanji:
                    c.create_text(ks["x"] + 3, ks["y"] + 3, text=ks["char"], font=("Microsoft JhengHei UI", ks["size"], "bold"), fill="#140206")
                    c.create_text(ks["x"], ks["y"], text=ks["char"], font=("Microsoft JhengHei UI", ks["size"], "bold"), fill="#FF2E52")

                # Subtle hint at bottom bar while holding
                if state["fuga_start"] is None and t > 2.3:
                    c.create_text(
                        cx_screen, self.sh - 34,
                        text="【持續按住維持領域・放開左鍵施放「竈・開」收尾】",
                        font=("Microsoft JhengHei UI", 12, "bold"),
                        fill="#FF8A9E",
                    )

            # ---- STAGE 4: 「■・開 【竈】」 Fire Spiral & Arrow Launch (ft: 0.00 - 1.40s) ----
            if in_fuga and ft <= 1.40:
                emit_phase("fuga_charge")
                bx = cx_screen
                by = int(self.sh * 0.17)
                c.create_rectangle(bx - 270, by - 52, bx + 270, by + 52, fill="#1F0802", outline="#FF8811", width=4)
                c.create_text(bx, by - 20, text="■  ・  開", font=("Microsoft JhengHei UI", 18, "bold"), fill="#FFE17D")
                c.create_text(bx, by + 16, text="竈  【 F U G A 】", font=("Microsoft JhengHei UI", 32, "bold"), fill="#FF9E1B")

                if ft < 0.95:
                    ct = ft / 0.95
                    for orb in fuga_orbs:
                        r = orb["r0"] * (1.0 - ct * 0.88)
                        ang = orb["ang"] + orb["spin"] * ct
                        ox = origin_x + math.cos(ang) * r
                        oy = origin_y + math.sin(ang) * r
                        sz = orb["sz"]
                        c.create_rectangle(ox - sz, oy - sz, ox + sz, oy + sz, fill=orb["col"], outline="")
                    core_r = int(14 + ct * 42)
                    c.create_oval(origin_x - core_r - 12, origin_y - core_r - 12, origin_x + core_r + 12, origin_y + core_r + 12, outline="#FF4D00", width=6)
                    c.create_oval(origin_x - core_r, origin_y - core_r, origin_x + core_r, origin_y + core_r, fill="#FFE680", outline="#FF8C00", width=4)
                else:
                    emit_phase("fuga_shoot")
                    prog = min(1.0, (ft - 0.95) / 0.45)
                    ax = origin_x + (cx_screen - origin_x) * prog
                    ay = origin_y + (cy_screen - origin_y) * prog
                    tx = origin_x + (cx_screen - origin_x) * max(0.0, prog - 0.42)
                    ty = origin_y + (cy_screen - origin_y) * max(0.0, prog - 0.42)
                    c.create_line(tx, ty, ax, ay, fill="#D92600", width=42, capstyle="round")
                    c.create_line(tx, ty, ax, ay, fill="#FF8C00", width=26, capstyle="round")
                    c.create_line(tx, ty, ax, ay, fill="#FFF6B3", width=11, capstyle="round")
                    c.create_rectangle(ax - 28, ay - 28, ax + 28, ay + 28, fill="#FF5500", outline="")
                    c.create_rectangle(ax - 16, ay - 16, ax + 16, ay + 16, fill="#FFFBE0", outline="")

            # ---- STAGE 5: Colossal Pixel-Art Thermobaric Fire Pillar (ft: 1.40 - 3.75s) ----
            if in_fuga and ft >= 1.40:
                emit_phase("fuga_boom")
                bt = ft - 1.40
                fade = max(0.0, 1.0 - bt / 2.35)

                if bt < 0.25:
                    fr = 80 + bt * max(self.sw, self.sh) * 3.2
                    c.create_oval(cx_screen - fr, cy_screen - fr, cx_screen + fr, cy_screen + fr, outline="#FFF8D6", width=26)

                expand = min(1.0, bt / 0.20)
                pillar_scale = expand * (0.35 + 0.65 * fade)
                if pillar_scale > 0.08:
                    for stp in flame_strips:
                        fx = cx_screen + int(stp["x_off"] * pillar_scale * 2.2) + shake_x
                        fw = max(6, int(stp["w"] * pillar_scale))
                        wave = int(math.sin(bt * stp["speed"] + stp["phase"]) * 18)
                        dist_ratio = abs(stp["x_off"]) / max(1.0, self.sw * 0.28)
                        if dist_ratio < 0.22:
                            col = "#FFFBE6" if bt < 1.0 else "#FFE066"
                        elif dist_ratio < 0.48:
                            col = "#FFD036"
                        elif dist_ratio < 0.76:
                            col = "#FF6A00"
                        else:
                            col = "#B81D00"
                        c.create_rectangle(fx - fw + wave, 0, fx + fw + wave, self.sh, fill=col, outline="")

                    crown_w = int(self.sw * 0.44 * expand * (0.55 + 0.45 * fade))
                    crown_h = int(self.sh * 0.26 * expand * (0.55 + 0.45 * fade))
                    cy_crown = int(self.sh * 0.16) + shake_y
                    c.create_oval(cx_screen - crown_w, cy_crown - crown_h, cx_screen + crown_w, cy_crown + crown_h, fill="#CC2400", outline="#FF7B14", width=8)
                    c.create_oval(cx_screen - int(crown_w * 0.72), cy_crown - int(crown_h * 0.72), cx_screen + int(crown_w * 0.72), cy_crown + int(crown_h * 0.72), fill="#FF8C1A", outline="")
                    c.create_oval(cx_screen - int(crown_w * 0.42), cy_crown - int(crown_h * 0.45), cx_screen + int(crown_w * 0.42), cy_crown + int(crown_h * 0.45), fill="#FFF2A6", outline="")

                for ring_i in range(4):
                    rt = bt - ring_i * 0.09
                    if 0.0 < rt < 1.45:
                        rx = rt * self.sw * 1.05
                        ry = rt * self.sh * 0.36
                        rw = max(2, int(18 * (1.0 - rt / 1.45)))
                        col = ("#FFF8D6", "#FFD036", "#FF6A00", "#B81400")[ring_i]
                        c.create_oval(cx_screen - rx, int(self.sh * 0.72) - ry, cx_screen + rx, int(self.sh * 0.72) + ry, outline=col, width=rw)

                for em in embers:
                    ex = cx_screen + math.cos(em["angle"]) * em["speed"] * bt
                    ey = cy_screen + math.sin(em["angle"]) * em["speed"] * bt * 0.65 + em["drift_y"] * bt
                    sz = max(2, int(em["sz"] * fade))
                    if sz > 2:
                        c.create_rectangle(ex - sz, ey - sz, ex + sz, ey + sz, fill=em["col"], outline="")

                if bt < 1.85:
                    ty_text = int(self.sh * 0.24) + shake_y
                    c.create_text(cx_screen + 5, ty_text + 5, text="竈 ・ 開", font=("Microsoft JhengHei UI", 58, "bold"), fill="#2B0500")
                    c.create_text(cx_screen, ty_text, text="竈 ・ 開", font=("Microsoft JhengHei UI", 58, "bold"), fill="#FFF6C4")

            if in_shatter and ft < 0.90:
                # Shattered by Gojo's Unlimited Void!
                for ci in range(8):
                    ang = ci * (math.tau / 8)
                    c.create_line(cx_screen, cy_screen, cx_screen + math.cos(ang) * 650, cy_screen + math.sin(ang) * 480, fill="#33E6FF", width=6)

            # Widescreen cinema bars on top (hide immediately if shattered so only Gojo's winning domain remains!)
            if bh > 0 and not (in_shatter and ft > 0.35):
                bar_accent = "#FF1E42" if not in_fuga else "#FF8C1A"
                c.create_rectangle(0, 0, self.sw, bh, fill="#0A0204", outline="")
                c.create_line(0, bh, self.sw, bh, fill=bar_accent, width=3)
                c.create_rectangle(0, self.sh - bh, self.sw, self.sh, fill="#0A0204", outline="")
                c.create_line(0, self.sh - bh, self.sw, self.sh - bh, fill=bar_accent, width=3)
                if state["fuga_start"] is None and t > 2.3 and not in_fuga:
                    c.create_text(
                        cx_screen, self.sh - bh // 2,
                        text="持續按住維持領域・放開左鍵施放「竈・開」收尾",
                        font=("Microsoft JhengHei UI", 12, "bold"),
                        fill="#FF8A9E",
                    )

        eff_dict = {
            "start": eff_start,
            "duration": float("inf"),
            "draw": draw,
            "on_done": on_complete,
        }
        self._add_effect(eff_dict)

        def release(shatter: bool = False) -> None:
            if state["fuga_start"] is None:
                now_t = time.perf_counter() - eff_dict["start"]
                if shatter:
                    state["shatter"] = True
                    state["fuga_start"] = now_t
                    eff_dict["duration"] = now_t + 1.25
                else:
                    fs = max(now_t, 2.1)
                    state["fuga_start"] = fs
                    eff_dict["duration"] = fs + 3.75

        return release

    # ------------------------------------------------------------------
    # 4. 中鍵 / Shift+左鍵：蓄力吟唱「空間斬／世界斬」
    #    咒詞：龍鱗 → 反發 → 成對流星 → 斬斷世界之「解」
    # ------------------------------------------------------------------
    def play_world_slash(
        self,
        origin_x: int,
        origin_y: int,
        target_x: int | None = None,
        target_y: int | None = None,
        on_phase: Callable[[str], None] | None = None,
        on_complete: Callable[[], None] | None = None,
    ) -> None:
        cx, cy = self._monitor_center_local(origin_x, origin_y)
        origin_x, origin_y = self._to_local(origin_x, origin_y)
        if target_x is not None and target_y is not None:
            cut_cx, cut_cy = self._to_local(target_x, target_y)
        else:
            cut_cx, cut_cy = cx, cy

        chants = [
            (0.08, "龍  鱗", "#FF4D6D", "chant_1"),
            (0.70, "反  發", "#FF1E42", "chant_2"),
            (1.32, "成 對 流 星", "#FFFFFF", "chant_3"),
        ]

        shards = [
            {
                "x": random.uniform(80, self.sw - 80),
                "y": random.uniform(80, self.sh - 80),
                "vx": random.uniform(-480, 480),
                "vy": random.uniform(-480, 480),
                "sz": random.choice([6, 10, 14, 20]),
                "col": random.choice(["#FFFFFF", "#FF1E42", "#0F0205", "#990B24"]),
            }
            for _ in range(110)
        ]

        triggered: set[str] = set()

        def emit(name: str) -> None:
            if name not in triggered:
                triggered.add(name)
                if on_phase:
                    on_phase(name)

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            shake_x = random.randint(-16, 16) if (2.05 <= t <= 2.95) else 0
            shake_y = random.randint(-16, 16) if (2.05 <= t <= 2.95) else 0

            bar_h = 66
            if t < 0.25:
                bh = int(bar_h * (t / 0.25))
            elif t > 3.75:
                bh = int(bar_h * max(0.0, (4.20 - t) / 0.45))
            else:
                bh = bar_h

            # Stage 0: Chanting & Space-Warp Charge (0.00 - 2.05s)
            if t < 2.05:
                emit("ws_charge")
                # Contracting black-red cursed energy rings around Sukuna
                prog = t / 2.05
                for ri in range(3):
                    rr = max(14, int((210 - ri * 55) * (1.0 - prog * 0.72)))
                    col = ("#140206", "#FF1E42", "#FFFFFF")[ri]
                    c.create_oval(origin_x - rr, origin_y - rr, origin_x + rr, origin_y + rr, outline=col, width=5)

                for idx, (ct0, text, col, pid) in enumerate(chants):
                    if t >= ct0:
                        emit(pid)
                        cy_ch = int(self.sh * 0.18) + idx * 62
                        cx_ch = cx + (-180 if idx == 0 else (180 if idx == 1 else 0))
                        c.create_rectangle(cx_ch - 165, cy_ch - 24, cx_ch + 165, cy_ch + 24, fill="#120206", outline=col, width=3)
                        c.create_text(cx_ch, cy_ch, text=f"『 {text} 』", font=("Microsoft JhengHei UI", 24, "bold"), fill=col)

            # Stage 1: WORLD-CUTTING SLASH tearing across the entire screen! (2.05 - 4.20s)
            if t >= 2.05:
                emit("ws_slash")
                st = t - 2.05
                fade = max(0.0, 1.0 - st / 2.15)
                cut_prog = min(1.0, st / 0.14)

                # Diagonal slash passing straight through (cut_cx, cut_cy) — right through Gojo if coexisting!
                half_span = max(self.sw, self.sh) * 0.75
                ang_cut = math.radians(-26)
                dx_c, dy_c = math.cos(ang_cut) * half_span, math.sin(ang_cut) * half_span
                x1 = int(cut_cx - dx_c) + shake_x
                y1 = int(cut_cy - dy_c) + shake_y
                x2 = int(x1 + dx_c * 2 * cut_prog)
                y2 = int(y1 + dy_c * 2 * cut_prog)

                # Dimensional pitch-black rift widening & snapping shut
                rift_w = int(92 * min(1.0, st / 0.12) * fade)
                if rift_w > 4:
                    c.create_line(x1, y1, x2, y2, fill="#FF1E42", width=rift_w + 26)
                    c.create_line(x1, y1, x2, y2, fill="#050103", width=rift_w)
                    c.create_line(x1, y1, x2, y2, fill="#FFFFFF", width=max(3, int(rift_w * 0.25)))

                # Secondary space-distortion cracks along the cut
                if st < 1.2:
                    for k in range(5):
                        px = x1 + (x2 - x1) * (0.15 + k * 0.17)
                        py = y1 + (y2 - y1) * (0.15 + k * 0.17)
                        c.create_line(px - 60, py - 90, px + 60, py + 90, fill="#FF2E52", width=4)

                for sh in shards:
                    sx = sh["x"] + sh["vx"] * st
                    sy = sh["y"] + sh["vy"] * st
                    sz = max(2, int(sh["sz"] * fade))
                    if sz > 2:
                        c.create_rectangle(sx - sz, sy - sz, sx + sz, sy + sz, fill=sh["col"], outline="")

                if st < 1.85:
                    ty_t = int(self.sh * 0.22) + shake_y
                    c.create_text(cx + 5, ty_t + 5, text="斬斷世界之「解」", font=("Microsoft JhengHei UI", 52, "bold"), fill="#140206")
                    c.create_text(cx, ty_t, text="斬斷世界之「解」", font=("Microsoft JhengHei UI", 52, "bold"), fill="#FF2E52")

            if bh > 0:
                c.create_rectangle(0, 0, self.sw, bh, fill="#0A0204", outline="")
                c.create_line(0, bh, self.sw, bh, fill="#FF1E42", width=3)
                c.create_rectangle(0, self.sh - bh, self.sw, self.sh, fill="#0A0204", outline="")
                c.create_line(0, self.sh - bh, self.sw, self.sh - bh, fill="#FF1E42", width=3)

        self._add_effect({"start": time.perf_counter(), "duration": 4.20, "draw": draw, "on_done": on_complete})

    # ------------------------------------------------------------------
    # 5. 宿坨點擊彩蛋：吐出宿儺的手指！
    # ------------------------------------------------------------------
    def play_finger_spit(self, ox: int, oy: int) -> None:
        ox, oy = self._to_local(ox, oy)
        vx = random.choice([-1, 1]) * random.uniform(160, 340)
        vy = random.uniform(-420, -280)
        floor_y = min(self.sh - 45, oy + 75)

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            fx = ox + vx * t
            fy = oy + vy * t + 950 * t * t
            if fy > floor_y:
                # Comical little bounce on the floor
                fy = floor_y - abs(math.sin((t - 0.55) * 14.0)) * 24 * max(0.0, 1.0 - t / 1.45)
            c.create_image(fx, fy, image=self._finger_photo, anchor="center")
            if t < 0.7:
                c.create_text(fx, fy - 42, text="宿儺的手指 +1", font=("Microsoft JhengHei UI", 11, "bold"), fill="#FF4A6B")

        self._add_effect({"start": time.perf_counter(), "duration": 1.45, "draw": draw})

    def play_emote_aura(self, get_pos: Callable[[], tuple[int, int]], duration: float = 3.2) -> None:
        """Menacing dark-crimson cursed aura wisps for Sukuna's 「狂笑」 & 「認清你的位置，蠢貨」."""
        wisps = [
            {
                "x_off": random.uniform(-110, 110),
                "spd": random.uniform(55, 145),
                "sz": random.choice([5, 8, 11]),
                "col": random.choice(["#FF1E42", "#990B24", "#2B040C", "#FF7088"]),
                "phase": random.uniform(0, 1.0),
            }
            for _ in range(28)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            gx, gy = self._to_local(*get_pos())
            fade = min(1.0, t / 0.30) * max(0.0, 1.0 - max(0.0, t - (duration - 0.45)) / 0.45)
            if fade > 0.08:
                r1 = int(92 + math.sin(t * 9.0) * 10)
                c.create_oval(gx - r1, gy - r1, gx + r1, gy + r1, outline="#C90E30", width=max(2, int(6 * fade)), dash=(10, 8))
                for w in wisps:
                    cyc = (t * 0.55 + w["phase"]) % 1.0
                    wx = gx + w["x_off"]
                    wy = gy + 88 - cyc * 205
                    sz = max(2, int(w["sz"] * fade))
                    c.create_rectangle(wx - sz // 2, wy - sz // 2, wx + sz // 2, wy + sz // 2, fill=w["col"], outline="")

        self._add_effect({"start": time.perf_counter(), "duration": duration, "draw": draw})
