"""Resource Governor: decides how much heavy work may run at the same time on THIS computer.

Nothing in ChopScene hard-codes "run N things at once". Every parallel step asks the governor, which looks at the
machine right now (CPU threads, free RAM, how busy the CPU already is, swap pressure, battery) and answers:

* ``slot(kind)``        a blocking permit for one heavy task (used for renders). At least one task always runs.
                        More are admitted only while there is free RAM, spare CPU and no memory pressure, and
                        the allowance grows one task at a time (and halves when the machine struggles).
* ``workers_for(kind)`` how many workers to start for a job that is split up front (transcription chunks).
* ``throttle(kind)``    called before each unit of work; waits while the machine is under pressure.

The user can choose Auto (default), Gentle (keeps the laptop quiet) or Maximum in Settings.
"""
from __future__ import annotations

import os
import threading
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass

import psutil

from . import cancel

GB = 1024 ** 3
MODES = ("auto", "gentle", "max")

# kind -> what one task of that kind roughly costs and how far it may be spread
KINDS = {
    "render":  {"ram": 1.0 * GB, "min_threads": 2, "cap": 4, "cpu_gated": True},
    "whisper": {"ram": 1.5 * GB, "min_threads": 2, "cap": 4, "cpu_gated": False},
    "upscale": {"ram": 1.5 * GB, "min_threads": 2, "cap": 1, "cpu_gated": False},   # AI upscaling: the graphics chip is the limit, one at a time
}

# how long to wait after admitting a task before judging the machine again (CPU/RAM readings need time to move)
SETTLE_SECONDS = 4.0
CPU_LIMIT = {"auto": 82.0, "gentle": 55.0, "max": 96.0}
RESERVE_FRACTION = {"auto": 0.12, "gentle": 0.25, "max": 0.06}


def mode() -> str:
    m = (os.environ.get("CHOPSCENE_RESOURCES") or "auto").strip().lower()
    return m if m in MODES else "auto"


@dataclass
class Snapshot:
    logical: int
    physical: int
    ram_total: int
    ram_avail: int
    cpu: float           # whole-machine CPU %, smoothed over a few seconds
    swap_in_rate: float  # bytes/s read back from swap recently (a sign of RAM pressure)
    on_battery: bool
    disk_free: int


class Governor:
    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._active: dict[str, int] = {k: 0 for k in KINDS}
        self._unsettled: deque[tuple[float, float]] = deque()      # (time admitted, declared RAM bytes)
        self._last_admit = 0.0
        self._ramp: dict[str, int] = {"render": 2, "whisper": 99, "upscale": 1}   # renders: start with 2, then grow/shrink
        self._pressure_until = 0.0
        self._cpu_hist: deque[float] = deque(maxlen=4)
        self._swap_prev: tuple[float, int] | None = None
        self._swap_rate = 0.0
        self._battery_checked = 0.0
        self._on_battery = False
        self._started = False
        self._data_dir = None
        self.snap = self._read()

    # ---------------------------------------------------------------- measuring
    def _read(self) -> Snapshot:
        vm = psutil.virtual_memory()
        try:
            disk = psutil.disk_usage(str(self._data_dir or os.getcwd())).free
        except Exception:
            disk = 0
        return Snapshot(
            logical=psutil.cpu_count() or 1, physical=psutil.cpu_count(logical=False) or (psutil.cpu_count() or 1),
            ram_total=vm.total, ram_avail=vm.available,
            cpu=(sum(self._cpu_hist) / len(self._cpu_hist)) if self._cpu_hist else 0.0,
            swap_in_rate=self._swap_rate, on_battery=self._on_battery, disk_free=disk)

    def start(self, data_dir=None) -> None:
        if self._started:
            return
        self._started = True
        self._data_dir = data_dir
        psutil.cpu_percent(interval=None)
        threading.Thread(target=self._sampler, daemon=True, name="governor").start()

    def _sampler(self) -> None:
        while True:
            try:
                self._cpu_hist.append(psutil.cpu_percent(interval=None))
                now = time.time()
                swap = psutil.swap_memory()
                if self._swap_prev:
                    dt = max(0.5, now - self._swap_prev[0])
                    self._swap_rate = max(0.0, (swap.sin - self._swap_prev[1]) / dt)
                self._swap_prev = (now, swap.sin)
                if now - self._battery_checked > 15:
                    self._battery_checked = now
                    b = psutil.sensors_battery()
                    self._on_battery = bool(b and not b.power_plugged)
                self.snap = self._read()
                if self._pressure_now(self.snap):
                    self._pressure_until = now + 15
                    with self._cond:
                        for k in self._ramp:
                            if k == "render":
                                self._ramp[k] = max(1, self._ramp[k] // 2)
                with self._cond:
                    self._cond.notify_all()
            except Exception:
                pass
            time.sleep(1.0)

    def _reserve(self, snap: Snapshot) -> float:
        return max(1.5 * GB, snap.ram_total * RESERVE_FRACTION[mode()])

    def _pressure_now(self, snap: Snapshot) -> bool:
        return snap.ram_avail < self._reserve(snap) * 0.85 or snap.swap_in_rate > 50 * 1024 * 1024

    def pressure(self) -> bool:
        return time.time() < self._pressure_until

    # ---------------------------------------------------------------- limits
    def _cap(self, kind: str, ram_each: float | None = None) -> int:
        """Most tasks of this kind that make sense on this machine, ignoring what is running right now."""
        k, s, m = KINDS[kind], self.snap, mode()
        ram = ram_each if ram_each is not None else k["ram"]
        usable_threads = max(1, s.logical - (1 if (s.logical > 2 and m != "max") else 0))
        if m == "gentle":
            usable_threads = max(1, s.physical // 2)
        cap = min(k["cap"], max(1, usable_threads // k["min_threads"]))
        if ram:
            free = s.ram_avail - self._reserve(s)
            cap = min(cap, max(1, int(free // ram)))
        if m == "gentle":
            cap = min(cap, 2)
        if m == "auto" and s.on_battery:
            cap = min(cap, 2)
        return max(1, cap)

    def workers_for(self, kind: str, ram_each: float | None = None, limit: int | None = None) -> int:
        n = self._cap(kind, ram_each)
        if limit:
            n = min(n, limit)
        if self.pressure():
            n = max(1, n // 2)
        return n

    def threads_for(self, kind: str, concurrent: int = 1) -> int:
        s = self.snap
        usable = max(1, s.logical - (1 if (s.logical > 2 and mode() != "max") else 0))
        if mode() == "gentle":
            usable = max(1, s.physical // 2)
        return max(KINDS[kind]["min_threads"] if usable >= KINDS[kind]["min_threads"] else 1, usable // max(1, concurrent))

    def _may_admit_extra(self, kind: str, ram: float) -> bool:
        k, s = KINDS[kind], self.snap
        if self._active[kind] >= min(self._cap(kind, ram), self._ramp[kind]):
            return False
        if self.pressure():
            return False
        now = time.time()
        if now - self._last_admit < SETTLE_SECONDS:
            return False
        if k["cpu_gated"] and s.cpu > CPU_LIMIT[mode()]:
            return False
        while self._unsettled and now - self._unsettled[0][0] > 12:
            self._unsettled.popleft()
        unsettled = sum(r for _, r in self._unsettled)
        return s.ram_avail - unsettled - ram >= self._reserve(s)

    # ---------------------------------------------------------------- permits
    @contextmanager
    def slot(self, kind: str, ram: float | None = None, on_wait=None):
        """Wait for permission to start one heavy task. Yields how many CPU threads it should use."""
        k = KINDS[kind]
        ram = k["ram"] if ram is None else ram
        ev = cancel.current_event()
        with self._cond:
            waited = False
            while True:
                if ev is not None and ev.is_set():
                    raise cancel.Cancelled()
                if sum(self._active.values()) == 0 or self._may_admit_extra(kind, ram):
                    break   # something may always run; more only when the machine has room
                if not waited and on_wait:
                    on_wait()
                waited = True
                self._cond.wait(0.5)
            self._active[kind] += 1
            concurrent = self._active[kind]
            self._last_admit = time.time()
            self._unsettled.append((self._last_admit, ram))
        pressure_seen = False
        try:
            yield self.threads_for(kind, concurrent)
        finally:
            pressure_seen = self.pressure()
            with self._cond:
                self._active[kind] -= 1
                s = self.snap
                healthy = (not pressure_seen) and s.ram_avail - self._reserve(s) > ram
                if kind == "render":
                    if healthy:
                        self._ramp[kind] = min(KINDS[kind]["cap"], self._ramp[kind] + 1)
                    elif pressure_seen:
                        self._ramp[kind] = max(1, self._ramp[kind] // 2)
                self._cond.notify_all()

    @contextmanager
    def hold(self, kind: str):
        """Count one unit of already-admitted work (so the status line is honest)."""
        with self._cond:
            self._active[kind] += 1
        try:
            yield
        finally:
            with self._cond:
                self._active[kind] -= 1
                self._cond.notify_all()

    def free_ram(self) -> int:
        """Memory free at this moment (the snapshot can be a second old)."""
        return psutil.virtual_memory().available

    def wait_for_ram(self, need: float, own: int = 0, grace: float = 6.0, on_wait=None) -> bool:
        """Wait until `need` bytes are free. While other ChopScene work is running that is worth waiting for: it will
        give its memory back. Once nothing but the caller (`own` permits) is left, give up after `grace` seconds, because
        then the memory is used by other programs. Never waits forever; returns whether there is enough."""
        alone_since = None
        told = False
        while self.free_ram() < need:
            cancel.check()
            now = time.time()
            if sum(self._active.values()) > own:
                alone_since = None
            else:
                alone_since = alone_since or now
                if now - alone_since >= grace:
                    return False
            if on_wait and not told:
                on_wait()
                told = True
            time.sleep(0.5)
        return True

    def throttle(self, kind: str, max_wait: float = 60.0) -> None:
        """Before starting another unit of an already-parallel job: wait while the machine is struggling,
        unless nothing else of this kind is running (progress must never stall completely)."""
        ev = cancel.current_event()
        end = time.time() + max_wait
        while self.pressure() and self._active[kind] > 1 and time.time() < end:
            if ev is not None and ev.is_set():
                raise cancel.Cancelled()
            time.sleep(0.5)

    # ---------------------------------------------------------------- reporting
    def status(self) -> dict:
        s = self.snap
        render_cap = min(self._cap("render"), self._ramp["render"])
        return {
            "mode": mode(),
            "cores": s.logical, "physical_cores": s.physical,
            "ram_total_gb": round(s.ram_total / GB, 1), "ram_free_gb": round(s.ram_avail / GB, 1),
            "cpu_percent": round(s.cpu), "on_battery": s.on_battery, "pressure": self.pressure(),
            "disk_free_gb": round(s.disk_free / GB, 1),
            "active": dict(self._active),
            "limits": {"render": render_cap, "whisper": self._cap("whisper"), "upscale": 1},
        }

    def describe(self) -> str:
        st = self.status()
        bits = [f"{st['cores']} threads", f"{st['ram_free_gb']} GB free"]
        if st["on_battery"]:
            bits.append("on battery")
        if st["pressure"]:
            bits.append("memory is tight, slowing down")
        return ", ".join(bits)


governor = Governor()
