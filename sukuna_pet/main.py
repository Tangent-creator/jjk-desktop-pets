"""兩面宿儺桌寵 (Ryomen Sukuna Desktop Pet)

操作方式：
  - 單擊 (Single Click)  ：解 (Dismantle)
  - 雙擊 (Double Click)  ：捌 (Cleave)
  - 長按 (Long Press)    ：領域展開「伏魔御廚子」→ 收尾「竈・開」
  - 左鍵拖曳 (Drag)      ：移動宿儺位置
  - 右鍵選單 (Right Click)：切換散步、音效、縮放大小或手動施放招式
"""

from __future__ import annotations

import ctypes
import math
import os
import random
import subprocess
import sys
import time
import tkinter as tk
import webbrowser
from PIL import ImageTk

from arena import ArenaLink, get_virtual_screen, open_yuai_dj_youtube
from sound import CUSTOM_DIR, SoundBank
from sprites import CHROMA_KEY_HEX, load_sukuna_sprites
from vfx import VFXOverlay


def _enable_dpi_awareness() -> None:
    """Enable Per-Monitor DPI Awareness v2 so multi-monitor mixed DPI (e.g. 125% + 150%) aligns 1:1."""
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


class SukunaDesktopPet:
    DOUBLE_CLICK_MS = 260
    LONG_PRESS_MS = 550
    CHARGE_PREVIEW_MS = 180
    DRAG_THRESHOLD_PX = 7

    def __init__(self) -> None:
        _enable_dpi_awareness()

        self.root = tk.Tk()
        self.root.title("宿儺桌寵")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", CHROMA_KEY_HEX)
        self.root.configure(bg=CHROMA_KEY_HEX)

        self.pw = self.root.winfo_screenwidth()
        self.ph = self.root.winfo_screenheight()
        self.vx, self.vy, self.sw, self.sh = get_virtual_screen(self.root)

        self.pet_size = 185
        self.pad_top = 48  # Space for speech bubble above Sukuna's head
        self.pad_side = 28

        self.sprites: dict[str, ImageTk.PhotoImage] = {}
        self.canvas = tk.Canvas(
            self.root,
            bg=CHROMA_KEY_HEX,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.canvas.pack(fill="both", expand=True)

        self._rebuild_sprites(self.pet_size)

        # Initial placement: bottom-right area of primary monitor (slight random offset for multi-instance)
        offset = random.randint(-120, 40)
        self.x = max(self.vx, min(self.vx + self.sw - self.win_w, int(self.pw - self.win_w - 80 + offset)))
        self.y = max(self.vy, min(self.vy + self.sh - self.win_h, int(self.ph - self.win_h - 60 + offset // 3)))
        self.root.geometry(f"{self.win_w}x{self.win_h}+{self.x}+{self.y}")

        # Audio & Fullscreen VFX Overlay
        self.sound = SoundBank()
        self.vfx = VFXOverlay(self.root, on_raise_pet=self._lift_pet)
        self.arena = ArenaLink("sukuna")

        # State
        self.state = "idle"  # idle, walk, charge, dismantle, cleave, domain, fuga, laugh, know_place
        self.busy = False
        self.wander_var = tk.BooleanVar(value=True)
        self.sound_var = tk.BooleanVar(value=True)
        self.battle_var = tk.BooleanVar(value=True)

        # Speech bubble
        self.speech_text = ""
        self.speech_until = 0.0
        self.speech_color = "#FF2E52"

        # Gesture tracking
        self._press_x = 0
        self._press_y = 0
        self._win_start_x = 0
        self._win_start_y = 0
        self._press_time = 0.0
        self._dragging = False
        self._long_press_fired = False
        self._charging = False
        self._single_click_job: str | None = None
        self._long_press_job: str | None = None
        self._charge_preview_job: str | None = None
        self._pose_reset_job: str | None = None
        self._busy_failsafe_job: str | None = None
        self._domain_release_cb = None
        self._in_domain_clash = False
        self._blob_until = 0.0
        self._vel_x = 0.0
        self._vel_y = 0.0

        # Idle / wander animation timers
        self._anim_tick = 0
        self._walk_target_x: int | None = None
        self._next_wander = time.perf_counter() + random.uniform(4.0, 9.0)
        self._next_emote = time.perf_counter() + random.uniform(16.0, 28.0)
        self._last_arena_tick = 0.0

        # Bindings
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<Shift-ButtonPress-1>", lambda _e: self.trigger_summon_mahoraga())
        self.canvas.bind("<ButtonPress-2>", lambda _e: self.trigger_world_slash())
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<ButtonPress-3>", self._show_menu)
        self.root.protocol("WM_DELETE_WINDOW", self._quit)

        self._build_menu()
        self._say("小鬼，有什麼事？", duration=2.6, color="#FF4A6B")
        self._animate()

    def _quit(self) -> None:
        self.arena.send_master_died()
        self.arena.cleanup()
        self.root.destroy()

    def _lift_pet(self) -> None:
        try:
            self.root.lift()
            self.root.attributes("-topmost", True)
        except Exception:
            pass

    def _rebuild_sprites(self, size: int) -> None:
        self.pet_size = size
        raw = load_sukuna_sprites(size)
        self.sprites = {k: ImageTk.PhotoImage(v) for k, v in raw.items()}
        sample = next(iter(raw.values()))
        self.sprite_w, self.sprite_h = sample.size
        self.win_w = self.sprite_w + self.pad_side * 2
        self.win_h = self.sprite_h + self.pad_top + 14
        self.canvas.configure(width=self.win_w, height=self.win_h)
        if hasattr(self, "x"):
            self.x = max(self.vx, min(self.vx + self.sw - self.win_w, self.x))
            self.y = max(self.vy, min(self.vy + self.sh - self.win_h, self.y))
            self.root.geometry(f"{self.win_w}x{self.win_h}+{self.x}+{self.y}")

    def _build_menu(self) -> None:
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="單擊：解 (Dismantle)", command=self.trigger_dismantle)
        self.menu.add_command(label="雙擊：捌 (Cleave)", command=self.trigger_cleave)
        self.menu.add_command(label="中鍵：蓄力吟唱「空間斬」", command=self.trigger_world_slash)
        self.menu.add_command(label="Shift+左鍵：召喚「魔虛羅」(最多1隻)", command=self.trigger_summon_mahoraga)
        self.menu.add_command(label="長按：伏魔御廚子 → 竈開", command=self.trigger_domain)
        self.menu.add_separator()
        self.menu.add_command(label="待機演出：狂笑", command=self.trigger_laugh)
        self.menu.add_command(label="待機演出：認清你的位置，蠢貨", command=self.trigger_know_place)
        self.menu.add_separator()
        self.menu.add_checkbutton(label="宿儺 vs 五條悟 自動互打", variable=self.battle_var, command=self._toggle_battle)
        self.menu.add_command(label="YouTube 播放「雨愛 DJ版」", command=open_yuai_dj_youtube)
        self.menu.add_separator()
        self.menu.add_checkbutton(label="自由散步模式", variable=self.wander_var)
        self.menu.add_checkbutton(label="開啟音效", variable=self.sound_var, command=self._toggle_sound)
        self.menu.add_command(label="去 MyInstants 下載宿儺動畫原聲", command=self._open_soundboard_web)
        self.menu.add_command(label="開啟原聲資料夾 (放入 mp3/wav)", command=self._open_custom_sfx_dir)
        self.menu.add_command(label="重新載入音效", command=self._reload_sound)

        size_menu = tk.Menu(self.menu, tearoff=0)
        size_menu.add_command(label="小 (140px)", command=lambda: self._rebuild_sprites(140))
        size_menu.add_command(label="中 (185px)", command=lambda: self._rebuild_sprites(185))
        size_menu.add_command(label="大 (240px)", command=lambda: self._rebuild_sprites(240))
        self.menu.add_cascade(label="桌寵大小", menu=size_menu)

        self.menu.add_separator()
        self.menu.add_command(label="離開宿儺桌寵", command=self._quit)

    def _toggle_sound(self) -> None:
        self.sound.enabled = self.sound_var.get()

    def _toggle_battle(self) -> None:
        self.arena.battle_enabled = self.battle_var.get()

    def _open_soundboard_web(self) -> None:
        try:
            webbrowser.open("https://www.myinstants.com/en/search/?name=sukuna")
        except Exception:
            pass

    def _open_custom_sfx_dir(self) -> None:
        try:
            os.startfile(CUSTOM_DIR)
        except Exception:
            pass

    def _reload_sound(self) -> None:
        self.sound.reload()
        self._say("音效已重新載入！", duration=1.5, color="#FF4A6B")

    def _show_menu(self, event: tk.Event) -> None:
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _say(self, text: str, duration: float = 1.6, color: str = "#FF2E52") -> None:
        self.speech_text = text
        self.speech_until = time.perf_counter() + duration
        self.speech_color = color

    def _center_screen(self) -> tuple[int, int]:
        try:
            rx = self.root.winfo_rootx()
            ry = self.root.winfo_rooty()
            return (rx + self.win_w // 2, ry + self.pad_top + self.sprite_h // 2)
        except Exception:
            return (self.x + self.win_w // 2, self.y + self.pad_top + self.sprite_h // 2)

    # ------------------------------------------------------------------
    # Input Gesture Handling: Single-Click / Double-Click / Long-Press / Drag
    # ------------------------------------------------------------------
    def _cancel_job(self, attr: str) -> None:
        job = getattr(self, attr)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except Exception:
                pass
            setattr(self, attr, None)

    def _is_defeated(self) -> bool:
        return time.perf_counter() < self._blob_until

    def _on_press(self, event: tk.Event) -> None:
        # Support Shift+Left-Click even when CapsLock/NumLock modifier bits are active
        if event.state & 0x0001:
            self.trigger_summon_mahoraga()
            return
        # If Sukuna is currently in defeated 宿坨 (blob) form, clicking spits out a Sukuna finger!
        if self._is_defeated():
            cx, cy = self._center_screen()
            self.vfx.play_finger_spit(cx, cy)
            self._say(random.choice(["嘔…！吐出手指了！", "別戳宿坨了！還我手指！", "噗嚕…宿儺的手指+1"]), duration=1.5, color="#FF4A6B")
            return

        self._press_x = event.x_root
        self._press_y = event.y_root
        self._win_start_x = self.x
        self._win_start_y = self.y
        self._press_time = time.perf_counter()
        self._dragging = False
        self._long_press_fired = False
        self._charging = False
        self._walk_target_x = None

        if not self.busy:
            self._cancel_job("_charge_preview_job")
            self._cancel_job("_long_press_job")
            self._charge_preview_job = self.root.after(self.CHARGE_PREVIEW_MS, self._start_charge_preview)
            self._long_press_job = self.root.after(self.LONG_PRESS_MS, self._on_long_press_fired)

    def _start_charge_preview(self) -> None:
        self._charge_preview_job = None
        if not self._dragging and not self._long_press_fired and not self.busy and not self._is_defeated():
            self._charging = True
            self.state = "charge"
            self._say("領域展開…", duration=0.8, color="#FF2E52")

    def _on_long_press_fired(self) -> None:
        self._long_press_job = None
        if self._dragging or self.busy or self._is_defeated():
            return
        self._long_press_fired = True
        self._charging = False
        self._cancel_job("_single_click_job")
        self.trigger_domain(hold_mode=True)

    def _on_motion(self, event: tk.Event) -> None:
        dx = event.x_root - self._press_x
        dy = event.y_root - self._press_y
        if not self._dragging and math.hypot(dx, dy) >= self.DRAG_THRESHOLD_PX:
            self._dragging = True
            self._charging = False
            self._cancel_job("_charge_preview_job")
            self._cancel_job("_long_press_job")
            self._cancel_job("_single_click_job")
            if not self.busy:
                self.state = "idle"

        if self._dragging:
            self.x = max(self.vx - 20, min(self.vx + self.sw - self.win_w + 20, self._win_start_x + dx))
            self.y = max(self.vy - 20, min(self.vy + self.sh - self.win_h + 20, self._win_start_y + dy))
            self.root.geometry(f"+{self.x}+{self.y}")

    def _on_release(self, event: tk.Event) -> None:
        if time.perf_counter() < self._blob_until:
            return
        self._cancel_job("_charge_preview_job")
        self._cancel_job("_long_press_job")
        was_charging = self._charging
        self._charging = False

        if self._dragging or self._long_press_fired:
            self._dragging = False
            if self._long_press_fired and not self._in_domain_clash and self._domain_release_cb is not None:
                self._release_domain()
            return

        if was_charging and not self.busy:
            self.state = "idle"

        if self.busy:
            return

        if self._single_click_job is not None:
            self._cancel_job("_single_click_job")
            self.trigger_cleave()
        else:
            self._single_click_job = self.root.after(self.DOUBLE_CLICK_MS, self._fire_single_click)

    def _fire_single_click(self) -> None:
        self._single_click_job = None
        if not self.busy:
            self.trigger_dismantle()

    # ------------------------------------------------------------------
    # Techniques: 解 / 捌 (instant random-position strike) / 伏魔御廚子 + 竈開
    # ------------------------------------------------------------------
    def _schedule_pose_reset(self, delay_ms: int) -> None:
        self._cancel_job("_pose_reset_job")

        def _reset() -> None:
            self._pose_reset_job = None
            if not self.busy:
                self.state = "idle"

        self._pose_reset_job = self.root.after(delay_ms, _reset)

    def _random_target(self, margin_x: int = 180, margin_y: int = 160) -> tuple[int, int]:
        tx = random.randint(self.vx + margin_x, max(self.vx + margin_x + 10, self.vx + self.sw - margin_x))
        ty = random.randint(self.vy + margin_y, max(self.vy + margin_y + 10, self.vy + self.sh - margin_y))
        return tx, ty

    def trigger_laugh(self) -> None:
        if self.busy or self._is_defeated():
            return
        self._walk_target_x = None
        self.state = "laugh"
        self.sound.play("laugh")
        self.vfx.play_emote_aura(self._center_screen, duration=3.2)
        self._say("哈哈哈！有趣，實在太有趣了！", duration=3.2, color="#FF1E42")
        self._schedule_pose_reset(3250)

    def trigger_know_place(self) -> None:
        if self.busy or self._is_defeated():
            return
        self._walk_target_x = None
        self.state = "know_place"
        self.sound.play("know_place")
        self.vfx.play_emote_aura(self._center_screen, duration=4.2)
        self._say("認清你的位置，蠢貨。", duration=4.2, color="#FF3B5C")
        self._schedule_pose_reset(4250)

    def trigger_dismantle(
        self,
        target: tuple[int, int] | None = None,
        target_id: str | None = None,
        quote: str = "「解」",
    ) -> None:
        if self.busy or self._is_defeated():
            return
        self.state = "dismantle"
        self._say(quote, duration=0.95, color="#FF3B5C")
        self.sound.play("dismantle")
        cx, cy = self._center_screen()
        if target is None:
            opp = self.arena.get_opponent_target(cx, cy)
            if opp is not None:
                target_id, tx, ty = opp
            else:
                tx, ty = self._random_target(160, 140)
        else:
            tx, ty = target
        self.vfx.play_dismantle(cx, cy, tx, ty)
        if target_id is not None:
            tid = target_id
            self.root.after(200, lambda: self.arena.send_slash_hit("dismantle", target_id=tid))
        self._schedule_pose_reset(650)

    def trigger_cleave(
        self,
        target: tuple[int, int] | None = None,
        target_id: str | None = None,
        quote: str = "「捌」",
    ) -> None:
        if self.busy or self._is_defeated():
            return
        self.state = "cleave"
        self._say(quote, duration=1.05, color="#FF1E42")
        self.sound.play("cleave")
        cx, cy = self._center_screen()
        if target is None:
            opp = self.arena.get_opponent_target(cx, cy)
            if opp is not None:
                target_id, tx, ty = opp
            else:
                tx, ty = self._random_target(220, 200)
        else:
            tx, ty = target
        self.vfx.play_cleave(cx, cy, tx, ty)
        if target_id is not None:
            tid = target_id
            self.root.after(240, lambda: self.arena.send_slash_hit("cleave", target_id=tid))
        self._schedule_pose_reset(950)

    def trigger_summon_mahoraga(self) -> None:
        """Shift + Left-Click: Vertical stacked-fist Ten Shadows summon for Mahoraga (max 1 alive)."""
        if self.busy or self._is_defeated():
            return
        if self.arena.is_mahoraga_alive():
            self._say("魔虛羅已經在場上了！", duration=1.8, color="#FFD23F")
            return

        # Locate sibling mahoraga_pet/main.py
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        maho_main = os.path.join(base_dir, "mahoraga_pet", "main.py")
        if not os.path.exists(maho_main):
            self._say("找不到魔虛羅檔案！", duration=1.8, color="#FF2E52")
            return

        self.busy = True
        self.state = "summon"
        self._walk_target_x = None
        self._say("布瑠部由良由良…八握劍 異戒神將 魔虛羅！", duration=3.4, color="#FFD23F")

        cx, cy = self._center_screen()
        # Spawn right beside Sukuna (on the side with more space)
        spawn_x = cx - 210 if (cx - 260) >= self.vx else cx + 210
        spawn_y = cy

        def _spawn() -> None:
            py_exe = sys.executable
            pyw = py_exe.replace("python.exe", "pythonw.exe")
            exe = pyw if os.path.exists(pyw) else py_exe
            try:
                subprocess.Popen(
                    [exe, maho_main, "--summoned-by", self.arena.id, "--spawn-x", str(spawn_x), "--spawn-y", str(spawn_y)],
                    cwd=os.path.dirname(maho_main),
                )
            except Exception:
                pass

        def _finish_summon() -> None:
            self._busy_failsafe_job = None
            self.busy = False
            if not self._is_defeated():
                self.state = "idle"

        self.root.after(120, _spawn)
        # Lock all Sukuna skills and hold stacked-fist pose until Mahoraga's full entrance finishes!
        self._cancel_job("_busy_failsafe_job")
        self._busy_failsafe_job = self.root.after(3550, _finish_summon)

    def trigger_world_slash(self) -> None:
        if self.busy or time.perf_counter() < self._blob_until:
            return
        self.busy = True
        self._walk_target_x = None
        self.state = "charge"
        self._say("『龍鱗』…", duration=0.8, color="#FF4D6D")
        self.sound.play("world_slash")
        cx, cy = self._center_screen()
        opp = self.arena.get_opponent_target(cx, cy)
        target_id, tx, ty = opp if opp is not None else (None, None, None)

        self._cancel_job("_busy_failsafe_job")

        def _failsafe() -> None:
            self._busy_failsafe_job = None
            if self.busy:
                self.busy = False
                self.state = "idle"

        self._busy_failsafe_job = self.root.after(5500, _failsafe)

        def on_phase(phase: str) -> None:
            if phase == "chant_1":
                self._say("『龍鱗』", duration=0.7, color="#FF4D6D")
            elif phase == "chant_2":
                self._say("『反發』", duration=0.7, color="#FF1E42")
            elif phase == "chant_3":
                self._say("『成對流星』", duration=0.8, color="#FFFFFF")
            elif phase == "ws_slash":
                self.state = "dismantle"
                self._say("斬斷世界之「解」！！", duration=2.0, color="#FF1E42")
                if target_id is not None:
                    self.arena.send_ultimate_defeat(target_id=target_id)
                if self.arena.is_mahoraga_alive():
                    self.arena.send_mahoraga_kill("world_slash")

        def on_done() -> None:
            self._cancel_job("_busy_failsafe_job")
            self.busy = False
            self.state = "idle"

        self.vfx.play_world_slash(cx, cy, target_x=tx, target_y=ty, on_phase=on_phase, on_complete=on_done)

    def _release_domain(self, shatter: bool = False) -> None:
        cb = self._domain_release_cb
        self._domain_release_cb = None
        if cb is not None:
            cb(shatter=shatter)
            if shatter:
                self._blob_until = time.perf_counter() + 5.0
                self.state = "blob"
                self.arena.send_master_died()
                self._say("咕嚕…變成宿坨了！(快點我吐手指)", duration=4.8, color="#FF4A6B")
            # Start safety failsafe only after release (so user can hold as long as they want!)
            self._cancel_job("_busy_failsafe_job")

            def _failsafe() -> None:
                self._busy_failsafe_job = None
                if self.busy:
                    self.busy = False
                    if time.perf_counter() >= self._blob_until:
                        self.state = "idle"

            self._busy_failsafe_job = self.root.after(6500, _failsafe)

    def trigger_domain(self, hold_mode: bool = False, clash: dict | None = None) -> None:
        if self.busy or self._is_defeated():
            return
        self.busy = True
        self._walk_target_x = None
        self.state = "domain"

        # If Gojo is alive and this isn't already a counter-clash, initiate a 4:6 Domain Clash!
        is_initiator = clash is None
        if is_initiator:
            clash = self.arena.start_domain_clash()
            open_yuai_dj_youtube()

        is_clash = clash is not None
        self._in_domain_clash = is_clash
        sukuna_wins = bool(is_clash and clash.get("winner") == "sukuna")
        self._say("領域對決・伏魔御廚子！" if is_clash else "領域展開・伏魔御廚子", duration=2.6, color="#FF1E42")
        self.sound.play("domain_open")
        if self.arena.is_mahoraga_alive():
            self.root.after(1400, lambda: self.arena.send_mahoraga_kill("domain"))
        cx, cy = self._center_screen()

        self._cancel_job("_busy_failsafe_job")

        def on_phase(phase: str) -> None:
            if phase == "domain_loop" and not is_clash:
                self.sound.play("domain_loop", loop=True)
            elif phase == "fuga_charge":
                self.state = "fuga"
                self._say("■ ・ 開 【竈】", duration=1.6, color="#FFB830")
                self.sound.play("fuga_full")
            elif phase == "fuga_boom":
                self.state = "fuga"
                self._say("灰飛煙滅吧！", duration=1.8, color="#FFD24C")

        def on_done() -> None:
            self._cancel_job("_busy_failsafe_job")
            self._domain_release_cb = None
            self._in_domain_clash = False
            self.busy = False
            if time.perf_counter() >= self._blob_until:
                self.state = "idle"
                if sukuna_wins:
                    self._say("頑張れ頑張れ！(Gambare!)", duration=3.0, color="#FF1E42")
                    self.sound.play("gambare")
                elif not is_clash:
                    self._say("呵，無趣。", duration=1.8, color="#FF5C77")

        clash_center = (int(clash["mid_x"]), int(clash["mid_y"])) if (is_clash and "mid_x" in clash) else None
        self._domain_release_cb = self.vfx.play_domain_and_fuga(
            cx, cy, on_phase=on_phase, on_complete=on_done,
            is_clash=is_clash, sukuna_wins_clash=sukuna_wins, clash_center=clash_center,
        )

        if is_clash and clash is not None:
            delay_ms = max(800, int((float(clash["resolve_at"]) - time.time()) * 1000))
            self.root.after(delay_ms, lambda: self._release_domain(shatter=(not sukuna_wins)))
        elif not hold_mode:
            self.root.after(5000, self._release_domain)

    # ------------------------------------------------------------------
    # Main Render & Idle/Walk Loop
    # ------------------------------------------------------------------
    def _tick_arena(self, now: float) -> None:
        if now - self._last_arena_tick < 0.55:
            return
        self._last_arena_tick = now
        cx, cy = self._center_screen()
        info = self.arena.heartbeat(cx, cy)

        # Erased completely by 300%+ Giant Mahoraga (works even if Gojo isn't present)!
        if self.arena.poll_erase_kill():
            self._say("可惡…居然被 300% 魔虛羅抹除了！？", duration=1.2, color="#FFE066")
            self.root.after(950, self._quit)
            return

        # Counter-expand Malevolent Shrine whenever ANY other Gojo or Sukuna opens a Domain!
        clash = self.arena.poll_domain_clash()
        if clash is not None and not self.busy and not self._is_defeated():
            self.trigger_domain(hold_mode=False, clash=clash)
            return

        if not info:
            return

        if info.get("just_met"):
            self._say("五條悟…凡夫！", duration=3.2, color="#FF1E42")
            return

        # Guaranteed defeat into 宿坨 (blob) if Gojo hit us with 200% Hollow Purple!
        if self.arena.poll_ultimate_defeat():
            self._blob_until = time.perf_counter() + 5.0
            self.state = "blob"
            self.arena.send_master_died()
            self._say("咕嚕…被茈炸成宿坨了！(快點我吐手指)", duration=4.8, color="#FF4A6B")
            return

        # Short-range pull (蒼) / knockback (赫) physics from Gojo!
        frc = self.arena.poll_force()
        if frc is not None and not self._dragging:
            dx = float(frc["x"]) - cx
            dy = float(frc["y"]) - cy
            dist = max(1.0, math.hypot(dx, dy))
            ux, uy = dx / dist, dy / dist
            if frc.get("kind") == "pull":
                # Pull Sukuna ~85px toward Gojo's Blue
                self._vel_x += ux * 16.0
                self._vel_y += uy * 6.0
                self._walk_target_x = None
                if not self.busy:
                    self._say("唔…「蒼」的引力！", duration=1.4, color="#33E6FF")
            elif frc.get("kind") == "push":
                # Knock Sukuna ~110px away from Gojo's Red
                self._vel_x -= ux * 21.0
                self._vel_y -= uy * 8.0
                self._walk_target_x = None
                if not self.busy:
                    self._say("嘖…「赫」的斥力！", duration=1.4, color="#FF3355")

        if not self.busy and not self._is_defeated() and not self._dragging and not self._charging:
            claimed = self.arena.try_claim_attack_turn(cooldown_sec=9.0)
            if claimed is not None:
                target_id, tx, ty = claimed
                if random.random() < 0.55:
                    self.trigger_dismantle(
                        target=(tx, ty),
                        target_id=target_id,
                        quote=random.choice(["五條悟，吃我「解」！", "凡夫，接招「解」！"]),
                    )
                else:
                    self.trigger_cleave(
                        target=(tx, ty),
                        target_id=target_id,
                        quote=random.choice(["把你切成 2.5！「捌」！", "五條悟！「捌」！"]),
                    )

    def _animate(self) -> None:
        now = time.perf_counter()
        self._anim_tick += 1
        self._tick_arena(now)

        # Apply damped pull (蒼) / knockback (赫) slide physics across all monitors
        if (abs(self._vel_x) > 0.4 or abs(self._vel_y) > 0.4) and not self._dragging:
            self.x = int(max(self.vx + 10, min(self.vx + self.sw - self.win_w - 10, self.x + self._vel_x)))
            self.y = int(max(self.vy + 10, min(self.vy + self.sh - self.win_h - 10, self.y + self._vel_y)))
            self.root.geometry(f"+{self.x}+{self.y}")
            self._vel_x *= 0.80
            self._vel_y *= 0.80
        else:
            self._vel_x = 0.0
            self._vel_y = 0.0

        # Autonomous wandering across ALL monitors when idle
        if (
            self.wander_var.get()
            and not self.busy
            and not self._dragging
            and not self._charging
            and self.state in ("idle", "walk")
        ):
            if self._walk_target_x is None and now >= self._next_wander:
                margin = 60
                self._walk_target_x = random.randint(
                    self.vx + margin, max(self.vx + margin + 10, self.vx + self.sw - self.win_w - margin)
                )
                self.state = "walk"
            elif self._walk_target_x is not None:
                diff = self._walk_target_x - self.x
                if abs(diff) <= 3:
                    self._walk_target_x = None
                    self.state = "idle"
                    self._next_wander = now + random.uniform(4.5, 10.0)
                else:
                    step = 3 if diff > 0 else -3
                    self.x += step
                    self.root.geometry(f"+{self.x}+{self.y}")

        # Automatic idle emote timer (狂笑 / 認清你的位置，蠢貨)
        if (
            now >= self._next_emote
            and not self.busy
            and not self._is_defeated()
            and not self._dragging
            and not self._charging
            and self.state in ("idle", "walk")
        ):
            self._next_emote = now + random.uniform(16.0, 28.0)
            if random.random() < 0.5:
                self.trigger_laugh()
            else:
                self.trigger_know_place()

        # Pick sprite frame + subtle breathing/walking bob
        bob_y = 0
        if now < self._blob_until:
            frame_key = "blob"
            bob_y = int(math.sin(self._anim_tick * 0.35) * 2)
        elif self.state == "blob":
            self.state = "idle"
            frame_key = "idle"
        elif self.state == "laugh":
            frame_key = "laugh"
            bob_y = -abs(int(math.sin(self._anim_tick * 0.85) * 6))
        elif self.state == "know_place":
            frame_key = "know_place"
            bob_y = int(math.sin(self._anim_tick * 0.22) * 2)
        elif self.state in ("dismantle", "cleave", "charge", "domain", "fuga", "summon"):
            frame_key = self.state
            bob_y = int(math.sin(self._anim_tick * 0.45) * 2)
        elif self.state == "walk":
            frame_key = "walk_1" if (self._anim_tick // 7) % 2 == 0 else "walk_2"
            bob_y = -abs(int(math.sin(self._anim_tick * 0.4) * 5))
        else:
            frame_key = "idle"
            bob_y = int(math.sin(self._anim_tick * 0.12) * 3)

        c = self.canvas
        c.delete("all")

        # Draw charge-up ring when user is holding down for long-press
        if self._charging:
            held = max(0.0, now - self._press_time)
            prog = min(1.0, held / (self.LONG_PRESS_MS / 1000.0))
            cx = self.win_w // 2
            cy = self.pad_top + self.sprite_h // 2
            r = int(self.pet_size * 0.47)
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#4A0814", width=6)
            c.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=90,
                extent=-int(360 * prog),
                style="arc",
                outline="#FF1E42",
                width=6,
            )

        # Draw Sukuna sprite
        img = self.sprites[frame_key]
        c.create_image(self.win_w // 2, self.pad_top + bob_y, image=img, anchor="n")

        # Draw speech bubble above Sukuna if active
        if self.speech_text and now < self.speech_until:
            bx = self.win_w // 2
            by = 22
            tw = max(72, len(self.speech_text) * 16 + 26)
            tw = min(tw, self.win_w - 6)
            c.create_rectangle(
                bx - tw // 2, by - 16, bx + tw // 2, by + 14,
                fill="#16060A",
                outline=self.speech_color,
                width=2,
            )
            c.create_text(
                bx, by - 1,
                text=self.speech_text,
                font=("Microsoft JhengHei UI", 10, "bold"),
                fill="#FFF2F4",
            )

        self.root.after(33, self._animate)

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    SukunaDesktopPet().run()
