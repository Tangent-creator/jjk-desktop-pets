"""Cross-pet arena coordinator for Sukuna vs Gojo Satoru + auto YouTube 「雨愛 DJ版」 BGM."""

from __future__ import annotations

import ctypes
import json
import os
import random
import re
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser

ARENA_FILE = os.path.join(tempfile.gettempdir(), "jjk_pet_arena.json")
YUAI_QUERY = "雨愛 DJ版"


def get_virtual_screen(root) -> tuple[int, int, int, int]:
    """Return (vx, vy, vw, vh) spanning all connected monitors on Windows."""
    try:
        u32 = ctypes.windll.user32
        vx = u32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
        vy = u32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
        vw = u32.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
        vh = u32.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
        if vw > 0 and vh > 0:
            return vx, vy, vw, vh
    except Exception:
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def open_yuai_dj_youtube() -> None:
    """Search YouTube for '雨愛 DJ版' and open the top matching video to auto-play."""
    def _worker() -> None:
        search_url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(YUAI_QUERY)
        try:
            req = urllib.request.Request(
                search_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
            m = re.search(r'"videoId":"([A-Za-z0-9_-]{11})"', html)
            if m:
                vid = m.group(1)
                webbrowser.open(f"https://www.youtube.com/watch?v={vid}&autoplay=1")
                return
        except Exception:
            pass
        try:
            webbrowser.open(search_url)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


def _read_state() -> dict:
    try:
        if os.path.exists(ARENA_FILE):
            with open(ARENA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
    except Exception:
        pass
    return {}


def _write_state(data: dict) -> None:
    try:
        tmp = f"{ARENA_FILE}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, ARENA_FILE)
    except Exception:
        pass


class ArenaLink:
    """Tracks live positions of Sukuna & Gojo, triggers BGM on co-existence, and coordinates attacks."""

    def __init__(self, pet_name: str) -> None:
        self.name = pet_name  # "sukuna" or "gojo"
        self.other = "gojo" if pet_name == "sukuna" else "sukuna"
        self.pid = os.getpid()
        self.coexisting = False
        self.battle_enabled = True
        self._seen_clash_id: str = ""
        self._seen_hit_id: str = ""
        self._seen_force_id: str = ""
        self._seen_slash_id: str = ""

    def heartbeat(self, x: int, y: int) -> dict | None:
        """Update own position and return opponent info if opponent is alive, else None."""
        now = time.time()
        data = _read_state()
        data[self.name] = {"x": int(x), "y": int(y), "ts": now, "pid": self.pid}

        other_info = data.get(self.other)
        other_alive = (
            isinstance(other_info, dict)
            and (now - float(other_info.get("ts", 0.0))) < 3.5
        )

        trigger_bgm = False
        if other_alive:
            if not self.coexisting:
                self.coexisting = True
                # Only open YouTube once per co-existence session across both pets
                last_bgm = float(data.get("bgm_session_ts", 0.0))
                if now - last_bgm > 45.0:
                    data["bgm_session_ts"] = now
                    trigger_bgm = True
        else:
            self.coexisting = False

        _write_state(data)

        if trigger_bgm:
            open_yuai_dj_youtube()

        if other_alive:
            return {
                "x": int(other_info["x"]),
                "y": int(other_info["y"]),
                "just_met": trigger_bgm,
            }
        return None

    def get_opponent_pos(self) -> tuple[int, int] | None:
        """Return opponent's live (x, y) if they are currently running, else None."""
        now = time.time()
        data = _read_state()
        other_info = data.get(self.other)
        if isinstance(other_info, dict) and (now - float(other_info.get("ts", 0.0))) < 3.5:
            return int(other_info["x"]), int(other_info["y"])
        return None

    def try_claim_attack_turn(self, cooldown_sec: float = 9.0) -> tuple[int, int] | None:
        """Return opponent (x, y) if it's our turn to throw a skill at them, else None."""
        if not self.battle_enabled:
            return None
        now = time.time()
        data = _read_state()
        other_info = data.get(self.other)
        if not isinstance(other_info, dict) or (now - float(other_info.get("ts", 0.0))) >= 3.5:
            return None

        last_ts = float(data.get("last_battle_ts", 0.0))
        last_atk = data.get("last_attacker", "")
        elapsed = now - last_ts

        # Alternate turns every cooldown_sec (or allow either after 16s)
        if elapsed < cooldown_sec:
            return None
        if last_atk == self.name and elapsed < cooldown_sec * 1.8:
            return None

        data["last_battle_ts"] = now
        data["last_attacker"] = self.name
        _write_state(data)
        return int(other_info["x"]), int(other_info["y"])

    def start_domain_clash(self, clash_duration: float = 4.6) -> dict | None:
        """If opponent is alive, initiate a 4:6 (Gojo 40% / Sukuna 60%) Domain Clash!"""
        now = time.time()
        data = _read_state()
        other_info = data.get(self.other)
        if not isinstance(other_info, dict) or (now - float(other_info.get("ts", 0.0))) >= 3.5:
            return None

        clash_id = f"{self.name}_{int(now * 1000)}"
        # Exact 4:6 odds -> Gojo 40%, Sukuna 60%
        winner = "gojo" if random.random() < 0.40 else "sukuna"
        me_info = data.get(self.name) if isinstance(data.get(self.name), dict) else other_info
        mid_x = (int(me_info.get("x", other_info["x"])) + int(other_info["x"])) // 2
        mid_y = (int(me_info.get("y", other_info["y"])) + int(other_info["y"])) // 2
        clash = {
            "id": clash_id,
            "initiator": self.name,
            "winner": winner,
            "mid_x": mid_x,
            "mid_y": mid_y,
            "ts": now,
            "resolve_at": now + clash_duration,
        }
        data["domain_clash"] = clash
        data["last_battle_ts"] = now + clash_duration + 4.0
        _write_state(data)
        self._seen_clash_id = clash_id
        return clash

    def poll_domain_clash(self) -> dict | None:
        """Return a newly started Domain Clash initiated by the opponent, if any."""
        now = time.time()
        data = _read_state()
        clash = data.get("domain_clash")
        if not isinstance(clash, dict):
            return None
        cid = str(clash.get("id", ""))
        if not cid or cid == self._seen_clash_id:
            return None
        if now - float(clash.get("ts", 0.0)) > 4.0:
            self._seen_clash_id = cid
            return None
        self._seen_clash_id = cid
        return clash

    def send_ultimate_defeat(self) -> None:
        """Notify opponent that they were hit by our middle-click ultimate (World Slash / Hollow Purple)."""
        now = time.time()
        data = _read_state()
        data["ultimate_hit"] = {
            "id": f"ult_{self.name}_{int(now * 1000)}",
            "target": self.other,
            "by": self.name,
            "ts": now,
        }
        _write_state(data)

    def poll_ultimate_defeat(self) -> bool:
        """Return True if we were just defeated by the opponent's middle-click ultimate."""
        now = time.time()
        data = _read_state()
        hit = data.get("ultimate_hit")
        if not isinstance(hit, dict) or hit.get("target") != self.name:
            return False
        hid = str(hit.get("id", ""))
        if not hid or hid == self._seen_hit_id:
            return False
        self._seen_hit_id = hid
        return (now - float(hit.get("ts", 0.0))) < 4.0

    def send_force(self, kind: str, fx: int, fy: int) -> None:
        """Broadcast a pull (Blue/蒼) or push (Red/赫) force centered at (fx, fy) to the opponent."""
        now = time.time()
        data = _read_state()
        data["force_event"] = {
            "id": f"frc_{kind}_{int(now * 1000)}",
            "target": self.other,
            "kind": kind,  # "pull" or "push"
            "x": int(fx),
            "y": int(fy),
            "ts": now,
        }
        _write_state(data)

    def poll_force(self) -> dict | None:
        """Return a new pull/push force event targeting us, if any."""
        now = time.time()
        data = _read_state()
        ev = data.get("force_event")
        if not isinstance(ev, dict) or ev.get("target") != self.name:
            return None
        fid = str(ev.get("id", ""))
        if not fid or fid == self._seen_force_id:
            return None
        self._seen_force_id = fid
        if (now - float(ev.get("ts", 0.0))) < 3.0:
            return ev
        return None

    def send_slash_hit(self, skill: str) -> None:
        """Notify Gojo that Sukuna threw Dismantle (解) or Cleave (捌) at him (can be blocked 50% by Infinity)."""
        now = time.time()
        data = _read_state()
        data["slash_hit"] = {
            "id": f"slh_{skill}_{int(now * 1000)}",
            "target": self.other,
            "skill": skill,
            "ts": now,
        }
        _write_state(data)

    def poll_slash_hit(self) -> str | None:
        """Return skill name ('dismantle'/'cleave') if a slash just arrived at us, else None."""
        now = time.time()
        data = _read_state()
        ev = data.get("slash_hit")
        if not isinstance(ev, dict) or ev.get("target") != self.name:
            return None
        sid = str(ev.get("id", ""))
        if not sid or sid == self._seen_slash_id:
            return None
        self._seen_slash_id = sid
        if (now - float(ev.get("ts", 0.0))) < 3.0:
            return str(ev.get("skill", "dismantle"))
        return None

    def cleanup(self) -> None:
        """Remove own presence when exiting."""
        try:
            data = _read_state()
            if isinstance(data.get(self.name), dict) and data[self.name].get("pid") == self.pid:
                del data[self.name]
                _write_state(data)
        except Exception:
            pass
