"""Cross-pet arena coordinator for Sukuna, Gojo Satoru & Mahoraga + auto YouTube 「雨愛 DJ版」.

Supports unlimited independent instances of Sukuna and Gojo (each tracked by unique instance ID
and targeted events so instances never share damage), while Mahoraga remains strictly singleton.
"""

from __future__ import annotations

import ctypes
import itertools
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
YUAI_SIFENG_QUERY = "雨愛 司鳳版"

_EVENT_SEQ = itertools.count(1)
_STALE_INSTANCE_SEC = 6.0
_STALE_EVENT_SEC = 6.0
_MAX_EVENTS = 40
_MAHO_FORCE_RANGE = 550.0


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
    """Search YouTube for '雨愛 DJ版' (75%) or '雨愛 司鳳版' (25%) and auto-play the top match."""
    query = YUAI_SIFENG_QUERY if random.random() < 0.25 else YUAI_QUERY

    def _worker() -> None:
        search_url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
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


def _prune_state(data: dict, now: float | None = None) -> dict:
    """Ensure instances/events structures exist and prune stale entries."""
    ts_now = time.time() if now is None else now

    raw_instances = data.get("instances")
    instances: dict[str, dict] = {}
    if isinstance(raw_instances, dict):
        for inst_id, info in raw_instances.items():
            if isinstance(info, dict) and (ts_now - float(info.get("ts", 0.0))) <= _STALE_INSTANCE_SEC:
                instances[str(inst_id)] = info
    data["instances"] = instances

    raw_events = data.get("events")
    events: list[dict] = []
    if isinstance(raw_events, list):
        for ev in raw_events:
            if isinstance(ev, dict) and (ts_now - float(ev.get("ts", 0.0))) < _STALE_EVENT_SEC:
                events.append(ev)
    if len(events) > _MAX_EVENTS:
        events = events[-_MAX_EVENTS:]
    data["events"] = events
    return data


def _write_state(data: dict) -> None:
    try:
        _prune_state(data)
        tmp = f"{ARENA_FILE}.{os.getpid()}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, ARENA_FILE)
    except Exception:
        pass


class ArenaLink:
    """Tracks live instances of Sukuna, Gojo & Mahoraga and coordinates targeted skills, clashes & kills."""

    def __init__(
        self,
        pet_name: str,
        master: str | None = None,
        instance_id: str | None = None,
    ) -> None:
        self.name = pet_name  # "sukuna", "gojo", or "mahoraga"
        self.pid = os.getpid()
        self.id = instance_id or f"{pet_name}_{self.pid}"
        self.master_id = master  # optional instance_id of the Sukuna that summoned Mahoraga
        self.master = master  # backward-compatible alias
        self.other = "gojo" if pet_name == "sukuna" else "sukuna"
        self.created_at = time.time()
        self.coexisting = False
        self.battle_enabled = True
        self._last_x: int | None = None
        self._last_y: int | None = None
        self._seen_event_ids: set[str] = set()

    def _next_event_id(self, ev_type: str, now: float) -> str:
        seq = next(_EVENT_SEQ)
        return f"{ev_type}_{self.id}_{int(now * 1000)}_{seq}_{random.randint(100, 999)}"

    def _append_event(
        self,
        data: dict,
        ev_type: str,
        target_id: str | None = None,
        extra: dict | None = None,
        now: float | None = None,
    ) -> dict:
        ts_now = time.time() if now is None else now
        _prune_state(data, ts_now)
        ev: dict[str, object] = {
            "id": self._next_event_id(ev_type, ts_now),
            "type": ev_type,
            "by": self.id,
            "by_kind": self.name,
            "target_id": target_id,
            "ts": ts_now,
        }
        if extra:
            ev.update(extra)
        data["events"].append(ev)
        if len(data["events"]) > _MAX_EVENTS:
            data["events"] = data["events"][-_MAX_EVENTS:]
        return ev

    def _get_instances(self, data: dict) -> dict[str, dict]:
        raw = data.get("instances")
        return raw if isinstance(raw, dict) else {}

    def _my_pos(self, data: dict, my_x: int | None = None, my_y: int | None = None) -> tuple[int, int] | None:
        if my_x is not None and my_y is not None:
            return int(my_x), int(my_y)
        if self._last_x is not None and self._last_y is not None:
            return self._last_x, self._last_y
        me = self._get_instances(data).get(self.id)
        if isinstance(me, dict) and "x" in me and "y" in me:
            return int(me["x"]), int(me["y"])
        return None

    def _find_closest_instance(
        self,
        data: dict,
        now: float,
        kinds: tuple[str, ...],
        my_pos: tuple[int, int] | None = None,
        max_age: float = 3.5,
        ignore_id: str | None = None,
        ignore_kind: str | None = None,
        exclude_own_mahoraga: bool = False,
    ) -> dict | None:
        instances = self._get_instances(data)
        best_dist: float | None = None
        best_inst: dict | None = None

        for inst_id, info in instances.items():
            if not isinstance(info, dict):
                continue
            if inst_id == self.id or inst_id == ignore_id:
                continue
            kind = str(info.get("kind", ""))
            if kind not in kinds or kind == ignore_kind:
                continue
            if (now - float(info.get("ts", 0.0))) >= max_age:
                continue
            if exclude_own_mahoraga and kind == "mahoraga":
                m_id = info.get("master_id")
                if m_id is not None and (m_id == self.id or m_id == self.name):
                    continue

            if my_pos is None:
                return info
            d = math.hypot(int(info["x"]) - my_pos[0], int(info["y"]) - my_pos[1])
            if best_dist is None or d < best_dist:
                best_dist = d
                best_inst = info

        return best_inst

    def _remember_event(self, ev_id: str) -> None:
        self._seen_event_ids.add(ev_id)
        if len(self._seen_event_ids) > 256:
            # Keep memory bounded; old events are already pruned at 6.0s
            self._seen_event_ids = set(list(self._seen_event_ids)[-128:])

    def heartbeat(self, x: int, y: int) -> dict | None:
        """Update own instance position. For Sukuna/Gojo, returns closest rival info if alive."""
        now = time.time()
        ix, iy = int(x), int(y)
        self._last_x = ix
        self._last_y = iy

        data = _read_state()
        _prune_state(data, now)
        data["instances"][self.id] = {
            "id": self.id,
            "kind": self.name,
            "x": ix,
            "y": iy,
            "ts": now,
            "pid": self.pid,
            "master_id": self.master_id,
        }

        if self.name == "mahoraga":
            _write_state(data)
            return None

        opp = self._find_closest_instance(data, now, kinds=(self.other,), my_pos=(ix, iy), max_age=3.5)
        other_alive = opp is not None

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

        if opp is not None:
            return {
                "id": str(opp["id"]),
                "x": int(opp["x"]),
                "y": int(opp["y"]),
                "just_met": trigger_bgm,
            }
        return None

    def is_alive(self, who_or_id: str) -> bool:
        """Return True if an instance with id == who_or_id OR any instance with kind == who_or_id is alive (< 5.0s)."""
        now = time.time()
        data = _read_state()
        instances = self._get_instances(data)
        for inst_id, info in instances.items():
            if not isinstance(info, dict):
                continue
            if (now - float(info.get("ts", 0.0))) < 5.0:
                if inst_id == who_or_id or info.get("id") == who_or_id or info.get("kind") == who_or_id:
                    return True
        return False

    def is_mahoraga_alive(self) -> bool:
        """Return True if any OTHER mahoraga instance (id != self.id) is alive (< 5.0s)."""
        now = time.time()
        data = _read_state()
        instances = self._get_instances(data)
        for inst_id, info in instances.items():
            if not isinstance(info, dict):
                continue
            if inst_id == self.id:
                continue
            if info.get("kind") == "mahoraga" and (now - float(info.get("ts", 0.0))) < 5.0:
                return True
        return False

    def get_opponent_target(
        self,
        my_x: int | None = None,
        my_y: int | None = None,
    ) -> tuple[str, int, int] | None:
        """Return (target_id, x, y) of closest alive rival instance, or enemy Mahoraga if no main rival alive."""
        now = time.time()
        data = _read_state()
        my_pos = self._my_pos(data, my_x, my_y)

        opp = self._find_closest_instance(data, now, kinds=(self.other,), my_pos=my_pos, max_age=3.5)
        if opp is not None:
            return str(opp["id"]), int(opp["x"]), int(opp["y"])

        if self.name in ("sukuna", "gojo"):
            maho = self._find_closest_instance(
                data,
                now,
                kinds=("mahoraga",),
                my_pos=my_pos,
                max_age=3.5,
                exclude_own_mahoraga=True,
            )
            if maho is not None:
                return str(maho["id"]), int(maho["x"]), int(maho["y"])

        return None

    def get_opponent_pos(self) -> tuple[int, int] | None:
        """Convenience wrapper returning (x, y) of the closest opponent target or None."""
        target = self.get_opponent_target()
        if target is None:
            return None
        return target[1], target[2]

    def get_closest_target(
        self,
        my_x: int,
        my_y: int,
        ignore_id: str | None = None,
        ignore_kind: str | None = None,
    ) -> tuple[str, str, int, int] | None:
        """For Mahoraga: return (target_id, target_kind, x, y) of closest alive Sukuna/Gojo."""
        now = time.time()
        data = _read_state()
        target = self._find_closest_instance(
            data,
            now,
            kinds=("sukuna", "gojo"),
            my_pos=(int(my_x), int(my_y)),
            max_age=3.5,
            ignore_id=ignore_id,
            ignore_kind=ignore_kind,
        )
        if target is None:
            return None
        return str(target["id"]), str(target["kind"]), int(target["x"]), int(target["y"])

    def try_claim_attack_turn(self, cooldown_sec: float = 9.0) -> tuple[str, int, int] | None:
        """Claim an attack turn against the closest alive rival instance, returning (target_id, x, y)."""
        if not self.battle_enabled:
            return None
        now = time.time()
        data = _read_state()
        my_pos = self._my_pos(data)
        opp = self._find_closest_instance(data, now, kinds=(self.other,), my_pos=my_pos, max_age=3.5)
        if opp is None:
            return None

        last_ts = float(data.get("last_battle_ts", 0.0))
        last_atk = data.get("last_attacker", "")
        elapsed = now - last_ts

        if elapsed < cooldown_sec:
            return None
        if last_atk == self.id and elapsed < cooldown_sec * 1.8:
            return None

        data["last_battle_ts"] = now
        data["last_attacker"] = self.id
        _write_state(data)
        return str(opp["id"]), int(opp["x"]), int(opp["y"])

    def start_domain_clash(self, clash_duration: float = 4.6) -> dict | None:
        """Start a global domain clash forcing ALL other alive Gojo & Sukuna instances to expand too.

        Win rate when both factions are present: Sukuna 60%, Gojo 40%.
        """
        now = time.time()
        data = _read_state()
        instances = self._get_instances(data)

        participants: list[dict] = []
        others: list[dict] = []
        has_gojo = self.name == "gojo"
        has_sukuna = self.name == "sukuna"

        my_pos = self._my_pos(data)
        if my_pos is not None:
            participants.append({"id": self.id, "kind": self.name, "x": my_pos[0], "y": my_pos[1]})

        for inst_id, info in instances.items():
            if not isinstance(info, dict):
                continue
            kind = str(info.get("kind", ""))
            if kind not in ("gojo", "sukuna"):
                continue
            if (now - float(info.get("ts", 0.0))) >= 3.5:
                continue
            if inst_id == self.id:
                continue
            others.append(info)
            participants.append(info)
            if kind == "gojo":
                has_gojo = True
            elif kind == "sukuna":
                has_sukuna = True

        if not others:
            return None

        mid_x = int(sum(int(p["x"]) for p in participants) / len(participants))
        mid_y = int(sum(int(p["y"]) for p in participants) / len(participants))

        if has_gojo and has_sukuna:
            winner = "gojo" if random.random() < 0.40 else "sukuna"
        else:
            winner = self.name

        clash = self._append_event(
            data,
            "domain_clash",
            target_id=None,
            extra={
                "initiator": self.name,
                "initiator_id": self.id,
                "winner": winner,
                "mid_x": mid_x,
                "mid_y": mid_y,
                "resolve_at": now + clash_duration,
            },
            now=now,
        )
        data["last_battle_ts"] = now + clash_duration + 4.0
        _write_state(data)
        self._remember_event(str(clash["id"]))
        return clash

    def poll_domain_clash(self) -> dict | None:
        """Return a new domain_clash event for ANY other alive Gojo/Sukuna instance."""
        if self.name not in ("gojo", "sukuna"):
            return None
        now = time.time()
        data = _read_state()
        events = data.get("events")
        if not isinstance(events, list):
            return None

        for ev in events:
            if not isinstance(ev, dict) or ev.get("type") != "domain_clash":
                continue
            eid = str(ev.get("id", ""))
            if not eid or eid in self._seen_event_ids:
                continue
            if ev.get("by") == self.id or ev.get("initiator_id") == self.id:
                continue
            self._remember_event(eid)
            ev_ts = float(ev.get("ts", 0.0))
            if ev_ts < self.created_at or (now - ev_ts) > 4.0:
                continue
            return ev
        return None

    def send_ultimate_defeat(self, target_id: str | None = None) -> None:
        """Send an ultimate defeat event targeted strictly at target_id."""
        if target_id is None:
            opp = self.get_opponent_target()
            if opp is None:
                return
            target_id = opp[0]
        now = time.time()
        data = _read_state()
        self._append_event(data, "ultimate_defeat", target_id=target_id, now=now)
        _write_state(data)

    def poll_ultimate_defeat(self) -> bool:
        """Return True ONLY if an ultimate_defeat event was addressed specifically to self.id."""
        now = time.time()
        data = _read_state()
        events = data.get("events")
        if not isinstance(events, list):
            return False

        for ev in events:
            if not isinstance(ev, dict) or ev.get("type") != "ultimate_defeat":
                continue
            eid = str(ev.get("id", ""))
            if not eid or eid in self._seen_event_ids:
                continue
            if ev.get("target_id") != self.id:
                continue
            self._remember_event(eid)
            ev_ts = float(ev.get("ts", 0.0))
            if ev_ts >= self.created_at and (now - ev_ts) < 4.0:
                return True
        return False

    def send_force(self, kind: str, fx: int, fy: int, target_id: str | None = None) -> None:
        """Send pull (Blue/蒼) or push (Red/赫) force to target_id (or broadcast to non-same-kind instances)."""
        now = time.time()
        data = _read_state()
        self._append_event(
            data,
            "force",
            target_id=target_id,
            extra={"kind": kind, "x": int(fx), "y": int(fy)},
            now=now,
        )
        _write_state(data)

    def poll_force(self) -> dict | None:
        """Poll a force event targeting self.id, an enemy Mahoraga within range, or non-same-kind broadcast."""
        now = time.time()
        data = _read_state()
        events = data.get("events")
        if not isinstance(events, list):
            return None

        my_pos = self._my_pos(data)
        for ev in events:
            if not isinstance(ev, dict) or ev.get("type") != "force":
                continue
            eid = str(ev.get("id", ""))
            if not eid or eid in self._seen_event_ids:
                continue
            if ev.get("by") == self.id or ev.get("by_kind") == self.name:
                continue

            target_id = ev.get("target_id")
            applies = False
            if target_id == self.id:
                applies = True
            elif target_id is None:
                # Broadcast to non-same-kind instances (excluding own summoned Mahoraga)
                if not (self.name == "mahoraga" and self.master_id and ev.get("by") == self.master_id):
                    applies = True
            elif self.name == "mahoraga" and (not self.master_id or ev.get("by") != self.master_id):
                # Enemy Mahoraga within range is also affected even when force targeted a specific rival
                if my_pos is None:
                    applies = True
                else:
                    fx = int(ev.get("x", 0))
                    fy = int(ev.get("y", 0))
                    if math.hypot(my_pos[0] - fx, my_pos[1] - fy) <= _MAHO_FORCE_RANGE:
                        applies = True

            if not applies:
                continue

            self._remember_event(eid)
            ev_ts = float(ev.get("ts", 0.0))
            if ev_ts >= self.created_at and (now - ev_ts) < 3.0:
                return ev
        return None

    def send_slash_hit(self, skill: str, target_id: str) -> None:
        """Send a slash hit event targeted strictly at target_id."""
        now = time.time()
        data = _read_state()
        self._append_event(
            data,
            "slash_hit",
            target_id=target_id,
            extra={"skill": skill},
            now=now,
        )
        _write_state(data)

    def poll_slash_hit(self) -> str | None:
        """Return slash skill name ONLY if addressed specifically to self.id."""
        now = time.time()
        data = _read_state()
        events = data.get("events")
        if not isinstance(events, list):
            return None

        for ev in events:
            if not isinstance(ev, dict) or ev.get("type") != "slash_hit":
                continue
            eid = str(ev.get("id", ""))
            if not eid or eid in self._seen_event_ids:
                continue
            if ev.get("target_id") != self.id:
                continue
            self._remember_event(eid)
            ev_ts = float(ev.get("ts", 0.0))
            if ev_ts >= self.created_at and (now - ev_ts) < 3.0:
                return str(ev.get("skill", "dismantle"))
        return None

    def send_mahoraga_kill(self, cause: str) -> None:
        """Broadcast a fatal Domain or Middle-Click Ultimate hit that vaporizes Mahoraga."""
        now = time.time()
        data = _read_state()
        self._append_event(
            data,
            "mahoraga_kill",
            target_id=None,
            extra={"cause": cause},
            now=now,
        )
        _write_state(data)

    def poll_mahoraga_kill(self) -> dict | None:
        """For Mahoraga: ONLY accept whitelisted fatal hits occurring AFTER spawn from non-master."""
        now = time.time()
        data = _read_state()
        events = data.get("events")
        if not isinstance(events, list):
            return None

        for ev in events:
            if not isinstance(ev, dict) or ev.get("type") != "mahoraga_kill":
                continue
            eid = str(ev.get("id", ""))
            if not eid or eid in self._seen_event_ids:
                continue
            self._remember_event(eid)
            ev_ts = float(ev.get("ts", 0.0))
            if ev_ts < self.created_at or (now - ev_ts) > 4.0:
                continue
            if ev.get("cause") not in ("void", "domain", "hollow_purple", "world_slash"):
                continue
            if self.master_id and ev.get("by") == self.master_id:
                continue
            return ev
        return None

    def send_master_died(self) -> None:
        """Broadcast that this Sukuna (Mahoraga's summoner) was defeated or exited."""
        now = time.time()
        data = _read_state()
        self._append_event(
            data,
            "master_died",
            target_id=None,
            extra={"master_id": self.id},
            now=now,
        )
        _write_state(data)

    def poll_master_died(self) -> bool:
        """For summoned Mahoraga: return True ONLY if its own master_id died AFTER spawn."""
        if not self.master_id:
            return False
        now = time.time()
        data = _read_state()
        events = data.get("events")
        if not isinstance(events, list):
            return False

        for ev in events:
            if not isinstance(ev, dict) or ev.get("type") != "master_died":
                continue
            eid = str(ev.get("id", ""))
            if not eid or eid in self._seen_event_ids:
                continue
            if ev.get("by") != self.master_id:
                continue
            self._remember_event(eid)
            ev_ts = float(ev.get("ts", 0.0))
            if ev_ts >= self.created_at and (now - ev_ts) < 4.0:
                return True
        return False

    def send_erase_kill(self, target_id: str) -> None:
        """300%+ Giant Mahoraga attack completely erases the specific target_id from the desktop."""
        now = time.time()
        data = _read_state()
        self._append_event(data, "erase_kill", target_id=target_id, now=now)
        _write_state(data)

    def send_apocalypse_erase_all(self) -> None:
        """670%+ Mahoraga Roar: indiscriminately erases ALL Sukuna & Gojo instances (even summoner!)."""
        now = time.time()
        data = _read_state()
        self._append_event(data, "erase_kill", target_id="*", extra={"cause": "roar_670"}, now=now)
        _write_state(data)

    def poll_erase_kill(self) -> bool:
        """Return True if an erase_kill event was addressed to self.id or broadcast '*' (670% Roar)."""
        now = time.time()
        data = _read_state()
        events = data.get("events")
        if not isinstance(events, list):
            return False

        for ev in events:
            if not isinstance(ev, dict) or ev.get("type") != "erase_kill":
                continue
            eid = str(ev.get("id", ""))
            if not eid or eid in self._seen_event_ids:
                continue
            if ev.get("by") == self.id:
                continue
            if ev.get("target_id") not in (self.id, "*"):
                continue
            self._remember_event(eid)
            ev_ts = float(ev.get("ts", 0.0))
            if ev_ts >= self.created_at and (now - ev_ts) < 4.0:
                return True
        return False

    def cleanup(self) -> None:
        """Remove this instance from data['instances']."""
        try:
            data = _read_state()
            instances = data.get("instances")
            if isinstance(instances, dict) and self.id in instances:
                del instances[self.id]
                _write_state(data)
        except Exception:
            pass
