"""八握劍 異戒神將 魔虛羅桌寵 (Mahoraga Desktop Pet)

操作方式：
  - 單擊左鍵：退魔之劍・揮劍釋放劍氣（攻擊最近角色；被宿儺召喚時只打五條悟）
  - 雙擊左鍵：自由泳突進靠近目標並斬擊！
  - 按住中鍵（滾輪）：法輪螺旋槳加速旋轉（按越久轉越快＋螺旋槳音效！）
  - 頭上法輪每 6.7 秒自動轉動一次，每轉一次體型增大 3%！
  - 左鍵拖曳：移動位置（支援多螢幕跨屏）
  - 被領域展開或中鍵大招擊中：播放死亡動畫（只剩法輪滾落在地後消失）
"""

from __future__ import annotations

import argparse
import ctypes
import math
import os
import random
import sys
import threading
import time
import tkinter as tk
import webbrowser
from PIL import ImageTk

from arena import ArenaLink, get_virtual_screen
from sound import CUSTOM_DIR, MahoragaSoundBank
from sprites import CHROMA_KEY_HEX, load_mahoraga_sprites
from vfx import MahoragaVFXOverlay


def _enable_dpi_awareness() -> None:
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


class MahoragaDesktopPet:
    DOUBLE_CLICK_MS = 260
    LONG_PRESS_MS = 360
    DRAG_THRESHOLD_PX = 7
    WHEEL_INTERVAL_SEC = 6.7
    GROWTH_RATE = 1.067  # +6.7% per wheel turn, NO UPPER LIMIT!

    def __init__(self, master: str | None = None, spawn_x: int | None = None, spawn_y: int | None = None) -> None:
        _enable_dpi_awareness()

        self.master = master  # summoner instance ID (e.g. "sukuna_12345") if summoned, else None
        self.root = tk.Tk()
        self.root.title("魔虛羅桌寵")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", CHROMA_KEY_HEX)
        self.root.configure(bg=CHROMA_KEY_HEX)

        self.pw = self.root.winfo_screenwidth()
        self.ph = self.root.winfo_screenheight()
        self.vx, self.vy, self.sw, self.sh = get_virtual_screen(self.root)

        self.base_size = 225  # Hulking towering titan size!
        self.growth_scale = 1.0
        self.adapt_count = 0
        self.pad_top = 86  # Space for speech bubble + floating rotating Dharma Wheel above head!
        self.pad_side = 36

        self.dead = False
        self.sprites: dict[str, ImageTk.PhotoImage] = {}
        self.wheel_frames: list[ImageTk.PhotoImage] = []
        self._rebuilding_sprites = False
        self._pending_rebuild_size: int | None = None
        self.canvas = tk.Canvas(
            self.root,
            bg=CHROMA_KEY_HEX,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.canvas.pack(fill="both", expand=True)

        self._rebuild_sprites(self.base_size)

        if spawn_x is not None and spawn_y is not None:
            self.x = max(self.vx, min(self.vx + self.sw - self.win_w, spawn_x - self.win_w // 2))
            self.y = max(self.vy, min(self.vy + self.sh - self.win_h, spawn_y - self.win_h // 2))
        else:
            self.x = int(self.pw // 2 - self.win_w // 2)
            self.y = int(self.ph - self.win_h - 60)
        self.root.geometry(f"{self.win_w}x{self.win_h}+{self.x}+{self.y}")

        self.sound = MahoragaSoundBank()
        self.vfx = MahoragaVFXOverlay(self.root, on_raise_pet=self._lift_pet)
        self.arena = ArenaLink("mahoraga", master=master)

        self.state = "idle"  # idle, walk, slash_r, slash_l, swim_r, swim_l
        self.dead = False
        self.wander_var = tk.BooleanVar(value=True)
        self.sound_var = tk.BooleanVar(value=True)
        self.auto_attack_var = tk.BooleanVar(value=True)

        self.speech_text = ""
        self.speech_until = 0.0
        self.speech_color = "#FFD23F"

        # Dharma Wheel rotation & middle-click propeller acceleration!
        self.wheel_angle = 0.0
        self._wheel_target_angle = 0.0
        self._next_auto_turn = time.perf_counter() + self.WHEEL_INTERVAL_SEC
        self._propeller_held = False
        self._propeller_speed = 0.0  # deg/sec
        self._propeller_accum_deg = 0.0
        self._propeller_tier = 0  # 0=off, 1=slow, 2=med, 3=fast

        # Freestyle / Butterfly-Stroke charge & high-speed dash state
        self._swim_target: tuple[int, int] | None = None
        self._swim_target_info: tuple[str, str] | None = None
        self._swim_charge_until = 0.0
        self._swim_launched = False
        self._swim_speed = 72.0
        self._swim_deadline = 0.0
        self._swim_splash_tick = 0
        self._vel_x = 0.0
        self._vel_y = 0.0

        # Gesture state
        self._press_x = 0
        self._press_y = 0
        self._win_start_x = 0
        self._win_start_y = 0
        self._dragging = False
        self._long_press_fired = False
        self._single_click_job: str | None = None
        self._long_press_job: str | None = None
        self._pose_reset_job: str | None = None
        self._spawn_time = time.perf_counter()
        self._master_missing_ticks = 0
        self._has_erased_someone = False
        self._last_erase_time = 0.0
        self._roar_triggered = False
        self._roar_until = 0.0

        self._anim_tick = 0
        self._walk_target_x: int | None = None
        self._next_wander = time.perf_counter() + random.uniform(4.0, 8.0)
        self._last_arena_tick = 0.0
        self._next_auto_attack = time.perf_counter() + random.uniform(7.5, 11.5)

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<ButtonPress-2>", self._on_middle_press)
        self.canvas.bind("<ButtonRelease-2>", self._on_middle_release)
        self.canvas.bind("<ButtonPress-3>", self._show_menu)
        self.root.protocol("WM_DELETE_WINDOW", self._quit)

        self._build_menu()
        # Anime-style Ten Shadows entrance animation right at Mahoraga's exact spawn position!
        self.root.withdraw()
        self.sound.play("summon")
        cx0 = self.x + self.win_w // 2
        cy0 = self.y + self.pad_top + self.sprite_h // 2

        def _reveal() -> None:
            if not self.dead:
                self.root.deiconify()
                self.root.geometry(f"{self.win_w}x{self.win_h}+{self.x}+{self.y}")
                self._lift_pet()
                if master and master.startswith("sukuna"):
                    self._say("宿儺召喚！目標：五條悟！", duration=3.0, color="#FFD23F")
                else:
                    self._say("八握劍 異戒神將 魔虛羅", duration=2.8, color="#FFD23F")

        self.vfx.play_entrance(cx0, cy0, on_reveal=_reveal)
        self._animate()

    def _quit(self) -> None:
        self.sound.stop()
        self.arena.cleanup()
        try:
            self.root.destroy()
        except Exception:
            pass

    def _lift_pet(self) -> None:
        if self.dead:
            return
        try:
            self.root.lift()
            self.root.attributes("-topmost", True)
        except Exception:
            pass

    def _apply_rebuilt_sprites(self, bodies: dict, wheels: list) -> None:
        if getattr(self, "dead", False):
            return
        old_bottom = (self.y + self.win_h) if hasattr(self, "win_h") else None
        old_cx = (self.x + self.win_w // 2) if hasattr(self, "win_w") else None

        self.sprites = {k: ImageTk.PhotoImage(v) for k, v in bodies.items()}
        self.wheel_frames = [ImageTk.PhotoImage(w) for w in wheels]
        sample = next(iter(bodies.values()))
        self.sprite_w, self.sprite_h = sample.size
        self.wheel_sz = wheels[0].size[0]
        self.pad_top = max(72, int(self.wheel_sz * 0.72) + 34)
        self.win_w = self.sprite_w + self.pad_side * 2
        self.win_h = self.sprite_h + self.pad_top + 14
        self.canvas.configure(width=self.win_w, height=self.win_h)

        if old_bottom is not None and old_cx is not None:
            # Keep feet planted on the ground as Mahoraga grows infinitely larger!
            max_x = max(self.vx, self.vx + self.sw - self.win_w)
            max_y = max(self.vy, self.vy + self.sh - self.win_h)
            self.x = max(self.vx - max(0, self.win_w - self.sw), min(max_x, old_cx - self.win_w // 2))
            self.y = max(self.vy - max(0, self.win_h - self.sh), min(max_y, old_bottom - self.win_h))
            self.root.geometry(f"{self.win_w}x{self.win_h}+{self.x}+{self.y}")

    def _rebuild_sprites(self, size: int) -> None:
        bodies, wheels = load_mahoraga_sprites(size)
        self._apply_rebuilt_sprites(bodies, wheels)

    def _request_sprite_rebuild(self, size: int) -> None:
        """Rebuild scaled sprites on a background thread so wheel turns NEVER stutter or block actions."""
        if self._rebuilding_sprites:
            self._pending_rebuild_size = size
            return
        self._rebuilding_sprites = True

        def _worker(target_px: int) -> None:
            try:
                bodies, wheels = load_mahoraga_sprites(target_px)
            except Exception:
                bodies, wheels = None, None

            def _finish() -> None:
                self._rebuilding_sprites = False
                if bodies is not None and wheels is not None and not self.dead:
                    self._apply_rebuilt_sprites(bodies, wheels)
                nxt = self._pending_rebuild_size
                self._pending_rebuild_size = None
                if nxt is not None and not self.dead:
                    self._request_sprite_rebuild(nxt)

            try:
                self.root.after(0, _finish)
            except Exception:
                self._rebuilding_sprites = False

        threading.Thread(target=_worker, args=(size,), daemon=True).start()

    def _grow_adaptation(self) -> None:
        """Each Dharma Wheel turn increases Mahoraga's size by +6.7% with NO upper limit (async, zero lag)!"""
        self.adapt_count += 1
        self.growth_scale *= self.GROWTH_RATE
        # Immediately tighten pending auto-attack timer as size increases (up to 3x frequency at 300%+)
        freq_mult = min(3.0, max(1.0, self.growth_scale))
        self._next_auto_attack = min(self._next_auto_attack, time.perf_counter() + 11.5 / freq_mult)
        new_px = int(self.base_size * self.growth_scale)
        self._request_sprite_rebuild(new_px)
        # 670% Passive: Apocalypse Roar — indiscriminately erases ALL opponents (even summoner Sukuna!)
        if self.growth_scale >= 6.7 and not self._roar_triggered and not self.dead:
            self._roar_triggered = True
            self.root.after(80, self.trigger_apocalypse_roar)

    def _build_menu(self) -> None:
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="單擊：退魔之劍・劍氣", command=self.trigger_sword_wave)
        self.menu.add_command(label="雙擊：澀谷蝶泳突進攻擊", command=self.trigger_freestyle_swim)
        self.menu.add_command(label="670% 被動：滅世怒吼（無差別抹除全場）", command=self.trigger_apocalypse_roar)
        self.menu.add_command(label="重置體型 (100%)", command=self._reset_growth)
        self.menu.add_separator()
        self.menu.add_checkbutton(label="自動攻擊最近目標", variable=self.auto_attack_var)
        self.menu.add_checkbutton(label="自由散步模式", variable=self.wander_var)
        self.menu.add_checkbutton(label="開啟音效", variable=self.sound_var, command=self._toggle_sound)
        self.menu.add_command(label="去 MyInstants 下載魔虛羅原聲", command=lambda: webbrowser.open("https://www.myinstants.com/en/search/?name=mahoraga"))
        self.menu.add_command(label="開啟原聲資料夾 (放入 summon.wav/mp3)", command=lambda: os.startfile(CUSTOM_DIR))
        self.menu.add_command(label="重新載入音效", command=self._reload_sound)
        self.menu.add_separator()
        self.menu.add_command(label="離開魔虛羅桌寵", command=self._quit)

    def _reload_sound(self) -> None:
        self.sound.reload()
        self._say("音效已重新載入！", duration=1.5, color="#FFD23F")

    def _reset_growth(self) -> None:
        self.growth_scale = 1.0
        self.adapt_count = 0
        self._roar_triggered = False
        self._rebuild_sprites(self.base_size)
        self._say("體型已重置！", duration=1.5, color="#FFD23F")

    def _toggle_sound(self) -> None:
        self.sound.enabled = self.sound_var.get()
        if not self.sound.enabled:
            self.sound.stop()

    def _show_menu(self, event: tk.Event) -> None:
        if self.dead:
            return
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _say(self, text: str, duration: float = 1.8, color: str = "#FFD23F") -> None:
        self.speech_text = text
        self.speech_until = time.perf_counter() + duration
        self.speech_color = color

    def _center_screen(self) -> tuple[int, int]:
        try:
            return (
                self.root.winfo_rootx() + self.win_w // 2,
                self.root.winfo_rooty() + self.pad_top + self.sprite_h // 2,
            )
        except Exception:
            return (self.x + self.win_w // 2, self.y + self.pad_top + self.sprite_h // 2)

    def _find_target(self) -> tuple[str | None, str | None, int, int]:
        cx, cy = self._center_screen()
        hit = self.arena.get_closest_target(
            cx,
            cy,
            ignore_id=self.master,
            ignore_kind="sukuna" if (self.master and self.master.startswith("sukuna")) else None,
        )
        if hit is not None:
            return hit[0], hit[1], hit[2], hit[3]
        # Random fallback target on screen
        tx = random.randint(self.vx + 180, max(self.vx + 190, self.vx + self.sw - 180))
        ty = random.randint(self.vy + 160, max(self.vy + 170, self.vy + self.sh - 160))
        return None, None, tx, ty

    # ------------------------------------------------------------------
    # Input Handlers: Click (Sword Wave), Double-Click (Freestyle Swim), Middle-Hold (Propeller!)
    # ------------------------------------------------------------------
    def _cancel_job(self, attr: str) -> None:
        job = getattr(self, attr)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except Exception:
                pass
            setattr(self, attr, None)

    def _on_press(self, event: tk.Event) -> None:
        if self.dead:
            return
        self._press_x = event.x_root
        self._press_y = event.y_root
        self._win_start_x = self.x
        self._win_start_y = self.y
        self._dragging = False
        self._long_press_fired = False
        self._cancel_job("_long_press_job")
        self._long_press_job = self.root.after(self.LONG_PRESS_MS, self._start_propeller_long_press)

    def _start_propeller_long_press(self) -> None:
        self._long_press_job = None
        if self.dead or self._dragging:
            return
        self._long_press_fired = True
        self._cancel_job("_single_click_job")
        self._propeller_held = True
        self._propeller_speed = max(self._propeller_speed, 240.0)
        self._propeller_tier = 1
        self.sound.play("prop_slow", loop=True)
        self._say("法輪長按加速！螺旋槳模式！", duration=2.0, color="#FFE066")

    def _on_motion(self, event: tk.Event) -> None:
        if self.dead:
            return
        dx = event.x_root - self._press_x
        dy = event.y_root - self._press_y
        if not self._dragging and math.hypot(dx, dy) >= self.DRAG_THRESHOLD_PX:
            self._dragging = True
            self._walk_target_x = None
            self._swim_target = None
            self._cancel_job("_long_press_job")
            self._cancel_job("_single_click_job")
            if self._propeller_held:
                self._propeller_held = False
                self._propeller_tier = 0
                self.sound.stop()
            self.state = "idle"
        if self._dragging:
            self.x = max(self.vx - 20, min(self.vx + self.sw - self.win_w + 20, self._win_start_x + dx))
            self.y = max(self.vy - 20, min(self.vy + self.sh - self.win_h + 20, self._win_start_y + dy))
            self.root.geometry(f"+{self.x}+{self.y}")

    def _on_release(self, event: tk.Event) -> None:
        self._cancel_job("_long_press_job")
        if self.dead:
            return
        if self._long_press_fired:
            self._long_press_fired = False
            self._propeller_held = False
            self._propeller_tier = 0
            self.sound.stop()
            return
        if self._dragging:
            self._dragging = False
            return
        if self._single_click_job is not None:
            self._cancel_job("_single_click_job")
            self.trigger_freestyle_swim()
        else:
            self._single_click_job = self.root.after(self.DOUBLE_CLICK_MS, self._fire_single_click)

    def _fire_single_click(self) -> None:
        self._single_click_job = None
        if not self.dead:
            self.trigger_sword_wave()

    def _on_middle_press(self, event: tk.Event) -> None:
        if self.dead:
            return
        self._propeller_held = True
        self._propeller_speed = max(self._propeller_speed, 240.0)
        self._propeller_tier = 1
        self.sound.play("prop_slow", loop=True)
        self._say("法輪加速！螺旋槳模式！", duration=2.0, color="#FFE066")

    def _on_middle_release(self, event: tk.Event) -> None:
        self._propeller_held = False
        self._propeller_tier = 0
        self.sound.stop()

    # ------------------------------------------------------------------
    # Skills: Sword Wave / Freestyle Swimming / Death Wheel Roll
    # ------------------------------------------------------------------
    def _schedule_pose_reset(self, delay_ms: int) -> None:
        self._cancel_job("_pose_reset_job")

        def _reset() -> None:
            self._pose_reset_job = None
            if not self.dead and self._swim_target is None:
                self.state = "idle"

        self._pose_reset_job = self.root.after(delay_ms, _reset)

    def _on_hit_target(self, target_id: str | None, target_kind: str | None) -> None:
        """Apply hit effects when Mahoraga's attack connects: 300%+ erases target; else Gojo's Infinity can block!"""
        if not target_id:
            return
        if self.growth_scale >= 3.0:
            self.arena.send_erase_kill(target_id)
            self._has_erased_someone = True
            self._last_erase_time = time.perf_counter()
            self._say("300% 完全適應！抹除目標！", duration=2.4, color="#FFF066")
        elif target_kind == "gojo":
            self.arena.send_slash_hit("mahoraga_sword", target_id=target_id)

    def trigger_sword_wave(self) -> None:
        if self.dead:
            return
        cx, cy = self._center_screen()
        t_id, t_kind, tx, ty = self._find_target()
        self.state = "slash_l" if tx < cx else "slash_r"
        lbl = f"退魔之劍！瞄準{'五條悟' if t_kind == 'gojo' else '宿儺'}！" if t_id else "退魔之劍・劍氣！"
        self._say(lbl, duration=1.2, color="#FFE066")
        self.sound.play("sword")
        self.vfx.play_sword_wave(cx, cy, tx, ty, scale=self.growth_scale)
        if t_id:
            self.root.after(240, lambda tid=t_id, tkd=t_kind: self._on_hit_target(tid, tkd))
        self._schedule_pose_reset(680)

    def trigger_freestyle_swim(self) -> None:
        if self.dead:
            return
        cx, cy = self._center_screen()
        t_id, t_kind, tx, ty = self._find_target()
        now = time.perf_counter()
        self._walk_target_x = None
        self._swim_target = (tx, ty)
        self._swim_target_info = (t_id, t_kind) if (t_id and t_kind) else None
        self._swim_charge_until = now + 0.36
        self._swim_launched = False
        self._swim_speed = 72.0
        self._swim_deadline = now + 1.85
        self.state = "swim_l" if tx < cx else "swim_r"
        lbl = f"蓄力突進！鎖定{'五條悟' if t_kind == 'gojo' else '宿儺'}！" if t_id else "蓄力・高速蝶泳突進！！"
        self._say(lbl, duration=1.8, color="#66F2FF")
        self.vfx.play_swim_charge(cx, cy, scale=self.growth_scale, duration=0.36)

    def trigger_apocalypse_roar(self) -> None:
        """670% Passive Skill: Cataclysmic Roar that indiscriminately erases ALL Sukuna & Gojo instances (even summoner!)."""
        if self.dead:
            return
        now = time.perf_counter()
        self._roar_until = now + 2.65
        self._walk_target_x = None
        self._swim_target = None
        self._swim_target_info = None
        self.state = "roar"
        cx, cy = self._center_screen()
        self._say("吼啊啊啊啊！！670% 滅世怒吼！！全部消失吧！！", duration=2.7, color="#FFE066")
        self.sound.play("roar")

        def _on_roar_impact() -> None:
            if not self.dead:
                self.arena.send_apocalypse_erase_all()
                self._has_erased_someone = True
                self._last_erase_time = time.perf_counter()

        self.vfx.play_apocalypse_roar(cx, cy, on_impact=_on_roar_impact)
        self._schedule_pose_reset(2680)

    def trigger_death(self, cause: str = "ultimate") -> None:
        if self.dead:
            return
        self.dead = True
        self._propeller_held = False
        self._swim_target = None
        self.sound.stop()
        cx, cy = self._center_screen()
        # Hide Mahoraga's body immediately — only the golden Dharma Wheel remains and rolls away!
        self.root.withdraw()
        self.sound.play("death")
        self.arena.cleanup()
        self.vfx.play_death_wheel_roll(cx, cy, on_complete=self._quit)

    # ------------------------------------------------------------------
    # Main Loop: Wheel Rotation, +3% Growth, Freestyle Swim, Arena Polling
    # ------------------------------------------------------------------
    def _tick_arena(self, now: float) -> None:
        if now - self._last_arena_tick < 0.45:
            return
        self._last_arena_tick = now
        cx, cy = self._center_screen()
        self.arena.heartbeat(cx, cy)

        # If Mahoraga (300%+/670% Roar) has erased targets and ALL other characters are now gone -> vanish with defeat VFX!
        if self._has_erased_someone and now >= self._roar_until and (now - self._last_erase_time) >= 1.4:
            if not self.arena.is_alive("gojo") and not self.arena.is_alive("sukuna"):
                self.trigger_death("ritual_complete")
                return

        # If summoned by a specific master instance and that master dies/is defeated or closes -> Mahoraga dies too!
        # (Wait until any active 670% Apocalypse Roar animation finishes so it isn't cut short when erasing Sukuna!)
        if self.master and now >= self._roar_until:
            if self.arena.poll_master_died():
                self.trigger_death("master_died")
                return
            if now - self._spawn_time > 4.0:
                if not self.arena.is_alive(self.master):
                    self._master_missing_ticks += 1
                    if self._master_missing_ticks >= 5:
                        self.trigger_death("master_died")
                        return
                else:
                    self._master_missing_ticks = 0

        # Check if vaporized by a Domain Expansion or Middle-Click Ultimate!
        kill = self.arena.poll_mahoraga_kill()
        if kill is not None:
            self.trigger_death(str(kill.get("cause", "ultimate")))
            return

        # Gojo's Blue (pull) and Red (knockback) also affect Mahoraga!
        frc = self.arena.poll_force()
        if frc is not None and not self._dragging:
            dx = float(frc["x"]) - cx
            dy = float(frc["y"]) - cy
            dist = max(1.0, math.hypot(dx, dy))
            ux, uy = dx / dist, dy / dist
            self._swim_target = None
            self._walk_target_x = None
            if frc.get("kind") == "pull":
                self._vel_x += ux * 16.0
                self._vel_y += uy * 6.0
                self._say("唔…「蒼」的引力！", duration=1.4, color="#33E6FF")
            elif frc.get("kind") == "push":
                self._vel_x -= ux * 21.0
                self._vel_y -= uy * 8.0
                self._say("轟…「赫」的斥力！", duration=1.4, color="#FF3355")

        # Periodic autonomous attacks against closest opponent (or Gojo only if summoned by Sukuna)
        if (
            self.auto_attack_var.get()
            and not self._dragging
            and self._swim_target is None
            and now >= self._next_auto_attack
        ):
            if (
                self.arena.get_closest_target(
                    cx,
                    cy,
                    ignore_id=self.master,
                    ignore_kind="sukuna" if (self.master and self.master.startswith("sukuna")) else None,
                )
                is not None
            ):
                freq_mult = min(3.0, max(1.0, self.growth_scale))
                self._next_auto_attack = now + random.uniform(7.5, 11.5) / freq_mult
                if random.random() < 0.55:
                    self.trigger_sword_wave()
                else:
                    self.trigger_freestyle_swim()

    def _animate(self) -> None:
        if self.dead:
            return
        now = time.perf_counter()
        dt = 0.033
        self._anim_tick += 1
        self._tick_arena(now)

        # ---- 1. Dharma Wheel Rotation & +3% Adaptation Growth ----
        if self._propeller_held:
            # Accelerate continuously the longer middle button is held!
            self._propeller_speed = min(2800.0, self._propeller_speed + 420.0 * dt)
            step_deg = self._propeller_speed * dt
            self.wheel_angle = (self.wheel_angle + step_deg) % 360.0
            self._wheel_target_angle = self.wheel_angle
            self._propeller_accum_deg += step_deg

            # Upgrade propeller sound tier as RPM climbs!
            if self._propeller_speed >= 1500.0 and self._propeller_tier < 3:
                self._propeller_tier = 3
                self.sound.play("prop_fast", loop=True)
                self._say("法輪超載！！要起飛了！！", duration=1.5, color="#FFF066")
            elif self._propeller_speed >= 750.0 and self._propeller_tier < 2:
                self._propeller_tier = 2
                self.sound.play("prop_med", loop=True)

            # Every full 360-degree turn grows Mahoraga by +3%!
            if self._propeller_accum_deg >= 360.0:
                self._propeller_accum_deg -= 360.0
                self._grow_adaptation()
                pct = int(round(self.growth_scale * 100))
                self._say(f"法輪轉動！體型 {pct}%！", duration=1.0, color="#FFE066")
        else:
            if self._propeller_speed > 12.0:
                # Smooth spin-down after releasing middle button
                self.wheel_angle = (self.wheel_angle + self._propeller_speed * dt) % 360.0
                self._wheel_target_angle = self.wheel_angle
                self._propeller_speed *= 0.86
            else:
                self._propeller_speed = 0.0
                # Automatic 6.7-second adaptation turn (+3% growth each turn!)
                if now >= self._next_auto_turn:
                    self._next_auto_turn = now + self.WHEEL_INTERVAL_SEC
                    self._wheel_target_angle = self.wheel_angle + 45.0
                    self.sound.play("wheel_click")
                    self._grow_adaptation()
                    pct = int(round(self.growth_scale * 100))
                    self._say(f"喀鏘！適應完畢（體型 {pct}%）", duration=1.6, color="#FFD23F")

                diff_ang = self._wheel_target_angle - self.wheel_angle
                if abs(diff_ang) > 0.5:
                    self.wheel_angle += diff_ang * 0.25

        # ---- 1.5 Damped pull (蒼) / knockback (赫) slide physics ----
        if (abs(self._vel_x) > 0.4 or abs(self._vel_y) > 0.4) and not self._dragging:
            max_x = max(self.vx, self.vx + self.sw - self.win_w)
            max_y = max(self.vy, self.vy + self.sh - self.win_h)
            self.x = int(max(self.vx - max(0, self.win_w - self.sw), min(max_x, self.x + self._vel_x)))
            self.y = int(max(self.vy - max(0, self.win_h - self.sh), self.y + self._vel_y))
            self.y = int(min(max_y, self.y))
            self.root.geometry(f"+{self.x}+{self.y}")
            self._vel_x *= 0.80
            self._vel_y *= 0.80
        else:
            self._vel_x = 0.0
            self._vel_y = 0.0

        # ---- 2. Charge-up -> High-Speed Butterfly-Stroke Dash toward target! ----
        if self._swim_target is not None and not self._dragging:
            cx, cy = self._center_screen()
            if now < self._swim_charge_until:
                # Phase 2A: Brief crouch & power-gathering charge before explosive dash!
                tx, ty = self._swim_target
                self.state = "swim_l" if tx < cx else "swim_r"
            else:
                if not self._swim_launched:
                    self._swim_launched = True
                    # Re-lock onto live target position right as we launch!
                    if self._swim_target_info is not None:
                        t_id, t_kind, ltx, lty = self._find_target()
                        if t_id is not None:
                            self._swim_target = (ltx, lty)
                            self._swim_target_info = (t_id, t_kind)
                    self.sound.play("swim")
                    self.vfx.play_swim_burst(cx, cy, scale=self.growth_scale)

                tx, ty = self._swim_target
                dx, dy = tx - cx, ty - cy
                dist = math.hypot(dx, dy)
                reach = max(78, int(self.win_w * 0.36))
                if dist <= reach or now >= self._swim_deadline:
                    t_hit = self._swim_target_info
                    self._swim_target = None
                    self._swim_target_info = None
                    self._swim_launched = False
                    self.state = "idle"
                    self.vfx.play_swim_burst(tx, ty, scale=self.growth_scale)
                    if t_hit:
                        self._on_hit_target(t_hit[0], t_hit[1])
                    self.trigger_sword_wave()
                else:
                    # Explosive accelerating dash (72 -> 112 px/frame)!
                    self._swim_speed = min(112.0, self._swim_speed + 6.0)
                    step = min(dist, self._swim_speed)
                    old_x, old_y = self.x, self.y
                    max_x = max(self.vx, self.vx + self.sw - self.win_w)
                    max_y = max(self.vy, self.vy + self.sh - self.win_h)
                    self.x = int(max(self.vx - max(0, self.win_w - self.sw), min(max_x, self.x + (dx / dist) * step)))
                    self.y = int(max(self.vy - max(0, self.win_h - self.sh), min(max_y, self.y + (dy / dist) * step)))
                    self.root.geometry(f"+{self.x}+{self.y}")
                    if self.x == old_x and self.y == old_y:
                        # Hit screen boundary -> finish charge cleanly instead of getting stuck!
                        self._swim_deadline = now
                    self.state = "swim_l" if dx < 0 else "swim_r"
                    self._swim_splash_tick += 1
                    if self._swim_splash_tick % 2 == 0:
                        self.vfx.play_swim_burst(cx, cy, scale=self.growth_scale)

        # ---- 3. Autonomous Wandering across all monitors ----
        elif (
            self.wander_var.get()
            and not self._dragging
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
                    self._next_wander = now + random.uniform(4.5, 9.5)
                else:
                    self.x += 3 if diff > 0 else -3
                    self.root.geometry(f"+{self.x}+{self.y}")

        # ---- 4. Render Body + Rotating Golden Dharma Wheel + Speech Bubble ----
        bob_y = 0
        shake_x = 0
        if now < self._roar_until or self.state == "roar":
            frame_key = "slash_r" if (self._anim_tick // 3) % 2 == 0 else "slash_l"
            shake_x = 12 if self._anim_tick % 2 == 0 else -12
            bob_y = -10 + (6 if self._anim_tick % 2 == 0 else -6)
            self.wheel_angle = (self.wheel_angle + 42.0) % 360.0
        elif self.state in ("slash_r", "slash_l"):
            frame_key = self.state
            bob_y = int(math.sin(self._anim_tick * 0.5) * 2)
        elif self.state in ("swim_r", "swim_l"):
            frame_key = self.state
            if self._swim_target is not None and now < self._swim_charge_until:
                # Charging crouch & high-tension vibration!
                bob_y = 10 + (2 if self._anim_tick % 2 == 0 else -2)
                shake_x = 6 if self._anim_tick % 2 == 0 else -6
            else:
                bob_y = int(math.sin(self._anim_tick * 1.1) * 5)
        elif self.state == "walk":
            frame_key = "walk_1" if (self._anim_tick // 7) % 2 == 0 else "walk_2"
            bob_y = -abs(int(math.sin(self._anim_tick * 0.4) * 5))
        else:
            frame_key = "idle"
            bob_y = int(math.sin(self._anim_tick * 0.12) * 3)

        c = self.canvas
        c.delete("all")

        # Floating rotating Golden Dharma Wheel above Mahoraga's head!
        n_wf = len(self.wheel_frames)
        w_idx = int(((self.wheel_angle % 45.0) / 45.0) * n_wf) % n_wf
        wheel_x = self.win_w // 2 + shake_x
        wheel_y = self.pad_top - int(self.wheel_sz * 0.18) + bob_y
        c.create_image(wheel_x, wheel_y, image=self.wheel_frames[w_idx], anchor="center")

        # Mahoraga body sprite
        c.create_image(self.win_w // 2 + shake_x, self.pad_top + bob_y, image=self.sprites[frame_key], anchor="n")

        # Speech bubble at top
        if self.speech_text and now < self.speech_until:
            bx = self.win_w // 2
            by = 18
            tw = max(72, len(self.speech_text) * 15 + 24)
            tw = min(tw, self.win_w - 6)
            c.create_rectangle(bx - tw // 2, by - 14, bx + tw // 2, by + 13, fill="#1A1405", outline=self.speech_color, width=2)
            c.create_text(bx, by - 1, text=self.speech_text, font=("Microsoft JhengHei UI", 10, "bold"), fill="#FFFCE6")

        self.root.after(33, self._animate)

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--summoned-by", default=None)
    parser.add_argument("--spawn-x", type=int, default=None)
    parser.add_argument("--spawn-y", type=int, default=None)
    args = parser.parse_args()
    if ArenaLink("mahoraga").is_mahoraga_alive():
        sys.exit(0)
    MahoragaDesktopPet(master=args.summoned_by, spawn_x=args.spawn_x, spawn_y=args.spawn_y).run()
