"""Procedural 22kHz Mono WAV sound effects for Mahoraga (Sword Wave, Freestyle Swim, Dharma Wheel, Propeller, Death)."""

from __future__ import annotations

import math
import os
import random
import struct
import wave

try:
    import winsound
except ImportError:
    winsound = None  # type: ignore[assignment]


SAMPLE_RATE = 22050
SFX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sfx")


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


class MahoragaSoundBank:
    """Lightweight 22kHz Mono WAV sound effects for Mahoraga."""

    def __init__(self) -> None:
        self.enabled: bool = True
        os.makedirs(SFX_DIR, exist_ok=True)
        generators = {
            "sword": _gen_sword,
            "swim": _gen_swim,
            "wheel_click": _gen_wheel_click,
            "prop_slow": lambda: _gen_propeller(10.0),
            "prop_med": lambda: _gen_propeller(18.0),
            "prop_fast": lambda: _gen_propeller(28.0),
            "death": _gen_death,
        }
        self._paths: dict[str, str] = {}
        for name, gen in generators.items():
            p = os.path.join(SFX_DIR, f"{name}.wav")
            if not os.path.exists(p):
                _write_wav(p, gen())
            self._paths[name] = p

    def play(self, name: str, loop: bool = False) -> None:
        if not self.enabled or winsound is None:
            return
        path = self._paths.get(name)
        if not path or not os.path.exists(path):
            return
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
