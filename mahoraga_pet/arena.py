"""Cross-pet arena coordinator for Sukuna, Gojo Satoru & Mahoraga + auto YouTube 「雨愛 DJ版」."""

from __future__ import annotations

import ctypes
import json
import math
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
        vx = u32.GetSystemMetrics(76)
        vy = u32.GetSystemMetrics(77)
        vw = u32.GetSystemMetrics(78)
        vh = u32.GetSystemMetrics(79)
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


_LAST_GOOD_STATE: dict = {}


def _read_state() -> dict:
    global _LAST_GOOD_STATE
    for _ in range(5):
        try:
            if not os.path.exists(ARENA_FILE):
                _LAST_GOOD_STATE = {}
                return {}
            with open(ARENA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    _LAST_GOOD_STATE = data
                    return data
        except Exception:
            time.sleep(0.01)
    # On transient file-replace lock, return a copy of last known good state instead of empty {}
    return dict(_LAST_GOOD_STATE)


def _write_state(data: dict) -> None:
    try:
        tmp = f"{ARENA_FILE}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, ARENA_FILE)
    except Exception:
        pass


class ArenaLink:
    """Tracks live positions of Sukuna, Gojo & Mahoraga and coordinates skills, clashes & kills."""

    def __init__(self, pet_name: str, master: str | None = None) -> None:
        self.name = pet_name  # "sukuna", "gojo", or "mahoraga"
        self.master = master  # "sukuna" if Mahoraga was summoned by Sukuna
        self.other = "gojo" if pet_name == "sukuna" else "sukuna"
        self.pid = os.getpid()
        self.created_at = time.time()
        self.coexisting = False
        self.battle_enabled = True
        self._seen_clash_id: str = ""
        self._seen_hit_id: str = ""
        self._seen_force_id: str = ""
        self._seen_slash_id: str = ""
        self._seen_maho_kill_id: str = ""
        self._seen_erase_id: str = ""
        self._seen_master_died_id: str = ""

    def heartbeat(self, x: int, y: int) -> dict | None:
        """Update own position. For Sukuna/Gojo, returns opponent info if alive."""
        now = time.time()
        data = _read_state()
        entry: dict[str, object] = {"x": int(x), "y": int(y), "ts": now, "pid": self.pid}
        if self.master:
            entry["master"] = self.master
        data[self.name] = entry

        if self.name == "mahoraga":
            _write_state(data)
            return None

        other_info = data.get(self.other)
        other_alive = (
            isinstance(other_info, dict)
            and (now - float(other_info.get("ts", 0.0))) < 3.5
        )

        trigger_bgm = False
        if other_alive:
            if not self.coexisting:
                self.coexisting = True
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

    def is_alive(self, who: str) -> bool:
        now = time.time()
        data = _read_state()
        info = data.get(who)
        return isinstance(info, dict) and (now - float(info.get("ts", 0.0))) < 5.0

    def is_mahoraga_alive(self) -> bool:
        return self.is_alive("mahoraga")

    def get_opponent_pos(self) -> tuple[int, int] | None:
        now = time.time()
        data = _read_state()
        other_info = data.get(self.other)
        if isinstance(other_info, dict) and (now - float(other_info.get("ts", 0.0))) < 3.5:
            return int(other_info["x"]), int(other_info["y"])
        # If Sukuna/Gojo is alone with an enemy Mahoraga, target Mahoraga!
        maho = data.get("mahoraga")
        if (
            self.name in ("sukuna", "gojo")
            and isinstance(maho, dict)
            and (now - float(maho.get("ts", 0.0))) < 3.5
            and maho.get("master") != self.name
        ):
            return int(maho["x"]), int(maho["y"])
        return None

    def get_closest_target(self, my_x: int, my_y: int, ignore_name: str | None = None) -> tuple[str, int, int] | None:
        """For Mahoraga: find closest alive character among Sukuna & Gojo (excluding ignore_name)."""
        now = time.time()
        data = _read_state()
        best: tuple[float, str, int, int] | None = None
        for cand in ("sukuna", "gojo"):
            if cand == self.name or cand == ignore_name:
                continue
            info = data.get(cand)
            if isinstance(info, dict) and (now - float(info.get("ts", 0.0))) < 3.5:
                tx, ty = int(info["x"]), int(info["y"])
                d = math.hypot(tx - my_x, ty - my_y)
                if best is None or d < best[0]:
                    best = (d, cand, tx, ty)
        if best is None:
            return None
        return best[1], best[2], best[3]

    def try_claim_attack_turn(self, cooldown_sec: float = 9.0) -> tuple[int, int] | None:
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

        if elapsed < cooldown_sec:
            return None
        if last_atk == self.name and elapsed < cooldown_sec * 1.8:
            return None

        data["last_battle_ts"] = now
        data["last_attacker"] = self.name
        _write_state(data)
        return int(other_info["x"]), int(other_info["y"])

    def start_domain_clash(self, clash_duration: float = 4.6) -> dict | None:
        now = time.time()
        data = _read_state()
        other_info = data.get(self.other)
        if not isinstance(other_info, dict) or (now - float(other_info.get("ts", 0.0))) >= 3.5:
            return None

        clash_id = f"{self.name}_{int(now * 1000)}"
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

    def send_mahoraga_kill(self, cause: str) -> None:
        """Broadcast a fatal Domain or Middle-Click Ultimate hit that vaporizes Mahoraga."""
        now = time.time()
        data = _read_state()
        data["mahoraga_kill"] = {
            "id": f"mk_{self.name}_{cause}_{int(now * 1000)}",
            "by": self.name,
            "cause": cause,
            "ts": now,
        }
        _write_state(data)

    def poll_mahoraga_kill(self) -> dict | None:
        """For Mahoraga: ONLY accept fatal Domain or Middle-Click Ultimate hits occurring AFTER spawn."""
        now = time.time()
        data = _read_state()
        ev = data.get("mahoraga_kill")
        if not isinstance(ev, dict):
            return None
        kid = str(ev.get("id", ""))
        if not kid or kid == self._seen_maho_kill_id:
            return None
        self._seen_maho_kill_id = kid
        ev_ts = float(ev.get("ts", 0.0))
        if ev_ts < self.created_at or (now - ev_ts) > 4.0:
            return None
        if ev.get("cause") not in ("void", "domain", "hollow_purple", "world_slash"):
            return None
        # If summoned by Sukuna, Sukuna's own skills don't kill his own Mahoraga!
        if self.master and ev.get("by") == self.master:
            return None
        return ev

    def send_force(self, kind: str, fx: int, fy: int) -> None:
        """Broadcast pull (Blue/蒼) or push (Red/赫) force to all nearby opponents (Sukuna AND Mahoraga)."""
        now = time.time()
        data = _read_state()
        data["force_event"] = {
            "id": f"frc_{kind}_{int(now * 1000)}",
            "by": self.name,
            "kind": kind,
            "x": int(fx),
            "y": int(fy),
            "ts": now,
        }
        _write_state(data)

    def poll_force(self) -> dict | None:
        now = time.time()
        data = _read_state()
        ev = data.get("force_event")
        if not isinstance(ev, dict) or ev.get("by") == self.name:
            return None
        fid = str(ev.get("id", ""))
        if not fid or fid == self._seen_force_id:
            return None
        self._seen_force_id = fid
        if (now - float(ev.get("ts", 0.0))) < 3.0:
            return ev
        return None

    def send_slash_hit(self, skill: str, target: str | None = None) -> None:
        now = time.time()
        data = _read_state()
        data["slash_hit"] = {
            "id": f"slh_{skill}_{int(now * 1000)}",
            "target": target or self.other,
            "skill": skill,
            "ts": now,
        }
        _write_state(data)

    def send_master_died(self) -> None:
        """Broadcast that Sukuna (Mahoraga's summoner) was defeated or exited -> summoned Mahoraga dies too!"""
        now = time.time()
        data = _read_state()
        data["master_died"] = {
            "id": f"md_{self.name}_{int(now * 1000)}",
            "master": self.name,
            "ts": now,
        }
        _write_state(data)

    def poll_master_died(self) -> bool:
        """For summoned Mahoraga: return True if its summoner died AFTER Mahoraga was summoned."""
        if not self.master:
            return False
        now = time.time()
        data = _read_state()
        ev = data.get("master_died")
        if not isinstance(ev, dict) or ev.get("master") != self.master:
            return False
        mid = str(ev.get("id", ""))
        if not mid or mid == self._seen_master_died_id:
            return False
        self._seen_master_died_id = mid
        ev_ts = float(ev.get("ts", 0.0))
        return ev_ts >= self.created_at and (now - ev_ts) < 4.0

    def send_erase_kill(self, target: str) -> None:
        """300%+ Giant Mahoraga attack completely erases the hit character from the desktop!"""
        now = time.time()
        data = _read_state()
        data["erase_kill"] = {
            "id": f"ers_{target}_{int(now * 1000)}",
            "target": target,
            "by": self.name,
            "ts": now,
        }
        _write_state(data)

    def poll_erase_kill(self) -> bool:
        now = time.time()
        data = _read_state()
        ev = data.get("erase_kill")
        if not isinstance(ev, dict) or ev.get("target") != self.name:
            return False
        eid = str(ev.get("id", ""))
        if not eid or eid == self._seen_erase_id:
            return False
        self._seen_erase_id = eid
        return (now - float(ev.get("ts", 0.0))) < 4.0

    def poll_slash_hit(self) -> str | None:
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
        try:
            data = _read_state()
            if isinstance(data.get(self.name), dict) and data[self.name].get("pid") == self.pid:
                del data[self.name]
                _write_state(data)
        except Exception:
            pass
