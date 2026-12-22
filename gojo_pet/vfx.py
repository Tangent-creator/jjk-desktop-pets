"""Fullscreen click-through pixel-art VFX overlay for Gojo Satoru: 蒼, 赫, 無量空處 & 虛式・茈."""

from __future__ import annotations

import ctypes
import math
import random
import time
import tkinter as tk
from typing import Callable

from PIL import ImageTk

from arena import get_virtual_screen
from sprites import CHROMA_KEY_HEX, load_void_image


def _make_clickthrough(window: tk.Toplevel) -> None:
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
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
    except Exception:
        pass


class GojoVFXOverlay:
    """Manages fullscreen animated pixel-art VFX for Gojo Satoru's Limitless techniques."""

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

        void_size = min(560, int(min(self.pw, self.ph) * 0.62))
        self._void_photo = ImageTk.PhotoImage(load_void_image(void_size))

        self._active_effects: list[dict] = []
        self._running = False
        self._visible = False
        self._tick_job: str | None = None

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
    # 1. 單擊：術式順轉「蒼」(Blue) — Cyan gravitational vortex & implosion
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

    def play_blue(self, ox: int, oy: int, tx: int, ty: int) -> None:
        ox, oy = self._to_local(ox, oy)
        tx, ty = self._to_local(tx, ty)
        debris = [
            {
                "ang": random.uniform(0, math.tau),
                "r0": random.uniform(110, 290),
                "spin": random.uniform(4.5, 8.0) * random.choice([-1, 1]),
                "sz": random.choice([5, 7, 10, 13]),
                "col": random.choice(["#E0FFFF", "#33E6FF", "#0088FF", "#0B1E40"]),
            }
            for _ in range(42)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            travel = 0.24
            if t < travel:
                p = t / travel
                bx = ox + (tx - ox) * p
                by = oy + (ty - oy) * p
                c.create_line(ox, oy, bx, by, fill="#0077FF", width=10)
                c.create_line(ox, oy, bx, by, fill="#B3F5FF", width=4)
                c.create_oval(bx - 26, by - 26, bx + 26, by + 26, fill="#00A6FF", outline="#FFFFFF", width=3)
            else:
                vt = t - travel
                dur = 0.68
                prog = min(1.0, vt / dur)
                # Floating kanji 「蒼」
                c.create_text(tx + 4, ty - 115 - vt * 22 + 4, text="蒼", font=("Microsoft JhengHei UI", 44, "bold"), fill="#06142E")
                c.create_text(tx, ty - 115 - vt * 22, text="蒼", font=("Microsoft JhengHei UI", 44, "bold"), fill="#33E6FF")

                # Gravitational pull rings shrinking inward
                for ri in range(3):
                    rr = max(6, int((160 - ri * 38) * (1.0 - prog * 0.72)))
                    col = ("#0066FF", "#33D6FF", "#E6FFFF")[ri]
                    c.create_oval(tx - rr, ty - rr, tx + rr, ty + rr, outline=col, width=max(2, int(6 * (1 - prog * 0.5))))

                # Swirling pixel debris pulled INTO the singularity
                for d in debris:
                    r = d["r0"] * max(0.05, 1.0 - prog * 1.15)
                    ang = d["ang"] + d["spin"] * vt
                    dx = tx + math.cos(ang) * r
                    dy = ty + math.sin(ang) * r
                    sz = max(2, int(d["sz"] * (1.0 - prog * 0.6)))
                    c.create_rectangle(dx - sz, dy - sz, dx + sz, dy + sz, fill=d["col"], outline="")

                # Core blue singularity sphere
                cr = int(34 * (1.0 - prog * 0.5) + math.sin(vt * 45) * 4)
                if cr > 4:
                    c.create_oval(tx - cr - 10, ty - cr - 10, tx + cr + 10, ty + cr + 10, fill="#0077FF", outline="")
                    c.create_oval(tx - cr, ty - cr, tx + cr, ty + cr, fill="#5CEEFF", outline="#FFFFFF", width=3)
                    c.create_oval(tx - cr // 2, ty - cr // 2, tx + cr // 2, ty + cr // 2, fill="#FFFFFF", outline="")

        self._add_effect({"start": time.perf_counter(), "duration": 0.94, "draw": draw})

    # ------------------------------------------------------------------
    # 2. 雙擊：術式反轉「赫」(Red) — Repulsive crimson blast & shockwaves
    # ------------------------------------------------------------------
    def play_red(self, ox: int, oy: int, tx: int, ty: int) -> None:
        ox, oy = self._to_local(ox, oy)
        tx, ty = self._to_local(tx, ty)
        shards = [
            {
                "ang": random.uniform(0, math.tau),
                "spd": random.uniform(260, 880),
                "sz": random.choice([6, 9, 13, 17]),
                "col": random.choice(["#FFFFFF", "#FF3355", "#CC0022", "#33040C"]),
            }
            for _ in range(48)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            travel = 0.22
            if t < travel:
                p = t / travel
                rx = ox + (tx - ox) * p
                ry = oy + (ty - oy) * p
                c.create_line(ox, oy, rx, ry, fill="#CC0022", width=16)
                c.create_line(ox, oy, rx, ry, fill="#FF6680", width=8)
                c.create_line(ox, oy, rx, ry, fill="#FFFFFF", width=3)
                c.create_oval(rx - 22, ry - 22, rx + 22, ry + 22, fill="#FF1E42", outline="#FFFFFF", width=4)
            else:
                bt = t - travel
                fade = max(0.0, 1.0 - bt / 0.72)
                c.create_text(tx + 4, ty - 135 - bt * 24 + 4, text="赫", font=("Microsoft JhengHei UI", 48, "bold"), fill="#1F0207")
                c.create_text(tx, ty - 135 - bt * 24, text="赫", font=("Microsoft JhengHei UI", 48, "bold"), fill="#FF2247")

                # Violent repulsive shockwave rings blasting OUTWARD
                for ri in range(3):
                    rt = bt - ri * 0.06
                    if 0.0 < rt < 0.65:
                        rad = 24 + rt * 720
                        w = max(2, int(14 * (1.0 - rt / 0.65)))
                        col = ("#FFFFFF", "#FF2E52", "#990822")[ri]
                        c.create_oval(tx - rad, ty - rad, tx + rad, ty + rad, outline=col, width=w)

                if bt < 0.24:
                    cr = int(52 * (1.0 - bt / 0.24))
                    c.create_oval(tx - cr, ty - cr, tx + cr, ty + cr, fill="#FFF0F3", outline="#FF1E42", width=6)

                for sh in shards:
                    sx = tx + math.cos(sh["ang"]) * sh["spd"] * bt
                    sy = ty + math.sin(sh["ang"]) * sh["spd"] * bt
                    sz = max(2, int(sh["sz"] * fade))
                    if sz > 2:
                        c.create_rectangle(sx - sz, sy - sz, sx + sz, sy + sz, fill=sh["col"], outline="")

        self._add_effect({"start": time.perf_counter(), "duration": 0.96, "draw": draw})

    # ------------------------------------------------------------------
    # 3. 獨立大招：蓄力吟唱 虛式「茈」(Chanted 200% Hollow Purple!)
    #    咒詞：九綱 → 偏光 → 烏與聲明 → 表裡之間 → 虛式「茈」
    # ------------------------------------------------------------------
    def play_hollow_purple(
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
            ltx, lty = self._to_local(target_x, target_y)
            beam_ang = math.atan2(lty - origin_y, ltx - origin_x)
        else:
            beam_ang = math.pi if origin_x > self.sw * 0.55 else 0.0
        b_dx, b_dy = math.cos(beam_ang), math.sin(beam_ang)

        chants = [
            (0.08, "九  綱", "#5CEEFF", "chant_1"),
            (0.62, "偏  光", "#FF5577", "chant_2"),
            (1.16, "烏 與 聲 明", "#D980FF", "chant_3"),
            (1.72, "表 裡 之 間", "#FFFFFF", "chant_4"),
        ]

        void_shards = [
            {
                "ang": random.uniform(0, math.tau),
                "spd": random.uniform(220, 1220),
                "sz": random.choice([6, 9, 13, 18]),
                "col": random.choice(["#FFFFFF", "#E0A3FF", "#B833FF", "#6A0DAD", "#1B042E"]),
            }
            for _ in range(145)
        ]

        triggered: set[str] = set()

        def emit(name: str) -> None:
            if name not in triggered:
                triggered.add(name)
                if on_phase:
                    on_phase(name)

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            shake_x = 0
            shake_y = 0
            if 3.00 <= t <= 4.45:
                shake_x = random.randint(-15, 15)
                shake_y = random.randint(-15, 15)

            bar_h = 66
            if t < 0.25:
                bh = int(bar_h * (t / 0.25))
            elif t > 5.35:
                bh = int(bar_h * max(0.0, (5.80 - t) / 0.45))
            else:
                bh = bar_h

            # Stage 0 & 1: Chanting & 蒼 + 赫 Fusion (0.00 - 3.00s)
            if t <= 3.00:
                emit("purple_charge")

                # Display canonical chants accumulating dramatically
                for idx, (ct0, text, col, phase_id) in enumerate(chants):
                    if t >= ct0:
                        emit(phase_id)
                        if t < 2.45:
                            cy_ch = int(self.sh * 0.16) + idx * 54
                            cx_ch = cx + ((-180 if idx % 2 == 0 else 180) if t < 2.2 else 0)
                            c.create_rectangle(cx_ch - 155, cy_ch - 22, cx_ch + 155, cy_ch + 22, fill="#120422", outline=col, width=3)
                            c.create_text(cx_ch, cy_ch, text=f"『 {text} 』", font=("Microsoft JhengHei UI", 22, "bold"), fill=col)

                if t >= 2.25:
                    bx, by = cx, int(self.sh * 0.17)
                    c.create_rectangle(bx - 290, by - 54, bx + 290, by + 54, fill="#140424", outline="#C84DFF", width=4)
                    c.create_text(bx, by - 20, text="九綱・偏光・烏與聲明・表裡之間", font=("Microsoft JhengHei UI", 13, "bold"), fill="#E6B8FF")
                    c.create_text(bx, by + 16, text="虛  式  ・  茈", font=("Microsoft JhengHei UI", 36, "bold"), fill="#D966FF")

                prog = t / 3.00
                sep = int(240 * max(0.0, (1.0 - prog) ** 1.25))
                ang = prog * math.pi * 4.2
                bx_o = origin_x + math.cos(ang) * sep
                by_o = origin_y + math.sin(ang) * sep
                rx_o = origin_x - math.cos(ang) * sep
                ry_o = origin_y - math.sin(ang) * sep
                r_orb = int(30 + prog * 18)
                if prog < 0.78:
                    c.create_oval(bx_o - r_orb, by_o - r_orb, bx_o + r_orb, by_o + r_orb, fill="#33E6FF", outline="#FFFFFF", width=4)
                    c.create_oval(rx_o - r_orb, ry_o - r_orb, rx_o + r_orb, ry_o + r_orb, fill="#FF2247", outline="#FFFFFF", width=4)
                else:
                    pr = int(46 + (prog - 0.78) * 320)
                    c.create_oval(origin_x - pr - 18, origin_y - pr - 18, origin_x + pr + 18, origin_y + pr + 18, fill="#7B1FA2", outline="#E0A3FF", width=6)
                    c.create_oval(origin_x - pr, origin_y - pr, origin_x + pr, origin_y + pr, fill="#CC4DFF", outline="#FFFFFF", width=4)
                    c.create_oval(origin_x - pr // 2, origin_y - pr // 2, origin_x + pr // 2, origin_y + pr // 2, fill="#FFFFFF", outline="")

            # Stage 2: Colossal 200% Hollow Purple Erasure Beam (aimed straight at Sukuna if coexisting!)
            if t >= 3.00:
                emit("purple_boom")
                bt = t - 3.00
                fade = max(0.0, 1.0 - bt / 2.80)
                beam_len = max(self.sw, self.sh) * 1.4
                ex = origin_x + b_dx * beam_len + shake_x
                ey = origin_y + b_dy * beam_len + shake_y
                sx0 = origin_x + shake_x
                sy0 = origin_y + shake_y

                expand = min(1.0, bt / 0.16)
                beam_w = int((self.sh * 0.44) * expand * (0.25 + 0.75 * fade))
                if beam_w > 10:
                    c.create_line(sx0, sy0, ex, ey, fill="#4A0080", width=beam_w, capstyle="round")
                    c.create_line(sx0, sy0, ex, ey, fill="#9D1BFF", width=int(beam_w * 0.74), capstyle="round")
                    c.create_line(sx0, sy0, ex, ey, fill="#E080FF", width=int(beam_w * 0.44), capstyle="round")
                    if bt < 1.35:
                        c.create_line(sx0, sy0, ex, ey, fill="#FFFFFF", width=max(6, int(beam_w * 0.20)), capstyle="round")

                travel_dist = min(beam_len * 0.65, bt * 1550)
                sphere_x = sx0 + b_dx * travel_dist
                sphere_y = sy0 + b_dy * travel_dist
                sr = int(150 * expand * (0.35 + 0.65 * fade))
                if sr > 10:
                    c.create_oval(sphere_x - sr - 20, sphere_y - sr - 20, sphere_x + sr + 20, sphere_y + sr + 20, fill="#6A0DAD", outline="#E599FF", width=8)
                    c.create_oval(sphere_x - sr, sphere_y - sr, sphere_x + sr, sphere_y + sr, fill="#D55CFF", outline="#FFFFFF", width=5)
                    c.create_oval(sphere_x - sr // 2, sphere_y - sr // 2, sphere_x + sr // 2, sphere_y + sr // 2, fill="#FFFFFF", outline="")

                for ri in range(4):
                    rt = bt - ri * 0.08
                    if 0.0 < rt < 1.45:
                        rad = rt * max(self.sw, self.sh) * 0.95
                        col = ("#FFFFFF", "#E080FF", "#9D1BFF", "#4A0080")[ri]
                        c.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, outline=col, width=max(2, int(16 * (1 - rt / 1.45))))

                for sh in void_shards:
                    sx = cx + math.cos(sh["ang"]) * sh["spd"] * bt
                    sy = cy + math.sin(sh["ang"]) * sh["spd"] * bt
                    sz = max(2, int(sh["sz"] * fade))
                    if sz > 2:
                        c.create_rectangle(sx - sz, sy - sz, sx + sz, sy + sz, fill=sh["col"], outline="")

                if bt < 2.15:
                    ty_text = int(self.sh * 0.22) + shake_y
                    c.create_text(cx + 5, ty_text + 5, text="虛 式 ・ 茈", font=("Microsoft JhengHei UI", 60, "bold"), fill="#1A0033")
                    c.create_text(cx, ty_text, text="虛 式 ・ 茈", font=("Microsoft JhengHei UI", 60, "bold"), fill="#F0CCFF")

            if bh > 0:
                c.create_rectangle(0, 0, self.sw, bh, fill="#0D0318", outline="")
                c.create_line(0, bh, self.sw, bh, fill="#C84DFF", width=3)
                c.create_rectangle(0, self.sh - bh, self.sw, self.sh, fill="#0D0318", outline="")
                c.create_line(0, self.sh - bh, self.sw, self.sh - bh, fill="#C84DFF", width=3)

        self._add_effect({"start": time.perf_counter(), "duration": 5.80, "draw": draw, "on_done": on_complete})

    def play_bleed_effect(self, get_pos: Callable[[], tuple[int, int]], duration: float = 5.0) -> None:
        """Comical 32-bit pixel-art blood droplets spraying & dripping for 5s during Gojo 2.5 defeat."""
        drops: list[dict] = []
        last_spawn = [0.0]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            gx, gy = self._to_local(*get_pos())
            if t - last_spawn[0] >= 0.08 and t < duration - 0.3:
                last_spawn[0] = t
                for _ in range(3):
                    drops.append(
                        {
                            "t0": t,
                            "x": gx + random.uniform(-24, 24),
                            "y": gy + random.uniform(-10, 18),
                            "vx": random.uniform(-95, 95),
                            "vy": random.uniform(-140, -30),
                            "sz": random.choice([4, 6, 8]),
                            "col": random.choice(["#FF1A3C", "#C80824", "#8A0418"]),
                        }
                    )
            drops[:] = [d for d in drops if t - d["t0"] <= 0.75]
            for d in drops:
                dt = t - d["t0"]
                dx = d["x"] + d["vx"] * dt
                dy = d["y"] + d["vy"] * dt + 420 * dt * dt
                sz = d["sz"]
                c.create_rectangle(dx - sz // 2, dy - sz // 2, dx + sz // 2, dy + sz // 2, fill=d["col"], outline="")

        self._add_effect({"start": time.perf_counter(), "duration": duration, "draw": draw})

    def play_infinity_barrier(self, get_pos: Callable[[], tuple[int, int]], duration: float = 1.15) -> None:
        """Passive 「無下限」 glowing blue barrier dome deflecting Sukuna's Dismantle/Cleave."""
        sparks = [
            {
                "ang": random.uniform(0, math.tau),
                "spd": random.uniform(140, 360),
                "sz": random.choice([4, 6, 8]),
                "col": random.choice(["#FFFFFF", "#66F2FF", "#1E90FF"]),
            }
            for _ in range(24)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            gx, gy = self._to_local(*get_pos())
            fade = max(0.0, 1.0 - t / duration)
            pulse = int(math.sin(t * 28.0) * 5)
            r_out = 96 + pulse
            r_in = 78 + pulse // 2

            # Shimmering sapphire-cyan Infinity dome
            c.create_oval(gx - r_out, gy - r_out, gx + r_out, gy + r_out, outline="#0077FF", width=max(2, int(9 * fade)))
            c.create_oval(gx - r_in, gy - r_in, gx + r_in, gy + r_in, outline="#5CEEFF", width=max(2, int(5 * fade)), dash=(10, 6))
            if t < 0.35:
                c.create_oval(gx - r_out - 8, gy - r_out - 8, gx + r_out + 8, gy + r_out + 8, outline="#FFFFFF", width=3)

            # Deflected sparks bouncing off the barrier edge
            if t < 0.55:
                for sp in sparks:
                    r_sp = r_out + sp["spd"] * t * 0.5
                    sx = gx + math.cos(sp["ang"]) * r_sp
                    sy = gy + math.sin(sp["ang"]) * r_sp
                    sz = max(2, int(sp["sz"] * (1.0 - t / 0.55)))
                    c.create_rectangle(sx - sz, sy - sz, sx + sz, sy + sz, fill=sp["col"], outline="")

            if t < 0.90:
                c.create_text(gx + 2, gy - r_out - 18 + 2, text="無 下 限", font=("Microsoft JhengHei UI", 16, "bold"), fill="#061A3A")
                c.create_text(gx, gy - r_out - 18, text="無 下 限", font=("Microsoft JhengHei UI", 16, "bold"), fill="#5CEEFF")

        self._add_effect({"start": time.perf_counter(), "duration": duration, "draw": draw})

    def play_teleport(self, old_x: int, old_y: int, new_x: int, new_y: int) -> None:
        """Limitless spatial-compression teleportation rings at departure and arrival across any monitor."""
        x1, y1 = self._to_local(old_x, old_y)
        x2, y2 = self._to_local(new_x, new_y)
        sparks = [
            {
                "ang": random.uniform(0, math.tau),
                "spd": random.uniform(110, 320),
                "sz": random.choice([4, 6, 8]),
                "col": random.choice(["#FFFFFF", "#5CEEFF", "#0088FF"]),
            }
            for _ in range(18)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            p = t / 0.42
            fade = max(0.0, 1.0 - p)
            # Contracting blue spatial-fold ring at departure point
            if t < 0.28:
                r1 = max(4, int(85 * (1.0 - t / 0.28)))
                c.create_oval(x1 - r1, y1 - r1, x1 + r1, y1 + r1, outline="#33E6FF", width=max(2, int(7 * (1.0 - t / 0.28))))
            # Brief spatial warp flash line connecting old -> new
            if t < 0.14:
                c.create_line(x1, y1, x2, y2, fill="#5CEEFF", width=3, dash=(12, 10))
            # Expanding crisp arrival ring + pixel sparkles at destination
            r2 = int(18 + p * 92)
            c.create_oval(x2 - r2, y2 - r2, x2 + r2, y2 + r2, outline="#5CEEFF", width=max(2, int(6 * fade)))
            if t < 0.22:
                c.create_oval(x2 - r2 // 2, y2 - r2 // 2, x2 + r2 // 2, y2 + r2 // 2, outline="#FFFFFF", width=3)
            for sp in sparks:
                sx = x2 + math.cos(sp["ang"]) * sp["spd"] * t
                sy = y2 + math.sin(sp["ang"]) * sp["spd"] * t
                sz = max(2, int(sp["sz"] * fade))
                c.create_rectangle(sx - sz, sy - sz, sx + sz, sy + sz, fill=sp["col"], outline="")

        self._add_effect({"start": time.perf_counter(), "duration": 0.42, "draw": draw})

    def play_honored_one(self, get_pos: Callable[[], tuple[int, int]], duration: float = 3.5) -> None:
        """Divine golden-white floating halo & ascending light rays for 「天上天下，唯我獨尊」."""
        motes = [
            {
                "x_off": random.uniform(-110, 110),
                "spd": random.uniform(45, 130),
                "sz": random.choice([4, 6, 8]),
                "col": random.choice(["#FFFFFF", "#FFF4B8", "#FFD740", "#99F3FF"]),
                "phase": random.uniform(0, 1.0),
            }
            for _ in range(28)
        ]

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            gx, gy = self._to_local(*get_pos())
            fade = min(1.0, t / 0.35) * max(0.0, 1.0 - max(0.0, t - (duration - 0.5)) / 0.5)
            # Soft golden heavenly halo behind Gojo
            r1 = int(95 + math.sin(t * 5.0) * 8)
            r2 = int(68 + math.cos(t * 6.0) * 6)
            if fade > 0.08:
                c.create_oval(gx - r1, gy - r1, gx + r1, gy + r1, outline="#FFD740", width=max(2, int(5 * fade)), dash=(12, 8))
                c.create_oval(gx - r2, gy - r2, gx + r2, gy + r2, outline="#FFF8D6", width=max(1, int(3 * fade)))
                # Subtle divine light rays
                for ri in range(6):
                    ang = ri * (math.tau / 6) + t * 0.45
                    c.create_line(
                        gx + math.cos(ang) * 45, gy + math.sin(ang) * 45,
                        gx + math.cos(ang) * 140, gy + math.sin(ang) * 140,
                        fill="#FFE680", width=max(1, int(3 * fade)),
                    )
                for m in motes:
                    cyc = (t * 0.45 + m["phase"]) % 1.0
                    mx = gx + m["x_off"]
                    my = gy + 90 - cyc * 210
                    sz = max(2, int(m["sz"] * fade))
                    c.create_rectangle(mx - sz // 2, my - sz // 2, mx + sz // 2, my + sz // 2, fill=m["col"], outline="")

        self._add_effect({"start": time.perf_counter(), "duration": duration, "draw": draw})

    # ------------------------------------------------------------------
    # 4. 長按：純領域展開「無量空處」(Holdable! Clean dissolve or clash result)
    # ------------------------------------------------------------------
    def play_void(
        self,
        origin_x: int,
        origin_y: int,
        on_phase: Callable[[str], None],
        on_complete: Callable[[], None],
        is_clash: bool = False,
        gojo_wins_clash: bool = True,
        clash_center: tuple[int, int] | None = None,
    ) -> Callable[[str], None]:
        """Pure holdable Unlimited Void, or Center-Overlapping Domain Clash at midpoint between both pets."""
        origin_x, origin_y = self._to_local(origin_x, origin_y)
        if clash_center is not None:
            cx, cy = self._to_local(*clash_center)
            cy = max(int(self.sh * 0.34), min(int(self.sh * 0.62), cy))
        else:
            cx = max(320, min(self.sw - 320, origin_x))
            cy = self.sh // 2

        stars = [
            {
                "ang": random.uniform(0, math.tau),
                "spd": random.uniform(220, 760),
                "len": random.uniform(25, 110),
                "col": random.choice(["#FFFFFF", "#70F0FF", "#8C7BFF", "#3399FF"]),
                "offset": random.uniform(0, 1.0),
            }
            for _ in range(95)
        ]

        triggered: set[str] = set()
        state: dict[str, object] = {"end_start": None, "outcome": "normal"}

        def emit(name: str) -> None:
            if name not in triggered:
                triggered.add(name)
                on_phase(name)

        eff_start = time.perf_counter()

        def draw(t: float, eff: dict) -> None:
            c = self.canvas
            es = state["end_start"]
            ending = isinstance(es, float) and t >= es
            et = (t - es) if ending else 0.0
            outcome = str(state["outcome"])

            # Center-overlapping Domain Clash: both Unlimited Void & Malevolent Shrine overlap & flicker in center screen!
            clash_show = True
            if is_clash and not ending:
                # Rapidly alternate dominance in center; near end, winner dominates more
                phase_wave = math.sin(t * 16.0)
                bias = min(0.85, max(0.0, (t - 2.6) / 2.0)) * (1.0 if gojo_wins_clash else -1.0)
                clash_show = (phase_wave + bias) >= -0.15

            shake_x = random.randint(-9, 9) if (0.05 <= t <= 0.45 or (is_clash and not ending and t > 0.6) or (ending and outcome == "lose" and et < 0.7)) else 0
            shake_y = random.randint(-9, 9) if (0.05 <= t <= 0.45 or (is_clash and not ending and t > 0.6) or (ending and outcome == "lose" and et < 0.7)) else 0

            bar_h = 68
            if t < 0.30:
                bh = int(bar_h * (t / 0.30))
            elif ending and et > (2.10 if outcome == "win" else 0.55):
                total_e = 2.60 if outcome == "win" else 0.95
                bh = int(bar_h * max(0.0, (total_e - et) / 0.40))
            else:
                bh = bar_h

            emit("void")
            if t >= 2.1 and not ending:
                emit("void_loop")

            # Draw Unlimited Void centered on screen (overlapping & clashing with Shrine during clash; sole survivor if winner!)
            if (not ending and clash_show) or (ending and outcome == "win" and et < 2.35) or (ending and outcome == "normal" and et < 1.25) or (ending and outcome == "lose" and et < 0.40):
                border_col = "#33E6FF" if int(t * 12) % 2 == 0 else "#1E4BFF"
                c.create_rectangle(0, 0, self.sw, self.sh, outline=border_col, width=28)

                if t < 1.3:
                    for ri in range(3):
                        rt = t - ri * 0.14
                        if 0 < rt < 1.1:
                            rad = rt * max(self.sw, self.sh) * 1.15
                            col = ("#FFFFFF", "#33E6FF", "#4B2BFF")[ri]
                            c.create_oval(origin_x - rad, origin_y - rad, origin_x + rad, origin_y + rad, outline=col, width=max(3, int(20 * (1 - rt / 1.1))))

                for st in stars:
                    cyc = (t * 0.65 + st["offset"]) % 1.0
                    r1 = 90 + cyc * max(self.sw, self.sh) * 0.72
                    r2 = r1 + st["len"] * (0.4 + cyc)
                    dx, dy = math.cos(st["ang"]), math.sin(st["ang"])
                    c.create_line(cx + dx * r1, cy + dy * r1, cx + dx * r2, cy + dy * r2, fill=st["col"], width=3 if cyc > 0.5 else 2)

                for ri in range(3):
                    rr = 220 + ri * 75 + int(math.sin(t * 5.0 + ri * 2.0) * 16)
                    c.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline="#4D94FF" if ri % 2 == 0 else "#A3F7FF", width=3, dash=(14, 10))

                if t >= 0.35:
                    c.create_image(cx + shake_x, cy + shake_y, image=self._void_photo, anchor="center")

                # Clashing shockwave rings erupting at center during overlap!
                if is_clash and not ending and t >= 0.5:
                    r_cl = 140 + int((t * 480) % 340)
                    c.create_oval(cx - r_cl, cy - r_cl, cx + r_cl, cy + r_cl, outline="#FFFFFF", width=6)
                    c.create_oval(cx - r_cl + 16, cy - r_cl + 16, cx + r_cl - 16, cy + r_cl - 16, outline="#33E6FF", width=4)

            if 0.15 <= t <= 2.35 and not ending:
                bx, by = cx + shake_x, int(self.sh * 0.16) + shake_y
                if is_clash:
                    c.create_rectangle(bx - 420, by - 56, bx + 420, by + 56, fill="#090716", outline="#FFFFFF", width=4)
                    c.create_text(bx, by - 22, text="領  域  對  決", font=("Microsoft JhengHei UI", 18, "bold"), fill="#FFFFFF")
                    c.create_text(bx - 165, by + 16, text="無量空處", font=("Microsoft JhengHei UI", 32, "bold"), fill="#5CEEFF")
                    c.create_text(bx, by + 16, text="VS", font=("Microsoft JhengHei UI", 26, "bold"), fill="#FFD036")
                    c.create_text(bx + 175, by + 16, text="伏魔御廚子", font=("Microsoft JhengHei UI", 32, "bold"), fill="#FF2247")
                else:
                    c.create_rectangle(bx - 370, by - 58, bx + 370, by + 58, fill="#060B1A", outline="#33E6FF", width=4)
                    c.create_text(bx, by - 22, text="領  域  展  開", font=("Microsoft JhengHei UI", 18, "bold"), fill="#B3F5FF")
                    c.create_text(bx + 3, by + 18, text="無  量  空  處", font=("Microsoft JhengHei UI", 38, "bold"), fill="#0A2852")
                    c.create_text(bx, by + 15, text="無  量  空  處", font=("Microsoft JhengHei UI", 38, "bold"), fill="#5CEEFF")

            if ending:
                if outcome == "win":
                    by = int(self.sh * 0.20)
                    c.create_rectangle(cx - 330, by - 54, cx + 330, by + 54, fill="#061229", outline="#33E6FF", width=4)
                    c.create_text(cx, by - 18, text="無 量 空 處  完 全 壓 制 ！", font=("Microsoft JhengHei UI", 16, "bold"), fill="#B3F5FF")
                    c.create_text(cx, by + 18, text="弱 い も ！ ( Y O A I M O )", font=("Microsoft JhengHei UI", 28, "bold"), fill="#5CEEFF")
                elif outcome == "lose" and et < 0.90:
                    for ci in range(8):
                        ang = ci * (math.tau / 8)
                        c.create_line(cx, cy, cx + math.cos(ang) * 650, cy + math.sin(ang) * 480, fill="#FF1E42", width=6)

            if bh > 0 and not (ending and outcome == "lose" and et > 0.35):
                c.create_rectangle(0, 0, self.sw, bh, fill="#050814", outline="")
                c.create_line(0, bh, self.sw, bh, fill="#33E6FF", width=3)
                c.create_rectangle(0, self.sh - bh, self.sw, self.sh, fill="#050814", outline="")
                c.create_line(0, self.sh - bh, self.sw, self.sh - bh, fill="#33E6FF", width=3)
                if state["end_start"] is None and t > 2.2 and not is_clash:
                    c.create_text(
                        cx, self.sh - bh // 2,
                        text="持續按住維持無量空處・放開左鍵解除領域（中鍵／Shift+左鍵：虛式・茈）",
                        font=("Microsoft JhengHei UI", 11, "bold"),
                        fill="#80F0FF",
                    )

        eff_dict = {
            "start": eff_start,
            "duration": float("inf"),
            "draw": draw,
            "on_done": on_complete,
        }
        self._add_effect(eff_dict)

        def release(outcome: str = "normal") -> None:
            if state["end_start"] is None:
                now_t = time.perf_counter() - eff_dict["start"]
                es = max(now_t, 1.8)
                state["end_start"] = es
                state["outcome"] = outcome
                eff_dict["duration"] = es + (2.6 if outcome == "win" else (0.95 if outcome == "lose" else 1.55))

        return release
