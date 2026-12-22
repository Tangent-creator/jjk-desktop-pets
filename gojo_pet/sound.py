"""Procedural WAV sound effects + custom anime MP3/WAV loader for Gojo Satoru Desktop Pet."""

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


def _gen_blue() -> list[float]:
    """Gravitational implosion whoosh + crystalline hum for 術式順轉「蒼」."""
    dur = 0.55
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(201)
    out: list[float] = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        raw = rng.random() * 2 - 1
        lp = lp * 0.80 + raw * 0.20
        # Rising suction pitch then implosion thump
        if t < 0.36:
            p = t / 0.36
            freq = 180.0 + 920.0 * (p ** 1.8)
            env = p * 0.85
            sig = math.sin(2 * math.pi * freq * t) * 0.55 + lp * 0.45
        else:
            dt = t - 0.36
            env = math.exp(-dt * 14.0)
            sig = math.sin(2 * math.pi * 110.0 * dt) * 0.8 + lp * 0.5
        out.append(sig * env * 0.88)
    return out


def _gen_red() -> list[float]:
    """High-energy repulsive blast shockwave for 術式反轉「赫」."""
    dur = 0.62
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(202)
    out: list[float] = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        raw = rng.random() * 2 - 1
        lp = lp * 0.72 + raw * 0.28
        env = math.exp(-t * 6.5) * min(1.0, t / 0.008)
        freq = 1200.0 * math.exp(-t * 9.0) + 75.0
        sig = math.sin(2 * math.pi * freq * t) * 0.65 + math.sin(2 * math.pi * (freq * 1.5) * t) * 0.25 + lp * 0.65
        out.append(sig * env * 0.92)
    return out


def _gen_void_open() -> list[float]:
    """Ethereal cosmic shimmer + deep infinite resonance for 領域展開「無量空處」."""
    dur = 2.20
    n = int(SAMPLE_RATE * dur)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = min(1.0, t / 0.12) * math.exp(-t * 0.55)
        sub = math.sin(2 * math.pi * (58.0 + 8.0 * math.sin(t * 2.0)) * t) * 0.55
        shimmer = (
            math.sin(2 * math.pi * 523.25 * t) * 0.20
            + math.sin(2 * math.pi * 783.99 * t) * 0.18
            + math.sin(2 * math.pi * 1046.5 * t) * 0.14
            + math.sin(2 * math.pi * 1567.98 * t) * 0.10
        ) * (0.6 + 0.4 * math.sin(t * 9.0))
        out.append((sub + shimmer) * env * 0.85)
    return out


def _gen_purple() -> list[float]:
    """Fusion hum + catastrophic Hollow Purple beam erasure blast for 虛式「茈」."""
    dur = 1.95
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(203)
    out: list[float] = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        raw = rng.random() * 2 - 1
        if t < 0.70:
            p = t / 0.70
            freq = 240.0 + 700.0 * (p ** 2)
            hum = math.sin(2 * math.pi * freq * t) * 0.45 + math.sin(2 * math.pi * (freq * 1.498) * t) * 0.35
            out.append(hum * (0.3 + 0.7 * p) * 0.78)
        else:
            dt = t - 0.70
            env = math.exp(-dt * 1.8) * min(1.0, dt / 0.012)
            lp = lp * 0.78 + raw * 0.22
            boom = math.sin(2 * math.pi * (72.0 * math.exp(-dt * 1.4) + 34.0) * dt) * 0.75
            beam = math.sin(2 * math.pi * (310.0 + 40.0 * math.sin(dt * 30.0)) * dt) * 0.35
            out.append((boom + beam + lp * 0.90) * env * 0.95)
    return out


def _play_mci_mp3(path: str, alias: str) -> None:
    try:
        mci = ctypes.windll.winmm.mciSendStringW
        mci(f"close {alias}", None, 0, None)
        rc = mci(f'open "{path}" type mpegvideo alias {alias}', None, 0, None)
        if rc == 0:
            mci(f"play {alias} from 0", None, 0, None)
    except Exception:
        pass


def _gen_teleport() -> list[float]:
    """Crisp spatial-compression warp zip sound for Gojo's Limitless Teleport."""
    dur = 0.34
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(204)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.sin(math.pi * t / dur) ** 0.7 * math.exp(-t * 2.5)
        freq = 420.0 + 2200.0 * ((t / dur) ** 1.6) if t < 0.16 else 2600.0 * math.exp(-(t - 0.16) * 14.0) + 320.0
        tone = math.sin(2 * math.pi * freq * t) * 0.55 + math.sin(2 * math.pi * freq * 1.5 * t) * 0.25
        air = (rng.random() * 2 - 1) * 0.30 * math.exp(-abs(t - 0.15) * 18.0)
        out.append((tone + air) * env * 0.85)
    return out


def _gen_infinity() -> list[float]:
    """Crystalline high-harmonic barrier deflect chime for Gojo's passive Infinity (無下限)."""
    dur = 0.48
    n = int(SAMPLE_RATE * dur)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 7.5) * min(1.0, t / 0.008)
        chime = (
            math.sin(2 * math.pi * 880.0 * t) * 0.38
            + math.sin(2 * math.pi * 1318.5 * t) * 0.30
            + math.sin(2 * math.pi * 1760.0 * t) * 0.22
            + math.sin(2 * math.pi * 2637.0 * t) * 0.14
        )
        hum = math.sin(2 * math.pi * 220.0 * t) * 0.25 * math.exp(-t * 4.5)
        out.append((chime + hum) * env * 0.88)
    return out


class GojoSoundBank:
    """Loads custom anime audio from gojo_pet/sfx/custom/, with built-in WAV fallback."""

    NAMES = ("blue", "red", "void_open", "void_loop", "purple", "yoaimo", "honored", "hisashiburi", "teleport", "infinity")

    def __init__(self) -> None:
        self.enabled: bool = True
        os.makedirs(SFX_DIR, exist_ok=True)
        os.makedirs(CUSTOM_DIR, exist_ok=True)

        readme = os.path.join(CUSTOM_DIR, "放置五條悟動畫原聲說明.txt")
        if not os.path.exists(readme):
            with open(readme, "w", encoding="utf-8") as f:
                f.write(
                    "把你的五條悟動畫原聲檔（支援 .wav 或 .mp3）放到這個資料夾即可自動套用：\n\n"
                    "  blue.wav       -> 單擊「術式順轉・蒼」\n"
                    "  red.wav        -> 雙擊「術式反轉・赫」\n"
                    "  void_open.wav  -> 長按「領域展開・無量空處」\n"
                    "  purple.wav     -> 放開收尾「虛式・茈」\n"
                )

        generators = {
            "blue": _gen_blue,
            "red": _gen_red,
            "void_open": _gen_void_open,
            "void_loop": _gen_void_open,
            "purple": _gen_purple,
            "teleport": _gen_teleport,
            "infinity": _gen_infinity,
        }
        self._fallback_paths: dict[str, str] = {}
        for name, gen in generators.items():
            wav_path = os.path.join(SFX_DIR, f"{name}.wav")
            if not os.path.exists(wav_path):
                _write_wav(wav_path, gen())
            self._fallback_paths[name] = wav_path

        self._resolved: dict[str, str] = {}
        self.reload()

    def reload(self) -> None:
        resolved: dict[str, str] = {}
        for name in self.NAMES:
            fallback = self._fallback_paths.get(name, self._fallback_paths["blue"])
            chosen = fallback
            for folder in (CUSTOM_DIR, SFX_DIR):
                for ext in (".wav", ".mp3"):
                    if folder == SFX_DIR and ext == ".wav":
                        continue
                    candidate = os.path.join(folder, f"{name}{ext}")
                    if os.path.exists(candidate):
                        chosen = candidate
                        break
                if chosen != fallback:
                    break
            resolved[name] = chosen
        self._resolved = resolved

    def play(self, name: str, loop: bool = False) -> None:
        if not self.enabled:
            return
        path = self._resolved.get(name)
        if not path or not os.path.exists(path):
            return
        if path.lower().endswith(".mp3"):
            threading.Thread(target=_play_mci_mp3, args=(path, f"gojo_{name}"), daemon=True).start()
        elif winsound is not None:
            try:
                flags = winsound.SND_FILENAME | winsound.SND_ASYNC
                if loop:
                    flags |= winsound.SND_LOOP
                winsound.PlaySound(path, flags)
            except Exception:
                pass
