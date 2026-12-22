"""Audio player for Sukuna Desktop Pet.

Supports custom user-provided anime audio (.mp3 or .wav) placed in sukuna_pet/sfx/:
  - dismantle.mp3 / dismantle.wav  (單擊：解)
  - cleave.mp3    / cleave.wav     (雙擊：捌)
  - domain.mp3    / domain.wav     (長按：領域展開・伏魔御廚子)
  - fuga.mp3      / fuga.wav       (收尾：竈・開)

If a custom .mp3 or .wav is not present, falls back to built-in synthesized WAV SFX.
"""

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


def _gen_dismantle() -> list[float]:
    dur = 0.32
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(42)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 11.5) * min(1.0, t / 0.006)
        freq = 2800.0 * math.exp(-t * 8.0) + 460.0
        tone = math.sin(2 * math.pi * freq * t) * 0.62
        overtone = math.sin(2 * math.pi * (freq * 1.97) * t) * 0.30
        noise = (rng.random() * 2 - 1) * 0.55 * math.exp(-t * 9.0)
        out.append((tone + overtone + noise) * env * 0.88)
    return out


def _gen_cleave() -> list[float]:
    dur = 0.58
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(108)
    out = [0.0] * n
    hits = [(0.0, 2100.0), (0.08, 2700.0), (0.16, 2300.0), (0.24, 3100.0), (0.32, 1800.0)]
    for start, f0 in hits:
        s_idx = int(start * SAMPLE_RATE)
        for j in range(int(0.20 * SAMPLE_RATE)):
            idx = s_idx + j
            if idx >= n:
                break
            t = j / SAMPLE_RATE
            env = math.exp(-t * 18.0) * min(1.0, t / 0.004)
            freq = f0 * math.exp(-t * 8.5) + 300.0
            sig = (
                math.sin(2 * math.pi * freq * t) * 0.55
                + math.sin(2 * math.pi * (freq * 2.41) * t) * 0.30
                + (rng.random() * 2 - 1) * 0.50
            )
            out[idx] += sig * env * 0.65
    return out


def _gen_domain_open() -> list[float]:
    dur = 1.45
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(666)
    out: list[float] = []
    for i in range(n):
        t = i / SAMPLE_RATE
        sub_env = min(1.0, t / 0.06) * math.exp(-t * 1.2)
        sub_freq = 86.0 - 30.0 * (t / dur)
        sub = math.sin(2 * math.pi * sub_freq * t) * 0.72 * sub_env
        bell_env = math.exp(-t * 2.0) * min(1.0, t / 0.012)
        bell = (
            math.sin(2 * math.pi * 220.0 * t) * 0.35
            + math.sin(2 * math.pi * 311.1 * t) * 0.25
            + math.sin(2 * math.pi * 466.2 * t) * 0.16
        ) * bell_env
        wind = (rng.random() * 2 - 1) * 0.16 * math.sin(math.pi * t / dur)
        out.append((sub + bell + wind) * 0.90)
    return out


def _gen_fuga_explosion() -> list[float]:
    dur = 1.55
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(777)
    out: list[float] = []
    lp = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        raw = rng.random() * 2 - 1
        if t < 0.26:
            env = (t / 0.26) ** 1.5
            lp = lp * 0.72 + raw * 0.28
            tone = math.sin(2 * math.pi * (340.0 + 950.0 * t) * t) * 0.28
            out.append((lp * 0.85 + tone) * env * 0.78)
        else:
            dt = t - 0.26
            boom_env = math.exp(-dt * 2.1) * min(1.0, dt / 0.01)
            boom = math.sin(2 * math.pi * (68.0 * math.exp(-dt * 1.7) + 28.0) * dt) * 0.82
            lp = lp * 0.80 + raw * 0.20
            roar = lp * 0.98 * math.exp(-dt * 1.4)
            crackle = raw * 0.28 * math.exp(-dt * 3.5)
            out.append((boom + roar + crackle) * boom_env * 0.95)
    return out


def _play_mci_mp3(path: str, alias: str) -> None:
    """Play an MP3/WAV file asynchronously via Windows built-in winmm.dll MCI."""
    try:
        mci = ctypes.windll.winmm.mciSendStringW
        mci(f"close {alias}", None, 0, None)
        rc = mci(f'open "{path}" type mpegvideo alias {alias}', None, 0, None)
        if rc == 0:
            mci(f"play {alias} from 0", None, 0, None)
    except Exception:
        pass


class SoundBank:
    """Loads custom anime audio (.mp3/.wav) from sfx/custom/ (or sfx/), with built-in WAV fallback."""

    NAMES = ("dismantle", "cleave", "domain", "domain_open", "domain_loop", "fuga", "fuga_full", "gambare", "world_slash", "laugh", "know_place")

    def __init__(self) -> None:
        self.enabled: bool = True
        os.makedirs(SFX_DIR, exist_ok=True)
        os.makedirs(CUSTOM_DIR, exist_ok=True)

        # Write a quick README inside sfx/custom/ so the user knows exact filenames
        readme_path = os.path.join(CUSTOM_DIR, "放置動畫原聲說明.txt")
        if not os.path.exists(readme_path):
            with open(readme_path, "w", encoding="utf-8") as f:
                f.write(
                    "把你的宿儺動畫原聲檔（支援 .mp3 或 .wav）放到這個資料夾即可自動套用：\n\n"
                    "  dismantle.mp3  (或 .wav)  -> 單擊「解」\n"
                    "  cleave.mp3     (或 .wav)  -> 雙擊「捌」\n"
                    "  domain.mp3     (或 .wav)  -> 長按「領域展開・伏魔御廚子」\n"
                    "  fuga.mp3       (或 .wav)  -> 收尾「竈・開」\n\n"
                    "放好之後不需重開，直接對宿儺點右鍵「重新載入音效」就會立刻生效！\n"
                )

        generators = {
            "dismantle": _gen_dismantle,
            "cleave": _gen_cleave,
            "domain": _gen_domain_open,
            "fuga": _gen_fuga_explosion,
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
        """Scan sfx/custom/ first (mp3/wav), then sfx/ (mp3), then fallback WAV."""
        resolved: dict[str, str] = {}
        for name in self.NAMES:
            fallback = self._fallback_paths.get(name, self._fallback_paths.get("domain", ""))
            chosen = fallback
            for folder in (CUSTOM_DIR, SFX_DIR):
                for ext in (".mp3", ".wav"):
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

    def is_master_domain(self) -> bool:
        p = self._resolved.get("domain", "")
        return os.path.dirname(p) == CUSTOM_DIR and p.lower().endswith(".wav")

    def play(self, name: str, loop: bool = False) -> None:
        if not self.enabled:
            return
        path = self._resolved.get(name)
        if not path or not os.path.exists(path):
            return
        if path.lower().endswith(".mp3"):
            alias = f"sukuna_{name}"
            threading.Thread(target=_play_mci_mp3, args=(path, alias), daemon=True).start()
        elif winsound is not None:
            try:
                flags = winsound.SND_FILENAME | winsound.SND_ASYNC
                if loop:
                    flags |= winsound.SND_LOOP
                winsound.PlaySound(path, flags)
            except Exception:
                pass
