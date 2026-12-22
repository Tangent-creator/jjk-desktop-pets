"""Procedural 22kHz Mono WAV sound effects for Mahoraga (Sword Wave, Freestyle Swim, Dharma Wheel, Propeller, Death)."""

from __future__ import annotations

import ctypes
import math
import os
import random
import struct
import threading
import wave

try:
    import winsound
except ImportError:
    winsound = None  # type: ignore[assignment]


SAMPLE_RATE = 22050
SFX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sfx")
CUSTOM_DIR = os.path.join(SFX_DIR, "custom")


def _write_wav(path: str, samples: list[float]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            clamped = max(-0.98, min(0.98, s))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))


def _gen_sword() -> list[float]:
    """Heavy golden Sword of Extermination wave slash."""
    dur = 0.42
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(301)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 8.5) * min(1.0, t / 0.008)
        freq = 1650.0 * math.exp(-t * 6.5) + 240.0
        blade = math.sin(2 * math.pi * freq * t) * 0.55 + math.sin(2 * math.pi * (freq * 1.49) * t) * 0.30
        whoosh = (rng.random() * 2 - 1) * 0.45 * math.exp(-t * 7.0)
        out.append((blade + whoosh) * env * 0.90)
    return out


def _gen_swim() -> list[float]:
    """Comical rapid freestyle swimming splash & air-whoosh."""
    dur = 0.55
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(302)
    out: list[float] = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        raw = rng.random() * 2 - 1
        lp = lp * 0.72 + raw * 0.28
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 7.5 * t)
        env = math.sin(math.pi * t / dur)
        out.append((lp * 0.85 * pulse + math.sin(2 * math.pi * (280 + 180 * pulse) * t) * 0.20) * env * 0.85)
    return out


def _gen_wheel_click() -> list[float]:
    """Iconic heavy metallic Dharma Wheel adaptation turn ('GACHAN!')."""
    dur = 0.52
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(303)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        # Initial heavy metallic ratchet clank + resonant brass chime
        clank = (rng.random() * 2 - 1) * 0.65 * math.exp(-t * 45.0)
        gong = (
            math.sin(2 * math.pi * 196.0 * t) * 0.50
            + math.sin(2 * math.pi * 392.0 * t) * 0.32
            + math.sin(2 * math.pi * 622.2 * t) * 0.22
            + math.sin(2 * math.pi * 932.3 * t) * 0.12
        ) * math.exp(-t * 6.0) * min(1.0, t / 0.006)
        out.append((clank + gong) * 0.90)
    return out


def _gen_propeller(rpm_hz: float) -> list[float]:
    """Helicopter propeller rotor chopping sound at given blade-pass frequency."""
    dur = 0.38
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(int(rpm_hz * 10))
    out: list[float] = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        raw = rng.random() * 2 - 1
        lp = lp * 0.78 + raw * 0.22
        chop = (0.5 + 0.5 * math.sin(2 * math.pi * rpm_hz * t)) ** 1.8
        whir = math.sin(2 * math.pi * (rpm_hz * 6.5) * t) * 0.28
        thump = math.sin(2 * math.pi * (rpm_hz * 2.0) * t) * 0.42
        out.append((lp * 0.95 * chop + whir + thump * chop) * 0.85)
    return out


def _gen_death() -> list[float]:
    """Vaporization flash + Dharma Wheel clattering and rolling to a stop."""
    dur = 1.65
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(309)
    out = [0.0] * n
    # Initial flash vanish
    for i in range(int(0.45 * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        out[i] += ((rng.random() * 2 - 1) * 0.6 + math.sin(2 * math.pi * (900 * math.exp(-t * 6) + 120) * t) * 0.5) * math.exp(-t * 6.5) * 0.8
    # Metallic wheel bounces on the ground (slowing down!)
    bounces = [0.42, 0.72, 0.96, 1.16, 1.32, 1.45]
    for idx_b, bt in enumerate(bounces):
        s_idx = int(bt * SAMPLE_RATE)
        amp = 0.75 * (0.78 ** idx_b)
        for j in range(int(0.18 * SAMPLE_RATE)):
            if s_idx + j >= n:
                break
            t = j / SAMPLE_RATE
            ring = (math.sin(2 * math.pi * 410 * t) * 0.55 + math.sin(2 * math.pi * 685 * t) * 0.35) * math.exp(-t * 22.0)
            out[s_idx + j] += ring * amp
    return out


def _gen_roar() -> list[float]:
    """Colossal 670% Titan Mahoraga Apocalypse Roar: sub-bass quake + monstrous guttural scream + sonic boom."""
    dur = 2.55
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(670)
    out: list[float] = []
    lp = 0.0
    bp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Envelope: sharp inhale (0..0.18s) -> massive roar peak (0.18..1.75s) -> thunderous tail (1.75..2.55s)
        if t < 0.18:
            env = (t / 0.18) ** 1.5
        elif t < 1.65:
            env = 1.0 - 0.12 * ((t - 0.18) / 1.47)
        else:
            env = 0.88 * max(0.0, (dur - t) / (dur - 1.65)) ** 1.6

        # Pitch contour: rising screech then descending monstrous bellow
        f0 = 115.0 + 75.0 * math.exp(-((t - 0.38) ** 2) / 0.14) - 42.0 * (t / dur)
        growl_mod = 0.65 + 0.35 * math.sin(2 * math.pi * (28.0 + 10.0 * math.sin(t * 5.0)) * t)

        # Sub-bass earthquake + distorted vocal formants
        sub = math.sin(2 * math.pi * (f0 * 0.45) * t) * 0.55
        vocal = (
            math.sin(2 * math.pi * f0 * t) * 0.45
            + math.sin(2 * math.pi * (f0 * 2.03) * t) * 0.38
            + math.sin(2 * math.pi * (f0 * 3.47) * t) * 0.25
            + math.sin(2 * math.pi * (f0 * 5.15) * t) * 0.14
        ) * growl_mod
        # Soft-clip saturation for guttural anime kaiju roar texture
        vocal = math.tanh(vocal * 2.4) * 0.65

        # Filtered roaring air-blast noise
        raw = rng.random() * 2 - 1
        lp = lp * 0.78 + raw * 0.22
        bp = bp * 0.92 + (raw - lp) * 0.08
        blast = (lp * 0.55 + bp * 0.45) * (0.7 + 0.3 * growl_mod)

        # Metallic Dharma Wheel resonant overtone shriek
        chime = math.sin(2 * math.pi * (880.0 - 240.0 * (t / dur)) * t) * 0.12 * math.exp(-t * 1.1)

        out.append(max(-0.98, min(0.98, (sub + vocal + blast + chime) * env * 0.95)))
    return out


def _play_mci_mp3(path: str, alias: str) -> None:
    try:
        mci = ctypes.windll.winmm.mciSendStringW
        mci(f"close {alias}", None, 0, None)
        if mci(f'open "{path}" type mpegvideo alias {alias}', None, 0, None) == 0:
            mci(f"play {alias} from 0", None, 0, None)
    except Exception:
        pass


class MahoragaSoundBank:
    """Lightweight 22kHz Mono WAV sound effects for Mahoraga + custom anime summoning audio in sfx/custom/."""

    NAMES = ("sword", "swim", "wheel_click", "prop_slow", "prop_med", "prop_fast", "death", "summon", "roar")

    def __init__(self) -> None:
        self.enabled: bool = True
        os.makedirs(SFX_DIR, exist_ok=True)
        os.makedirs(CUSTOM_DIR, exist_ok=True)
        readme = os.path.join(CUSTOM_DIR, "放置魔虛羅原聲說明.txt")
        if not os.path.exists(readme):
            with open(readme, "w", encoding="utf-8") as f:
                f.write(
                    "把你挑選的魔虛羅動畫原聲（支援 .wav 或 .mp3）放到這個資料夾即可自動套用：\n\n"
                    "  summon.wav / summon.mp3       -> 出場召喚詞「布瑠部由良由良…」\n"
                    "  wheel_click.wav / .mp3        -> 法輪轉動「喀鏘」\n"
                    "  sword.wav / .mp3              -> 退魔之劍揮砍\n"
                    "  death.wav / .mp3              -> 調伏消散法輪滾落\n"
                )
        generators = {
            "sword": _gen_sword,
            "swim": _gen_swim,
            "wheel_click": _gen_wheel_click,
            "prop_slow": lambda: _gen_propeller(10.0),
            "prop_med": lambda: _gen_propeller(18.0),
            "prop_fast": lambda: _gen_propeller(28.0),
            "death": _gen_death,
            "summon": _gen_wheel_click,
            "roar": _gen_roar,
        }
        self._fallback_paths: dict[str, str] = {}
        for name, gen in generators.items():
            p = os.path.join(SFX_DIR, f"{name}.wav")
            if not os.path.exists(p):
                _write_wav(p, gen())
            self._fallback_paths[name] = p
        self._paths: dict[str, str] = {}
        self.reload()

    def reload(self) -> None:
        resolved: dict[str, str] = {}
        for name in self.NAMES:
            chosen = self._fallback_paths[name]
            for folder in (CUSTOM_DIR, SFX_DIR):
                for ext in (".wav", ".mp3"):
                    if folder == SFX_DIR and ext == ".wav":
                        continue
                    cand = os.path.join(folder, f"{name}{ext}")
                    if os.path.exists(cand):
                        chosen = cand
                        break
                if chosen != self._fallback_paths[name]:
                    break
            resolved[name] = chosen
        self._paths = resolved

    def play(self, name: str, loop: bool = False) -> None:
        if not self.enabled:
            return
        path = self._paths.get(name)
        if not path or not os.path.exists(path):
            return
        if path.lower().endswith(".mp3"):
            threading.Thread(target=_play_mci_mp3, args=(path, f"maho_{name}"), daemon=True).start()
        elif winsound is not None:
            try:
                flags = winsound.SND_FILENAME | winsound.SND_ASYNC
                if loop:
                    flags |= winsound.SND_LOOP
                winsound.PlaySound(path, flags)
            except Exception:
                pass

    def stop(self) -> None:
        if winsound is not None:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
