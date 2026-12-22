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
        """Anime-grade 解 (Dismantle): layered curved crescent blades + crimson ink trail + razor X-flash impact."""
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
        impact_t = min(0.20, dist_to_target / 2600.0)

        slashes = [
            {
                "delay": i * 0.032,
                "angle": base_angle + random.uniform(-0.12, 0.12),
                "speed": max(2100.0, dist_to_target / max(0.08, impact_t)),
                "length": random.uniform(210, 340),
                "curve": random.uniform(44, 72),
                "offset_perp": random.uniform(-34, 34),
            }
            for i in range(5)
        ]

        streaks = [
            {
                "ang": random.uniform(0, math.tau),
                "spd": random.uniform(320, 920),
                "len": random.uniform(18, 48),
                "w": random.choice([2, 3, 4]),
                "col": random.choice(["#FFFFFF", "#FF1E42", "#FF6B85", "#1A0308"]),
            }
            for _ in range(32)
        ]

        def _crescent_pts(cx: float, cy: float, dx: float, dy: float, half_len: float, bow: float, thick: float) -> list[float]:
            px, py = -dy, dx
            # Outer leading arc (5 points) + inner trailing arc (3 points) -> sleek sickle crescent!
            pts: list[float] = []
            for s in (-1.0, -0.5, 0.0, 0.5, 1.0):
                arch = (1.0 - s * s) * bow
                pts.extend([cx + px * (s * half_len) + dx * arch, cy + py * (s * half_len) + dy * arch])
            for s in (0.5, 0.0, -0.5):
                arch = (1.0 - s * s) * (bow - thick)
                pts.extend([cx + px * (s * half_len * 0.92) + dx * arch, cy + py * (s * half_len * 0.92) + dy * arch])
            return pts

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            if t < 0.68:
                ease_r = 1.0 - (1.0 - min(1.0, t / 0.18)) ** 3
                kx, ky = target_x, target_y - 78 - ease_r * 34
                c.create_text(kx + 4, ky + 4, text="解", font=("Microsoft JhengHei UI", 46, "bold"), fill="#120206")
                c.create_text(kx + 2, ky + 2, text="解", font=("Microsoft JhengHei UI", 46, "bold"), fill="#7A071C")
                c.create_text(kx, ky, text="解", font=("Microsoft JhengHei UI", 46, "bold"), fill="#FF2247")

            for sl in slashes:
                st = t - sl["delay"]
                if st < 0 or st > 0.44:
                    continue
                dist = st * sl["speed"]
                dx, dy = math.cos(sl["angle"]), math.sin(sl["angle"])
                px, py = -dy, dx

                cx = origin_x + dx * dist + px * sl["offset_perp"]
                cy = origin_y + dy * dist + py * sl["offset_perp"]
                half = sl["length"] * 0.5
                fade = max(0.0, 1.0 - st / 0.44)
                bow = sl["curve"] * (0.7 + 0.3 * fade)

                # Ghost afterimage crescent behind main blade
                if dist > 60:
                    gx, gy = cx - dx * 48, cy - dy * 48
                    c.create_polygon(
                        *_crescent_pts(gx, gy, dx, dy, half * 0.88, bow * 0.85, 22 * fade),
                        fill="#4A0412", outline="",
                    )

                # 3-layer razor crescent: black ink outline -> crimson aura -> white-hot blade core
                c.create_polygon(
                    *_crescent_pts(cx, cy, dx, dy, half * 1.06, bow + 8, max(8.0, 34 * fade)),
                    fill="#160207", outline="",
                )
                c.create_polygon(
                    *_crescent_pts(cx, cy, dx, dy, half, bow, max(5.0, 24 * fade)),
                    fill="#E61238" if fade > 0.28 else "#8F0B24", outline="",
                )
                if fade > 0.22:
                    c.create_polygon(
                        *_crescent_pts(cx + dx * 3, cy + dy * 3, dx, dy, half * 0.90, bow - 2, max(2.0, 10 * fade)),
                        fill="#FFF5F7", outline="",
                    )

                # Thin wind-shear streak
                tail_x = origin_x + dx * max(0, dist - 260) + px * sl["offset_perp"]
                tail_y = origin_y + dy * max(0, dist - 260) + py * sl["offset_perp"]
                c.create_line(tail_x, tail_y, cx, cy, fill="#FF2E52", width=max(1, int(3 * fade)))

            # Impact razor X-gash + expanding shock ring + flying ink/spark streaks!
            if impact_t <= t <= impact_t + 0.50:
                it = t - impact_t
                ifade = max(0.0, 1.0 - it / 0.50)
                if it < 0.16:
                    sr = 22 + it * 960
                    c.create_oval(
                        target_x - sr, target_y - sr, target_x + sr, target_y + sr,
                        outline="#FF2E52" if it > 0.05 else "#FFFFFF",
                        width=max(2, int(8 * (1.0 - it / 0.16))),
                    )
                if it < 0.30:
                    r = 165 * min(1.0, it / 0.05)
                    w_fade = max(0.15, 1.0 - it / 0.30)
                    for ang in (base_angle + 0.62, base_angle - 0.62, base_angle + 0.05):
                        adx, ady = math.cos(ang), math.sin(ang)
                        apx, apy = -ady, adx
                        lw = (14 if ang != base_angle + 0.05 else 9) * w_fade
                        # Tapered diamond slash (pointed tips, thick center!)
                        for col, mul in (("#120206", 1.7), ("#FF1E42", 1.0), ("#FFFFFF", 0.42)):
                            c.create_polygon(
                                target_x - adx * r, target_y - ady * r,
                                target_x + apx * lw * mul, target_y + apy * lw * mul,
                                target_x + adx * r, target_y + ady * r,
                                target_x - apx * lw * mul, target_y - apy * lw * mul,
                                fill=col, outline="",
                            )
                for st_s in streaks:
                    d0 = st_s["spd"] * it
                    d1 = max(0.0, d0 - st_s["len"] * ifade)
                    ux, uy = math.cos(st_s["ang"]), math.sin(st_s["ang"])
                    c.create_line(
                        target_x + ux * d1, target_y + uy * d1,
                        target_x + ux * d0, target_y + uy * d0,
                        fill=st_s["col"], width=max(1, int(st_s["w"] * ifade)),
                    )

        self._add_effect({"start": time.perf_counter(), "duration": 0.75, "draw": draw})

    # ------------------------------------------------------------------
    # 2. 雙擊：捌 (Cleave) — Anime Shibuya Spiderweb Lattice + Razor Shatter Burst
    # ------------------------------------------------------------------
    def play_cleave(self, origin_x: int, origin_y: int, target_x: int | None = None, target_y: int | None = None) -> None:
        origin_x, origin_y = self._to_local(origin_x, origin_y)
        if target_x is None or target_y is None:
            tx = int(origin_x + (self.sw * 0.5 - origin_x) * 0.45)
            ty = int(origin_y + (self.sh * 0.5 - origin_y) * 0.35)
        else:
            tx, ty = self._to_local(target_x, target_y)
        tx = max(140, min(self.sw - 140, tx))
        ty = max(140, min(self.sh - 140, ty))

        # Spiderweb (蜘蛛の糸) radial spokes + concentric jagged web rings!
        n_spokes = 10
        spoke_angles = sorted(i * (math.tau / n_spokes) + random.uniform(-0.12, 0.12) for i in range(n_spokes))
        ring_radii = [58, 128, 208, 285]
        web_rings: list[list[tuple[float, float]]] = []
        for rad in ring_radii:
            pts_r = []
            for ang in spoke_angles:
                rr = rad * random.uniform(0.86, 1.14)
                pts_r.append((tx + math.cos(ang) * rr, ty + math.sin(ang) * rr))
            web_rings.append(pts_r)

        # High-speed tapered execution slashes across the web!
        slashes = []
        base_rot = random.uniform(-0.4, 0.4)
        for i in range(8):
            ang = base_rot + i * (math.pi / 4.0) + random.uniform(-0.12, 0.12)
            off = random.uniform(-90, 90)
            px, py = -math.sin(ang), math.cos(ang)
            slashes.append({
                "cx": tx + px * off,
                "cy": ty + py * off,
                "ang": ang,
                "half": random.uniform(220, 340),
                "delay": 0.14 + i * 0.028,
                "heavy": i >= 6,
            })

        # Sharp triangular/polygonal shatter shards!
        shards = []
        for _ in range(44):
            ang = random.uniform(0, math.tau)
            r0 = random.uniform(15, 170)
            sz = random.uniform(10, 26)
            shards.append({
                "x": tx + math.cos(ang) * r0,
                "y": ty + math.sin(ang) * r0,
                "vx": math.cos(ang) * random.uniform(220, 620) + random.uniform(-90, 90),
                "vy": math.sin(ang) * random.uniform(220, 620) - random.uniform(40, 180),
                "sz": sz,
                "rot": random.uniform(0, math.tau),
                "spin": random.uniform(-10, 10),
                "col": random.choice(["#FF1E42", "#160207", "#FFF0F3", "#B80D2B", "#6B0619"]),
            })

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            if t < 0.92:
                kx, ky = tx, ty - 275 - t * 22
                c.create_text(kx + 4, ky + 4, text="捌", font=("Microsoft JhengHei UI", 50, "bold"), fill="#120206")
                c.create_text(kx + 2, ky + 2, text="捌", font=("Microsoft JhengHei UI", 50, "bold"), fill="#7A071C")
                c.create_text(kx, ky, text="捌", font=("Microsoft JhengHei UI", 50, "bold"), fill="#FF1E42")

            # Phase 1: Spiderweb fracture lattice snapping outward (0.00 - 0.65s)
            if t < 0.68:
                web_prog = min(1.0, t / 0.16)
                web_fade = max(0.0, 1.0 - max(0.0, t - 0.34) / 0.34)
                w_web = max(1, int(4 * web_fade))
                for idx_s, ang in enumerate(spoke_angles):
                    r_end = 295 * web_prog
                    ex, ey = tx + math.cos(ang) * r_end, ty + math.sin(ang) * r_end
                    c.create_line(tx, ty, ex, ey, fill="#140206", width=w_web + 4)
                    c.create_line(tx, ty, ex, ey, fill="#E61238" if t > 0.18 else "#FF4D6D", width=w_web)
                for r_i, pts_r in enumerate(web_rings):
                    if web_prog >= (r_i + 1) * 0.22:
                        flat = []
                        for px, py in pts_r:
                            flat.extend([px, py])
                        flat.extend([pts_r[0][0], pts_r[0][1]])
                        c.create_line(*flat, fill="#140206", width=w_web + 3)
                        c.create_line(*flat, fill="#FF2247" if t < 0.30 else "#990B24", width=max(1, w_web - 1))

            # Phase 2: Tapered needle-sharp razor slashes slicing through the lattice!
            for sl in slashes:
                lt = t - sl["delay"]
                if lt < 0 or lt > 0.42:
                    continue
                prog = min(1.0, lt / 0.055)
                fade = max(0.0, 1.0 - max(0.0, lt - 0.14) / 0.28)
                dx, dy = math.cos(sl["ang"]), math.sin(sl["ang"])
                px, py = -dy, dx
                half = sl["half"] * prog
                lw = (18 if sl["heavy"] else 10) * fade
                cx_s, cy_s = sl["cx"], sl["cy"]
                if lw >= 1.0:
                    for col, mul in (("#120206", 1.65), ("#E61238", 1.0), ("#FFF5F7", 0.38)):
                        if col == "#FFF5F7" and lt > 0.18:
                            continue
                        c.create_polygon(
                            cx_s - dx * half, cy_s - dy * half,
                            cx_s + px * lw * mul, cy_s + py * lw * mul,
                            cx_s + dx * half, cy_s + dy * half,
                            cx_s - px * lw * mul, cy_s - py * lw * mul,
                            fill=col, outline="",
                        )

            # Phase 3: Shatter explosion + polygonal shards + double shockwave rings!
            if 0.24 <= t <= 0.98:
                st = t - 0.24
                sfade = max(0.0, 1.0 - st / 0.74)
                if st < 0.18:
                    r1 = 55 + st * 1850
                    c.create_oval(tx - r1, ty - r1, tx + r1, ty + r1, outline="#FFF5F7" if st < 0.05 else "#FF1E42", width=max(2, int(10 * (1 - st / 0.18))))
                    r2 = 25 + st * 1250
                    c.create_oval(tx - r2, ty - r2, tx + r2, ty + r2, outline="#990B24", width=max(1, int(5 * (1 - st / 0.18))))
                for sh in shards:
                    sx = sh["x"] + sh["vx"] * st
                    sy = sh["y"] + sh["vy"] * st + 360 * st * st
                    sz = sh["sz"] * sfade
                    if sz > 2.5:
                        rot = sh["rot"] + sh["spin"] * st
                        p1 = (sx + math.cos(rot) * sz, sy + math.sin(rot) * sz)
                        p2 = (sx + math.cos(rot + 2.2) * sz * 0.7, sy + math.sin(rot + 2.2) * sz * 0.7)
                        p3 = (sx + math.cos(rot + 4.3) * sz * 0.85, sy + math.sin(rot + 4.3) * sz * 0.85)
                        c.create_polygon(p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], fill=sh["col"], outline="#140206", width=1)

        self._add_effect({"start": time.perf_counter(), "duration": 1.00, "draw": draw})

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
                    # Swirling layered blood-crimson mist & cursed aura pool beneath the Shrine
                    for mi in range(-5, 6):
                        mx = sx + mi * 96 + int(math.sin(t * 3.4 + mi * 0.9) * 18)
                        my = sy + 185 + int(math.cos(t * 4.2 + mi) * 10)
                        rx_m = 82 + int(math.sin(t * 5.0 + mi) * 14)
                        ry_m = 28 + int(math.cos(t * 4.0 + mi) * 6)
                        c.create_oval(mx - rx_m, my - ry_m, mx + rx_m, my + ry_m, fill="#1E0208", outline="#7A071C", width=2)
                        c.create_oval(mx - int(rx_m * 0.6), my - int(ry_m * 0.55), mx + int(rx_m * 0.6), my + int(ry_m * 0.55), fill="#470512", outline="")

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

                # Prune expired & render active tapered needle-sharp slashes
                live_slashes[:] = [sl for sl in live_slashes if t - sl["t0"] <= 0.30]
                for sl in live_slashes:
                    lt = t - sl["t0"]
                    fade = 1.0 - lt / 0.30
                    w = max(2.0, sl["w"] * fade)
                    x1s, y1s = sl["x1"] + shake_x, sl["y1"] + shake_y
                    x2s, y2s = sl["x2"] + shake_x, sl["y2"] + shake_y
                    mx_s, my_s = (x1s + x2s) * 0.5, (y1s + y2s) * 0.5
                    dsx, dsy = x2s - x1s, y2s - y1s
                    dlen = max(1.0, math.hypot(dsx, dsy))
                    px_s, py_s = -dsy / dlen, dsx / dlen
                    # Tapered blade polygon: sharp needle tips, thick glowing center!
                    c.create_polygon(
                        x1s, y1s,
                        mx_s + px_s * (w * 1.35), my_s + py_s * (w * 1.35),
                        x2s, y2s,
                        mx_s - px_s * (w * 1.35), my_s - py_s * (w * 1.35),
                        fill="#140206", outline="",
                    )
                    c.create_polygon(
                        x1s, y1s,
                        mx_s + px_s * (w * 0.85), my_s + py_s * (w * 0.85),
                        x2s, y2s,
                        mx_s - px_s * (w * 0.85), my_s - py_s * (w * 0.85),
                        fill="#FF1A40" if sl["heavy"] else "#D90F35", outline="",
                    )
                    if lt < 0.12:
                        c.create_polygon(
                            x1s, y1s,
                            mx_s + px_s * (w * 0.32), my_s + py_s * (w * 0.32),
                            x2s, y2s,
                            mx_s - px_s * (w * 0.32), my_s - py_s * (w * 0.32),
                            fill="#FFF5F7", outline="",
                        )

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
                    aim_ang = math.atan2(cy_screen - origin_y, cx_screen - origin_x)
                    adx, ady = math.cos(aim_ang), math.sin(aim_ang)
                    apx, apy = -ady, adx
                    for orb in fuga_orbs:
                        r = orb["r0"] * (1.0 - ct * 0.88)
                        ang = orb["ang"] + orb["spin"] * ct
                        ox = origin_x + math.cos(ang) * r
                        oy = origin_y + math.sin(ang) * r
                        sz = orb["sz"]
                        c.create_oval(ox - sz, oy - sz, ox + sz, oy + sz, fill=orb["col"], outline="")
                    # Anime flaming bow drawn at Sukuna's hands + notched blazing fire arrow!
                    bow_span = 46 + ct * 38
                    draw_back = 18 + ct * 36
                    tip_x, tip_y = origin_x + adx * (34 + ct * 28), origin_y + ady * (34 + ct * 28)
                    top_x, top_y = origin_x + apx * bow_span - adx * 8, origin_y + apy * bow_span - ady * 8
                    bot_x, bot_y = origin_x - apx * bow_span - adx * 8, origin_y - apy * bow_span - ady * 8
                    nock_x, nock_y = origin_x - adx * draw_back, origin_y - ady * draw_back
                    # Curved fire bow limbs
                    c.create_line(top_x, top_y, tip_x, tip_y, bot_x, bot_y, smooth=True, fill="#FF4D00", width=12)
                    c.create_line(top_x, top_y, tip_x, tip_y, bot_x, bot_y, smooth=True, fill="#FFE680", width=5)
                    # Glowing bowstring pulled back
                    c.create_line(top_x, top_y, nock_x, nock_y, bot_x, bot_y, fill="#FFD036", width=3)
                    # Notched blazing arrow shaft + fiery arrowhead
                    arr_tip_x, arr_tip_y = origin_x + adx * (58 + ct * 30), origin_y + ady * (58 + ct * 30)
                    c.create_line(nock_x, nock_y, arr_tip_x, arr_tip_y, fill="#FF5500", width=11)
                    c.create_line(nock_x, nock_y, arr_tip_x, arr_tip_y, fill="#FFFBE6", width=4)
                    c.create_polygon(
                        arr_tip_x + adx * 24, arr_tip_y + ady * 24,
                        arr_tip_x - adx * 10 + apx * 14, arr_tip_y - ady * 10 + apy * 14,
                        arr_tip_x - adx * 4, arr_tip_y - ady * 4,
                        arr_tip_x - adx * 10 - apx * 14, arr_tip_y - ady * 10 - apy * 14,
                        fill="#FFF6B3", outline="#FF4D00", width=2,
                    )
                else:
                    emit_phase("fuga_shoot")
                    prog = min(1.0, (ft - 0.95) / 0.45)
                    aim_ang = math.atan2(cy_screen - origin_y, cx_screen - origin_x)
                    adx, ady = math.cos(aim_ang), math.sin(aim_ang)
                    apx, apy = -ady, adx
                    ax = origin_x + (cx_screen - origin_x) * prog
                    ay = origin_y + (cy_screen - origin_y) * prog
                    tx = origin_x + (cx_screen - origin_x) * max(0.0, prog - 0.50)
                    ty = origin_y + (cy_screen - origin_y) * max(0.0, prog - 0.50)
                    # Roaring tapered flame cone wake behind the arrow
                    c.create_polygon(
                        ax + adx * 36, ay + ady * 36,
                        tx + apx * 46, ty + apy * 46,
                        tx - adx * 24, ty - ady * 24,
                        tx - apx * 46, ty - apy * 46,
                        fill="#CC2200", outline="",
                    )
                    c.create_polygon(
                        ax + adx * 32, ay + ady * 32,
                        tx + apx * 24, ty + apy * 24,
                        tx - adx * 12, ty - ady * 12,
                        tx - apx * 24, ty - apy * 24,
                        fill="#FF8C1A", outline="",
                    )
                    c.create_polygon(
                        ax + adx * 28, ay + ady * 28,
                        tx + apx * 9, ty + apy * 9,
                        tx - apx * 9, ty - apy * 9,
                        fill="#FFFBE6", outline="",
                    )

            # ---- STAGE 5: Colossal Pixel-Art Thermobaric Fire Pillar (ft: 1.40 - 3.75s) ----
            if in_fuga and ft >= 1.40:
                emit_phase("fuga_boom")
                bt = ft - 1.40
                fade = max(0.0, 1.0 - bt / 2.35)

                if bt < 0.25:
                    fr = 80 + bt * max(self.sw, self.sh) * 3.2
                    c.create_oval(cx_screen - fr, cy_screen - fr, cx_screen + fr, cy_screen + fr, outline="#FFF8D6", width=26)

                expand = min(1.0, bt / 0.18)
                pillar_scale = expand * (0.35 + 0.65 * fade)
                if pillar_scale > 0.08:
                    # Sculpted thermobaric fire column (flared base + twisting helical ribbons)
                    base_hw = int(self.sw * 0.25 * pillar_scale)
                    mid_hw = int(self.sw * 0.16 * pillar_scale)
                    top_hw = int(self.sw * 0.28 * pillar_scale)
                    for col, mul in (("#9E1600", 1.18), ("#FF5E00", 0.88), ("#FFD036", 0.56), ("#FFFBE6", 0.28)):
                        wob1 = int(math.sin(bt * 16.0) * 14 * mul)
                        wob2 = int(math.cos(bt * 19.0) * 12 * mul)
                        c.create_polygon(
                            cx_screen - base_hw * mul + shake_x, self.sh,
                            cx_screen - mid_hw * mul + wob1 + shake_x, int(self.sh * 0.52),
                            cx_screen - top_hw * mul + wob2 + shake_x, int(self.sh * 0.14),
                            cx_screen + top_hw * mul + wob2 + shake_x, int(self.sh * 0.14),
                            cx_screen + mid_hw * mul + wob1 + shake_x, int(self.sh * 0.52),
                            cx_screen + base_hw * mul + shake_x, self.sh,
                            fill=col, outline="", smooth=True,
                        )

                    # Multi-lobed volcanic mushroom-cloud crown
                    crown_w = int(self.sw * 0.44 * expand * (0.55 + 0.45 * fade))
                    crown_h = int(self.sh * 0.24 * expand * (0.55 + 0.45 * fade))
                    cy_crown = int(self.sh * 0.16) + shake_y
                    for lobe_dx, lobe_dy, l_sc in ((-0.52, 0.12, 0.68), (0.52, 0.12, 0.68), (0.0, -0.10, 0.86)):
                        lx_c = cx_screen + int(crown_w * lobe_dx) + shake_x
                        ly_c = cy_crown + int(crown_h * lobe_dy)
                        rw_l, rh_l = int(crown_w * 0.58 * l_sc), int(crown_h * l_sc)
                        c.create_oval(lx_c - rw_l, ly_c - rh_l, lx_c + rw_l, ly_c + rh_l, fill="#B81D00", outline="#FF6A00", width=5)
                        c.create_oval(lx_c - int(rw_l * 0.72), ly_c - int(rh_l * 0.72), lx_c + int(rw_l * 0.72), ly_c + int(rh_l * 0.72), fill="#FF8C1A", outline="")
                        c.create_oval(lx_c - int(rw_l * 0.40), ly_c - int(rh_l * 0.42), lx_c + int(rw_l * 0.40), ly_c + int(rh_l * 0.42), fill="#FFF2A6", outline="")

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
                prog = t / 2.05
                # Swirling black-red cursed vortex arcs + crackling spatial lightning around Sukuna
                for ri in range(4):
                    rr = max(16, int((230 - ri * 46) * (1.0 - prog * 0.68)))
                    start_deg = (t * (180 + ri * 95) * (1 if ri % 2 == 0 else -1)) % 360
                    col = ("#140206", "#E61238", "#FF4D6D", "#FFFFFF")[ri]
                    c.create_arc(
                        origin_x - rr, origin_y - rr, origin_x + rr, origin_y + rr,
                        start=start_deg, extent=135, style="arc", outline=col, width=max(3, 7 - ri),
                    )
                if int(t * 20) % 2 == 0:
                    for _ in range(3):
                        ang_b = random.uniform(0, math.tau)
                        bpts = [origin_x, origin_y]
                        for seg in range(1, 5):
                            d_b = seg * (36 + prog * 28)
                            j_b = random.uniform(-0.35, 0.35)
                            bpts.extend([origin_x + math.cos(ang_b + j_b) * d_b, origin_y + math.sin(ang_b + j_b) * d_b])
                        c.create_line(*bpts, fill="#120206", width=7)
                        c.create_line(*bpts, fill="#FF1E42", width=3)

                # Pre-cut razor sightline flash right before reality splits!
                if t >= 1.82:
                    ang_pre = math.radians(-26)
                    hspan = max(self.sw, self.sh) * 0.78
                    c.create_line(
                        cut_cx - math.cos(ang_pre) * hspan, cut_cy - math.sin(ang_pre) * hspan,
                        cut_cx + math.cos(ang_pre) * hspan, cut_cy + math.sin(ang_pre) * hspan,
                        fill="#FFFFFF" if int(t * 40) % 2 == 0 else "#FF1E42", width=3,
                    )

                for idx, (ct0, text, col, pid) in enumerate(chants):
                    if t >= ct0:
                        emit(pid)
                        slide = min(1.0, (t - ct0) / 0.16)
                        ease_s = 1.0 - (1.0 - slide) ** 3
                        cy_ch = int(self.sh * 0.18) + idx * 66
                        target_x_ch = cx + (-185 if idx == 0 else (185 if idx == 1 else 0))
                        cx_ch = target_x_ch + int((1.0 - ease_s) * (-120 if idx == 0 else (120 if idx == 1 else 0)))
                        c.create_rectangle(cx_ch - 175, cy_ch - 26, cx_ch + 175, cy_ch + 26, fill="#100205", outline=col, width=3)
                        c.create_line(cx_ch - 175, cy_ch - 26, cx_ch - 145, cy_ch - 26, fill="#FFFFFF", width=4)
                        c.create_line(cx_ch + 145, cy_ch + 26, cx_ch + 175, cy_ch + 26, fill="#FFFFFF", width=4)
                        c.create_text(cx_ch + 2, cy_ch + 2, text=f"『 {text} 』", font=("Microsoft JhengHei UI", 24, "bold"), fill="#26030A")
                        c.create_text(cx_ch, cy_ch, text=f"『 {text} 』", font=("Microsoft JhengHei UI", 24, "bold"), fill=col)

            # Stage 1: WORLD-CUTTING SLASH tearing across the entire screen! (2.05 - 4.20s)
            if t >= 2.05:
                emit("ws_slash")
                st = t - 2.05
                fade = max(0.0, 1.0 - st / 2.15)
                cut_prog = min(1.0, st / 0.12)

                half_span = max(self.sw, self.sh) * 0.78
                ang_cut = math.radians(-26)
                ux_c, uy_c = math.cos(ang_cut), math.sin(ang_cut)
                px_c, py_c = -uy_c, ux_c
                x1 = cut_cx - ux_c * half_span + shake_x
                y1 = cut_cy - uy_c * half_span + shake_y
                x2 = x1 + ux_c * half_span * 2 * cut_prog
                y2 = y1 + uy_c * half_span * 2 * cut_prog
                mx_c, my_c = (x1 + x2) * 0.5, (y1 + y2) * 0.5

                # Tapered dimensional rift polygon (razor tips, massive pitch-black void tear in center!)
                rift_hw = 58 * min(1.0, st / 0.10) * fade
                if rift_hw > 2.5:
                    for col, mul in (("#FF1E42", 1.42), ("#050103", 1.0), ("#FFFFFF", 0.24)):
                        if col == "#FFFFFF" and st > 0.65:
                            continue
                        c.create_polygon(
                            x1, y1,
                            mx_c + px_c * rift_hw * mul, my_c + py_c * rift_hw * mul,
                            x2, y2,
                            mx_c - px_c * rift_hw * mul, my_c - py_c * rift_hw * mul,
                            fill=col, outline="",
                        )

                # Parallel reality-displacement ghost fractures & crackling spatial lightning across the tear
                if st < 1.35:
                    for offset_r in (-rift_hw * 1.9 - 18, rift_hw * 1.9 + 18):
                        c.create_line(
                            x1 + px_c * offset_r, y1 + py_c * offset_r,
                            x2 + px_c * offset_r, y2 + py_c * offset_r,
                            fill="#FF2E52", width=max(1, int(3 * fade)), dash=(18, 12),
                        )
                    for k in range(6):
                        frac = 0.12 + k * 0.15
                        bx = x1 + (x2 - x1) * frac
                        by = y1 + (y2 - y1) * frac
                        jx1, jy1 = bx + px_c * random.uniform(-95, -35), by + py_c * random.uniform(-95, -35)
                        jx2, jy2 = bx + px_c * random.uniform(35, 95), by + py_c * random.uniform(35, 95)
                        c.create_line(jx1, jy1, bx + random.uniform(-18, 18), by + random.uniform(-18, 18), jx2, jy2, fill="#FF2E52", width=4)
                        if st < 0.45:
                            c.create_line(jx1, jy1, bx, by, jx2, jy2, fill="#FFFFFF", width=2)

                for sh in shards:
                    sx = sh["x"] + sh["vx"] * st
                    sy = sh["y"] + sh["vy"] * st
                    sz = sh["sz"] * fade
                    if sz > 2.5:
                        c.create_polygon(
                            sx, sy - sz, sx + sz * 0.85, sy + sz * 0.5, sx - sz * 0.7, sy + sz * 0.8,
                            fill=sh["col"], outline="#140206", width=1,
                        )

                if st < 1.85:
                    ty_t = int(self.sh * 0.22) + shake_y
                    c.create_text(cx + 5, ty_t + 5, text="斬斷世界之「解」", font=("Microsoft JhengHei UI", 54, "bold"), fill="#140206")
                    c.create_text(cx + 2, ty_t + 2, text="斬斷世界之「解」", font=("Microsoft JhengHei UI", 54, "bold"), fill="#7A071C")
                    c.create_text(cx, ty_t, text="斬斷世界之「解」", font=("Microsoft JhengHei UI", 54, "bold"), fill="#FF2E52")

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
