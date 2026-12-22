"""五條悟桌寵 (Satoru Gojo Desktop Pet)

操作方式：
  - 單擊 (Single Click)  ：術式順轉「蒼」(隨機位置)
  - 雙擊 (Double Click)  ：術式反轉「赫」(隨機位置)
  - 長按 (Long Press)    ：持續按住維持領域展開「無量空處」，放開以「虛式・茈」收尾
  - 左鍵拖曳 (Drag)      ：移動五條悟位置
  - 與宿儺同時存在時      ：自動在 YouTube 搜尋播放「雨愛 DJ版」，並每隔一段時間互相扔技能！
"""

from __future__ import annotations

import ctypes
import math
import os
import random
import time
import tkinter as tk
import webbrowser
from PIL import ImageTk

from arena import ArenaLink, get_virtual_screen, open_yuai_dj_youtube
from sound import CUSTOM_DIR, GojoSoundBank
from sprites import CHROMA_KEY_HEX, load_gojo_sprites
from vfx import GojoVFXOverlay


def _enable_dpi_awareness() -> None:
    """Enable Per-Monitor DPI Awareness v2 so multi-monitor mixed DPI (e.g. 125% + 150%) aligns 1:1."""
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


class GojoDesktopPet:
    DOUBLE_CLICK_MS = 260
    LONG_PRESS_MS = 550
    CHARGE_PREVIEW_MS = 180
    DRAG_THRESHOLD_PX = 7

    def __init__(self) -> None:
        _enable_dpi_awareness()

        self.root = tk.Tk()
        self.root.title("五條悟桌寵")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", CHROMA_KEY_HEX)
        self.root.configure(bg=CHROMA_KEY_HEX)

        self.pw = self.root.winfo_screenwidth()
        self.ph = self.root.winfo_screenheight()
        self.vx, self.vy, self.sw, self.sh = get_virtual_screen(self.root)

        self.pet_size = 185
        self.pad_top = 48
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

        # Place on bottom-left of primary monitor so Gojo faces off against Sukuna!
        self.x = 80 + random.randint(0, 140)
        self.y = int(self.ph - self.win_h - 60)
        self.root.geometry(f"{self.win_w}x{self.win_h}+{self.x}+{self.y}")

        self.sound = GojoSoundBank()
        self.vfx = GojoVFXOverlay(self.root, on_raise_pet=self._lift_pet)
        self.arena = ArenaLink("gojo")

        self.state = "idle"  # idle, walk, charge, blue, red, void, purple
        self.busy = False
        self.wander_var = tk.BooleanVar(value=True)
        self.teleport_var = tk.BooleanVar(value=True)
        self.sound_var = tk.BooleanVar(value=True)
        self.battle_var = tk.BooleanVar(value=True)

        self.speech_text = ""
        self.speech_until = 0.0
        self.speech_color = "#33E6FF"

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
        self._void_release_cb = None
        self._in_domain_clash = False
        self._defeat_until = 0.0
        self._defeat_sprite = "defeat_top"

        self._anim_tick = 0
        self._walk_target_x: int | None = None
        self._next_wander = time.perf_counter() + random.uniform(4.0, 9.0)
        self._next_teleport = time.perf_counter() + random.uniform(10.0, 17.0)
        self._next_emote = time.perf_counter() + random.uniform(14.0, 24.0)
        self._last_arena_tick = 0.0

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<Shift-ButtonPress-1>", lambda _e: self.trigger_hollow_purple())
        self.canvas.bind("<ButtonPress-2>", lambda _e: self.trigger_hollow_purple())
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<ButtonPress-3>", self._show_menu)
        self.root.protocol("WM_DELETE_WINDOW", self._quit)

        self._build_menu()
        self._say("大丈夫，僕最強だから。", duration=2.8, color="#33E6FF")
        self._animate()

    def _quit(self) -> None:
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
        raw = load_gojo_sprites(size)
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
        self.menu.add_command(label="單擊：術式順轉「蒼」", command=self.trigger_blue)
        self.menu.add_command(label="雙擊：術式反轉「赫」", command=self.trigger_red)
        self.menu.add_command(label="中鍵 / Shift+左鍵：蓄力吟唱 虛式「茈」", command=self.trigger_hollow_purple)
        self.menu.add_command(label="長按：領域展開「無量空處」", command=lambda: self.trigger_void(hold_mode=False))
        self.menu.add_separator()
        self.menu.add_command(label="待機演出：天上天下，唯我獨尊", command=self.trigger_honored_one)
        self.menu.add_command(label="待機演出：喲，好久不見", command=self.trigger_hisashiburi)
        self.menu.add_separator()
        self.menu.add_checkbutton(label="宿儺 vs 五條悟 自動互打", variable=self.battle_var, command=self._toggle_battle)
        self.menu.add_command(label="YouTube 播放「雨愛 DJ版」", command=open_yuai_dj_youtube)
        self.menu.add_separator()
        self.menu.add_checkbutton(label="自由散步模式", variable=self.wander_var)
        self.menu.add_checkbutton(label="被動：無下限隨機瞬移", variable=self.teleport_var)
        self.menu.add_checkbutton(label="開啟音效", variable=self.sound_var, command=self._toggle_sound)
        self.menu.add_command(label="去 MyInstants 下載五條悟原聲", command=self._open_soundboard_web)
        self.menu.add_command(label="開啟原聲資料夾 (放入 wav/mp3)", command=self._open_custom_sfx_dir)
        self.menu.add_command(label="重新載入音效", command=self._reload_sound)

        size_menu = tk.Menu(self.menu, tearoff=0)
        size_menu.add_command(label="小 (140px)", command=lambda: self._rebuild_sprites(140))
        size_menu.add_command(label="中 (185px)", command=lambda: self._rebuild_sprites(185))
        size_menu.add_command(label="大 (240px)", command=lambda: self._rebuild_sprites(240))
        self.menu.add_cascade(label="桌寵大小", menu=size_menu)

        self.menu.add_separator()
        self.menu.add_command(label="離開五條悟桌寵", command=self._quit)

    def _toggle_sound(self) -> None:
        self.sound.enabled = self.sound_var.get()

    def _toggle_battle(self) -> None:
        self.arena.battle_enabled = self.battle_var.get()

    def _open_soundboard_web(self) -> None:
        try:
            webbrowser.open("https://www.myinstants.com/en/search/?name=gojo")
        except Exception:
            pass

    def _open_custom_sfx_dir(self) -> None:
        try:
            os.startfile(CUSTOM_DIR)
        except Exception:
            pass

    def _reload_sound(self) -> None:
        self.sound.reload()
        self._say("音效已重新載入！", duration=1.5, color="#33E6FF")

    def _show_menu(self, event: tk.Event) -> None:
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _say(self, text: str, duration: float = 1.8, color: str = "#33E6FF") -> None:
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

    def _random_target(self, margin_x: int = 180, margin_y: int = 160) -> tuple[int, int]:
        return (
            random.randint(self.vx + margin_x, max(self.vx + margin_x + 10, self.vx + self.sw - margin_x)),
            random.randint(self.vy + margin_y, max(self.vy + margin_y + 10, self.vy + self.sh - margin_y)),
        )

    # ------------------------------------------------------------------
    # Input Gestures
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
        return time.perf_counter() < self._defeat_until

    def _on_press(self, event: tk.Event) -> None:
        if self._is_defeated():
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
            self._say("領域展開…", duration=0.8, color="#33E6FF")

    def _on_long_press_fired(self) -> None:
        self._long_press_job = None
        if self._dragging or self.busy or self._is_defeated():
            return
        self._long_press_fired = True
        self._charging = False
        self._cancel_job("_single_click_job")
        self.trigger_void(hold_mode=True)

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
        if time.perf_counter() < self._defeat_until:
            return
        self._cancel_job("_charge_preview_job")
        self._cancel_job("_long_press_job")
        was_charging = self._charging
        self._charging = False

        if self._dragging or self._long_press_fired:
            self._dragging = False
            if self._long_press_fired and not self._in_domain_clash and self._void_release_cb is not None:
                self._release_void()
            return

        if was_charging and not self.busy:
            self.state = "idle"

        if self.busy:
            return

        if self._single_click_job is not None:
            self._cancel_job("_single_click_job")
            self.trigger_red()
        else:
            self._single_click_job = self.root.after(self.DOUBLE_CLICK_MS, self._fire_single_click)

    def _fire_single_click(self) -> None:
        self._single_click_job = None
        if not self.busy:
            self.trigger_blue()

    # ------------------------------------------------------------------
    # Techniques: 蒼 / 赫 / 無量空處 + 虛式・茈
    # ------------------------------------------------------------------
    def _schedule_pose_reset(self, delay_ms: int) -> None:
        self._cancel_job("_pose_reset_job")

        def _reset() -> None:
            self._pose_reset_job = None
            if not self.busy:
                self.state = "idle"

        self._pose_reset_job = self.root.after(delay_ms, _reset)

    def trigger_blue(
        self,
        target: tuple[int, int] | None = None,
        target_id: str | None = None,
        quote: str = "術式順轉「蒼」",
    ) -> None:
        if self.busy or self._is_defeated():
            return
        self.state = "blue"
        self._say(quote, duration=1.0, color="#33E6FF")
        self.sound.play("blue")
        cx, cy = self._center_screen()
        if target is None:
            opp = self.arena.get_opponent_target(cx, cy)
            if opp:
                target_id, tx, ty = opp
            else:
                tx, ty = self._random_target(180, 160)
        else:
            tx, ty = target
        self.vfx.play_blue(cx, cy, tx, ty)
        if target_id is not None or self.arena.is_mahoraga_alive():
            # Pull Sukuna & Mahoraga a short distance toward Gojo!
            self.root.after(240, lambda tid=target_id: self.arena.send_force("pull", cx, cy, target_id=tid))
        self._schedule_pose_reset(900)

    def trigger_red(
        self,
        target: tuple[int, int] | None = None,
        target_id: str | None = None,
        quote: str = "術式反轉「赫」",
    ) -> None:
        if self.busy or self._is_defeated():
            return
        self.state = "red"
        self._say(quote, duration=1.05, color="#FF3355")
        self.sound.play("red")
        cx, cy = self._center_screen()
        if target is None:
            opp = self.arena.get_opponent_target(cx, cy)
            if opp:
                target_id, tx, ty = opp
            else:
                tx, ty = self._random_target(200, 180)
        else:
            tx, ty = target
        self.vfx.play_red(cx, cy, tx, ty)
        if target_id is not None or self.arena.is_mahoraga_alive():
            # Knock Sukuna & Mahoraga back a short distance away from Gojo!
            self.root.after(220, lambda tid=target_id: self.arena.send_force("push", cx, cy, target_id=tid))
        self._schedule_pose_reset(950)

    def trigger_hollow_purple(self) -> None:
        if self.busy or self._is_defeated():
            return
        self.busy = True
        self._walk_target_x = None
        self.state = "purple"
        self._say("九綱…", duration=0.8, color="#5CEEFF")
        self.sound.play("purple")
        cx, cy = self._center_screen()
        opp = self.arena.get_opponent_target(cx, cy)
        target_id, tx, ty = opp if opp else (None, None, None)

        self._cancel_job("_busy_failsafe_job")

        def _failsafe() -> None:
            self._busy_failsafe_job = None
            if self.busy:
                self.busy = False
                self.state = "idle"

        self._busy_failsafe_job = self.root.after(7000, _failsafe)

        def on_phase(phase: str) -> None:
            if phase == "chant_1":
                self._say("『九綱』", duration=0.7, color="#5CEEFF")
            elif phase == "chant_2":
                self._say("『偏光』", duration=0.7, color="#FF5577")
            elif phase == "chant_3":
                self._say("『烏與聲明』", duration=0.7, color="#D980FF")
            elif phase == "chant_4":
                self._say("『表裡之間』", duration=0.8, color="#FFFFFF")
            elif phase == "purple_boom":
                self._say("虛式・「茈」！！", duration=2.2, color="#E6B8FF")
                if target_id is not None:
                    self.arena.send_ultimate_defeat(target_id=target_id)
                if self.arena.is_mahoraga_alive():
                    self.arena.send_mahoraga_kill("hollow_purple")

        def on_done() -> None:
            self._cancel_job("_busy_failsafe_job")
            self.busy = False
            self.state = "idle"

        self.vfx.play_hollow_purple(cx, cy, target_x=tx, target_y=ty, on_phase=on_phase, on_complete=on_done)

    def _enter_defeat_form(self) -> None:
        """Gojo 2.5 defeat form (random top or bottom half + pixel blood droplets) for 5 seconds."""
        self._defeat_sprite = random.choice(["defeat_top", "defeat_bottom"])
        self._defeat_until = time.perf_counter() + 5.0
        self.state = self._defeat_sprite
        lbl = "上半身 2.5 條悟…" if self._defeat_sprite == "defeat_top" else "下半身站著的 2.5 條悟…"
        self._say(f"糟了…變成了{lbl}", duration=4.8, color="#FF2247")
        self.vfx.play_bleed_effect(self._center_screen, duration=5.0)

    def _release_void(self, outcome: str = "normal") -> None:
        cb = self._void_release_cb
        self._void_release_cb = None
        if cb is not None:
            cb(outcome)
            if outcome == "win":
                self._say("弱いも！(Yoaimo!)", duration=3.0, color="#5CEEFF")
                self.sound.play("yoaimo")
            elif outcome == "lose":
                self._enter_defeat_form()

            self._cancel_job("_busy_failsafe_job")

            def _failsafe() -> None:
                self._busy_failsafe_job = None
                if self.busy:
                    self.busy = False
                    if time.perf_counter() >= self._defeat_until:
                        self.state = "idle"

            self._busy_failsafe_job = self.root.after(4500, _failsafe)

    def trigger_void(self, hold_mode: bool = False, clash: dict | None = None) -> None:
        if self.busy or self._is_defeated():
            return
        self.busy = True
        self._walk_target_x = None
        self.state = "void"

        # If both pets are alive and this isn't already a counter-clash, initiate a 4:6 Domain Clash!
        is_initiator = clash is None
        if is_initiator:
            clash = self.arena.start_domain_clash()
            open_yuai_dj_youtube()

        is_clash = clash is not None
        self._in_domain_clash = is_clash
        self._say("領域對決・無量空處！" if is_clash else "領域展開・無量空處", duration=2.6, color="#33E6FF")
        self.sound.play("void_open")
        if self.arena.is_mahoraga_alive():
            self.root.after(1200, lambda: self.arena.send_mahoraga_kill("void"))
        cx, cy = self._center_screen()
        self._cancel_job("_busy_failsafe_job")

        def on_phase(phase: str) -> None:
            if phase == "void_loop" and not is_clash:
                self.sound.play("void_loop", loop=True)

        def on_done() -> None:
            self._cancel_job("_busy_failsafe_job")
            self._void_release_cb = None
            self._in_domain_clash = False
            self.busy = False
            if time.perf_counter() >= self._defeat_until:
                self.state = "idle"
                if not is_clash:
                    self._say("就這？", duration=1.6, color="#33E6FF")

        gojo_wins = bool(is_clash and clash.get("winner") == "gojo")
        clash_center = (int(clash["mid_x"]), int(clash["mid_y"])) if (is_clash and "mid_x" in clash) else None
        self._void_release_cb = self.vfx.play_void(
            cx, cy, on_phase=on_phase, on_complete=on_done,
            is_clash=is_clash, gojo_wins_clash=gojo_wins, clash_center=clash_center,
        )

        if is_clash and clash is not None:
            delay_ms = max(800, int((float(clash["resolve_at"]) - time.time()) * 1000))
            outcome = "win" if clash.get("winner") == "gojo" else "lose"
            self.root.after(delay_ms, lambda: self._release_void(outcome=outcome))
        elif not hold_mode:
            self.root.after(4500, lambda: self._release_void(outcome="normal"))

    # ------------------------------------------------------------------
    # Main Render, Wander & Sukuna vs Gojo Battle Loop
    # ------------------------------------------------------------------
    def _tick_arena(self, now: float) -> None:
        if now - self._last_arena_tick < 0.55:
            return
        self._last_arena_tick = now
        cx, cy = self._center_screen()
        info = self.arena.heartbeat(cx, cy)

        # Erased completely by 300%+ Giant Mahoraga (works even if Sukuna isn't present)!
        if self.arena.poll_erase_kill():
            self._say("不可能…居然被 300% 魔虛羅抹除了！？", duration=1.2, color="#FFE066")
            self.root.after(950, self._quit)
            return

        # Passive Infinity (無下限): 67% block Sukuna's 解/捌 or Mahoraga's sword, 33% take hit with 2s bleed!
        slash_skill = self.arena.poll_slash_hit()
        if slash_skill is not None and not self._is_defeated():
            if random.random() < 0.67:
                self.sound.play("infinity")
                self.vfx.play_infinity_barrier(self._center_screen, duration=1.15)
                self._say(random.choice(["無下限！碰不到我喔～", "沒用的，無限就在這裡！"]), duration=1.6, color="#5CEEFF")
            else:
                self.vfx.play_bleed_effect(self._center_screen, duration=2.0)
                lbl = "「解」" if slash_skill == "dismantle" else ("「捌」" if slash_skill == "cleave" else "退魔之劍")
                self._say(f"唔…被{lbl}劃傷了！", duration=1.8, color="#FF2247")

        # Counter-expand Unlimited Void whenever ANY other Gojo or Sukuna opens a Domain!
        clash = self.arena.poll_domain_clash()
        if clash is not None and not self.busy and not self._is_defeated():
            self.trigger_void(hold_mode=False, clash=clash)
            return

        if not info:
            return

        if info.get("just_met"):
            self._say("會贏喔！《雨愛》放起來！", duration=3.5, color="#33E6FF")
            return

        # Guaranteed defeat if Sukuna hit us with World-Cutting Slash (bypasses Infinity!)
        if self.arena.poll_ultimate_defeat():
            self._enter_defeat_form()
            return

        if not self.busy and not self._is_defeated() and not self._dragging and not self._charging:
            claimed = self.arena.try_claim_attack_turn(cooldown_sec=9.0)
            if claimed is not None:
                target_id, tx, ty = claimed
                if random.random() < 0.55:
                    self.trigger_blue(
                        target=(tx, ty),
                        target_id=target_id,
                        quote=random.choice(["宿儺！吃我一記「蒼」！", "會贏喔！「蒼」！"]),
                    )
                else:
                    self.trigger_red(
                        target=(tx, ty),
                        target_id=target_id,
                        quote=random.choice(["你才是挑戰者！「赫」！", "宿儺！接招「赫」！"]),
                    )

    def trigger_honored_one(self) -> None:
        """Idle emote: 天上天下，唯我獨尊 (levitating with divine golden halo)."""
        if self.busy or self._is_defeated():
            return
        self._walk_target_x = None
        self.state = "honored"
        self.sound.play("honored")
        self._say("天上天下，唯我獨尊。", duration=3.5, color="#FFD740")
        self.vfx.play_honored_one(self._center_screen, duration=3.5)
        self._schedule_pose_reset(3550)

    def trigger_hisashiburi(self) -> None:
        """Idle emote: 喲，好久不見 (cheeky wave)."""
        if self.busy or self._is_defeated():
            return
        self._walk_target_x = None
        self.state = "hisashiburi"
        self.sound.play("hisashiburi")
        self._say("喲，好久不見！", duration=2.5, color="#5CEEFF")
        self._schedule_pose_reset(2550)

    def _trigger_passive_teleport(self) -> None:
        """Passive Limitless Teleport: warp to a random point anywhere across all monitors."""
        old_cx, old_cy = self._center_screen()
        margin_x = 60
        margin_y = 60
        nx = random.randint(self.vx + margin_x, max(self.vx + margin_x + 10, self.vx + self.sw - self.win_w - margin_x))
        ny = random.randint(self.vy + margin_y, max(self.vy + margin_y + 10, self.vy + self.sh - self.win_h - margin_y))
        self._walk_target_x = None
        self.state = "idle"
        self.x, self.y = nx, ny
        self.root.geometry(f"+{self.x}+{self.y}")
        new_cx = self.x + self.win_w // 2
        new_cy = self.y + self.pad_top + self.sprite_h // 2
        self.sound.play("teleport")
        self.vfx.play_teleport(old_cx, old_cy, new_cx, new_cy)
        self._say(random.choice(["瞬移～", "空間壓縮！", "我在這裡喔～"]), duration=1.5, color="#5CEEFF")

    def _animate(self) -> None:
        now = time.perf_counter()
        self._anim_tick += 1
        self._tick_arena(now)

        # Random Idle Emote Animation: 天上天下唯我獨尊 / 喲，好久不見
        if (
            not self.busy
            and not self._is_defeated()
            and not self._dragging
            and not self._charging
            and self.state in ("idle", "walk")
            and now >= self._next_emote
        ):
            self._next_emote = now + random.uniform(16.0, 28.0)
            if random.random() < 0.50:
                self.trigger_honored_one()
            else:
                self.trigger_hisashiburi()

        # Passive Limitless Random Teleportation across all monitors (including secondary screens!)
        if (
            self.teleport_var.get()
            and not self.busy
            and not self._is_defeated()
            and not self._dragging
            and not self._charging
            and self.state in ("idle", "walk")
            and now >= self._next_teleport
        ):
            self._next_teleport = now + random.uniform(10.0, 18.0)
            self._trigger_passive_teleport()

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
                    self.x += 3 if diff > 0 else -3
                    self.root.geometry(f"+{self.x}+{self.y}")

        bob_y = 0
        if now < self._defeat_until:
            frame_key = self._defeat_sprite
            bob_y = 0
        elif self.state in ("defeat_top", "defeat_bottom"):
            self.state = "idle"
            frame_key = "idle"
        elif self.state == "honored":
            frame_key = "honored"
            bob_y = -18 + int(math.sin(self._anim_tick * 0.16) * 7)  # Divine levitation!
        elif self.state == "hisashiburi":
            frame_key = "hisashiburi"
            bob_y = int(math.sin(self._anim_tick * 0.25) * 3)
        elif self.state in ("blue", "red", "charge", "void", "purple"):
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

        if self._charging:
            held = max(0.0, now - self._press_time)
            prog = min(1.0, held / (self.LONG_PRESS_MS / 1000.0))
            cx_c = self.win_w // 2
            cy_c = self.pad_top + self.sprite_h // 2
            r = int(self.pet_size * 0.47)
            c.create_oval(cx_c - r, cy_c - r, cx_c + r, cy_c + r, outline="#0A2B52", width=6)
            c.create_arc(
                cx_c - r, cy_c - r, cx_c + r, cy_c + r,
                start=90,
                extent=-int(360 * prog),
                style="arc",
                outline="#33E6FF",
                width=6,
            )

        img = self.sprites[frame_key]
        c.create_image(self.win_w // 2, self.pad_top + bob_y, image=img, anchor="n")

        if self.speech_text and now < self.speech_until:
            bx = self.win_w // 2
            by = 22
            tw = max(72, len(self.speech_text) * 16 + 26)
            tw = min(tw, self.win_w - 6)
            c.create_rectangle(
                bx - tw // 2, by - 16, bx + tw // 2, by + 14,
                fill="#060D1A",
                outline=self.speech_color,
                width=2,
            )
            c.create_text(
                bx, by - 1,
                text=self.speech_text,
                font=("Microsoft JhengHei UI", 10, "bold"),
                fill="#EEF9FF",
            )

        self.root.after(33, self._animate)

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    GojoDesktopPet().run()
