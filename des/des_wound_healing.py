"""
des_wound_healing.py
====================
Discrete Event Simulation (DES) of the nanobot wound-healing model,
implemented on top of Mesa's event scheduling API
(mesa.experimental.devs.DEVSimulator).

Requirements: Mesa 3.3.1 (see requirements.txt)
Run:
    python des_wound_healing.py --experiment --seeds 0 19 --out results
"""

from __future__ import annotations

import argparse
import csv
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import mesa
import numpy as np
from mesa import Agent, Model
from mesa.experimental.devs import DEVSimulator


# ---------------------------------------------------------------------------
# Constants (identical to the CA / earlier DES)
# ---------------------------------------------------------------------------
GRID_W = GRID_H = 40
WOUND_CX, WOUND_CY = 20, 20
WOUND_RX, WOUND_RY = 12, 9
N_INFECTION = 4
INF_RADIUS = 3
INF_B0 = 0.6

B_GROWTH = 0.02
B_KILL = 0.004
INF_PROB = 0.01
BODY_HEAL = 0.02
SIG_FADE = 0.05
MARK_FADE = 0.05

BOT_COUNTS = {"scout": 20, "cleaner": 40, "carrier": 40}
FUEL = 300
MED = 30
RAND_MOVE = 0.15
TRAVEL = 0.5
CLEAN_KILL = 0.2
CARR_HEAL = 0.25
SCOUT_BOOST = 2.0

CHECK_STOP = 1.0
END_TIME = 400.0
TARGET = 0.95

HEALTHY, DAMAGED, INFECTED, HEALING = 0, 1, 2, 3
NO_BOT, SCOUT, CLEANER, CARRIER = 0, 1, 2, 3


# ---------------------------------------------------------------------------
# GridCell as a Mesa Agent
# ---------------------------------------------------------------------------
class GridCell(Agent):
    """Each patch is an agent, so we can schedule events on it."""

    def __init__(self, uid, model: "WoundModel", x: int, y: int):
        # Mesa 3: Agent takes the model first and assigns unique_id itself
        super().__init__(model)
        self.x, self.y = x, y
        self.state = HEALTHY
        self.bacteria = 0.0
        self.healing = 0.0
        self.signal = 0.0
        self.marker = 0.0
        self.bot_role = NO_BOT
        self.bot_fuel = 0
        self.bot_medicine = 0
        self.reserved_by = None   # agent id of the bot that reserved this cell
        self.neighbours: List["GridCell"] = []


# ---------------------------------------------------------------------------
# Mesa Model with DES scheduling
# ---------------------------------------------------------------------------
class WoundModel(Model):
    def __init__(self, mode="signal", seed=0, stop_at_95=True):
        super().__init__(seed=seed)
        # Mesa 3.3.1 keeps event scheduling in a separate simulator object.
        # setup() must be called before any event is scheduled.
        self.simulator = DEVSimulator()
        self.simulator.setup(self)
        self.mode = mode
        self.stop_at_95 = stop_at_95
        self.finished = False
        self.healed = [0.0]   # % of wound healthy at time 0, 1, 2, ... (for graphs)
        self.stop_time: Optional[float] = None
        self.healed_fraction = 0.0

        # Build grid
        self.cells: List[List[GridCell]] = []
        uid = 0
        for y in range(GRID_H):
            row = []
            for x in range(GRID_W):
                c = GridCell(uid, self, x, y)
                uid += 1
                row.append(c)
            self.cells.append(row)

        # Link neighbours (8-neighbourhood)
        for y in range(GRID_H):
            for x in range(GRID_W):
                c = self.cells[y][x]
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < GRID_W and 0 <= ny < GRID_H:
                            c.neighbours.append(self.cells[ny][nx])

        self.wound_cells = [c for row in self.cells for c in row
                            if self._in_oval(c.x, c.y)]

        self._setup_initial()

        # Schedule the first round of events (recurring via self-scheduling)
        for row in self.cells:
            for c in row:
                self.schedule_event(self._update_tissue, at=self.time + 0.0,
                                    args=(c,))
                self.schedule_event(self._update_signal, at=self.time + 0.1,
                                    args=(c,))
                self.schedule_event(self._update_marker, at=self.time + 0.2,
                                    args=(c,))
                if c.bot_role != NO_BOT:
                    self.schedule_event(self._bot_step, at=self.time + 0.0,
                                        args=(c,))

        self.schedule_event(self._check_stop, at=CHECK_STOP)
        self.schedule_event(self._end_sim, at=END_TIME)

    # -- event scheduling (wrappers around Mesa's DEVSimulator) ------------
    @property
    def time(self) -> float:
        """Current simulation time, taken from the simulator clock."""
        return self.simulator.time

    def schedule_event(self, function, at=None, after=None, args=()):
        """Schedule `function(*args)` at an absolute time `at`
        or `after` a delay from now (give exactly one of them)."""
        if (at is None) == (after is None):
            raise ValueError("give exactly one of `at` or `after`")
        if at is not None:
            return self.simulator.schedule_event_absolute(
                function, at, function_args=list(args))
        return self.simulator.schedule_event_relative(
            function, after, function_args=list(args))

    # -- geometry ----------------------------------------------------------
    @staticmethod
    def _in_oval(x, y):
        return ((x - WOUND_CX) / WOUND_RX) ** 2 + \
               ((y - WOUND_CY) / WOUND_RY) ** 2 <= 1.0

    @staticmethod
    def _in_ring(x, y):
        d2 = (x - WOUND_CX) ** 2 + (y - WOUND_CY) ** 2
        return 12 ** 2 <= d2 <= 16 ** 2

    def _setup_initial(self):
        for c in self.wound_cells:
            c.state = DAMAGED

        damaged = [c for c in self.wound_cells if c.state == DAMAGED]
        for _ in range(N_INFECTION):
            if not damaged:
                break
            seed = self.random.choice(damaged)
            for c in damaged:
                if (c.x - seed.x) ** 2 + (c.y - seed.y) ** 2 <= INF_RADIUS ** 2:
                    c.state = INFECTED
                    c.bacteria = INF_B0

        if self.mode == "none":
            return
        ring = [c for row in self.cells for c in row
                if self._in_ring(c.x, c.y) and not self._in_oval(c.x, c.y)]
        self.random.shuffle(ring)
        roles = ([SCOUT] * BOT_COUNTS["scout"]
                 + [CLEANER] * BOT_COUNTS["cleaner"]
                 + [CARRIER] * BOT_COUNTS["carrier"])
        for c, role in zip(ring, roles):
            c.bot_role = role
            c.bot_fuel = FUEL
            c.bot_medicine = MED

    # -- Event handlers ----------------------------------------------------
    def _update_tissue(self, cell: GridCell):
        if cell.state == HEALTHY:
            self.schedule_event(self._update_tissue, after=1.0, args=(cell,))
            return

        if cell.state == INFECTED:
            cell.bacteria += B_GROWTH * cell.bacteria * (1 - cell.bacteria) - B_KILL
            if cell.bacteria <= 0:
                cell.state = DAMAGED
                cell.bacteria = 0

        if cell.state in (DAMAGED, HEALING):
            pressure = sum(n.bacteria for n in cell.neighbours
                           if n.state == INFECTED)
            if self.random.random() < INF_PROB * pressure:
                cell.state = INFECTED
                cell.bacteria = 0.1

            if any(n.state == HEALTHY for n in cell.neighbours):
                cell.healing += BODY_HEAL * (0.5 + self.random.random())
                if cell.healing >= 1.0 and cell.state != INFECTED:
                    cell.state = HEALTHY
                    cell.healing = 0.0
                    cell.bacteria = 0.0
                elif cell.state == DAMAGED:
                    cell.state = HEALING   # display only: shows green like the ABM

        self.schedule_event(self._update_tissue, after=1.0, args=(cell,))

    def _update_signal(self, cell: GridCell):
        if cell.state == HEALTHY:
            cell.signal = 0.0
        else:
            nb = sum(n.signal for n in cell.neighbours) / 8.0
            cell.signal = (0.5 * cell.signal + 0.5 * nb) * (1 - SIG_FADE)
        self.schedule_event(self._update_signal, after=1.0, args=(cell,))

    def _update_marker(self, cell: GridCell):
        if cell.state == HEALTHY:
            cell.marker = 0.0
        else:
            nb = sum(n.marker for n in cell.neighbours) / 8.0
            cell.marker = (0.5 * cell.marker + 0.5 * nb) * (1 - MARK_FADE)
        self.schedule_event(self._update_marker, after=1.0, args=(cell,))

    def _bot_step(self, cell: GridCell):
        if cell.bot_role == NO_BOT:
            return

        cell.bot_fuel -= 1
        if cell.bot_fuel <= 0 or cell.bot_medicine <= 0:
            cell.bot_role = NO_BOT
            cell.bot_fuel = 0
            cell.bot_medicine = 0
            return

        working = False
        if cell.bot_role == SCOUT:
            cell.marker = min(2.0, cell.marker + SCOUT_BOOST)
        elif cell.bot_role == CLEANER and cell.state == INFECTED:
            cell.bacteria = max(0.0, cell.bacteria - CLEAN_KILL)
            cell.bot_medicine -= 1
            if cell.bacteria == 0:
                cell.state = DAMAGED
            working = True
        elif cell.bot_role == CARRIER and cell.state in (DAMAGED, HEALING):
            cell.healing += CARR_HEAL
            cell.bot_medicine -= 1
            if cell.healing >= 1.0 and cell.state != INFECTED:
                cell.state = HEALTHY
                cell.healing = 0.0
            else:
                cell.state = HEALING   # display only: shows green like the ABM
            working = True

        if working:
            self.schedule_event(self._bot_step, after=1.0, args=(cell,))
            return

        free = [n for n in cell.neighbours
                if n.bot_role == NO_BOT and n.reserved_by is None]
        if not free:
            self.schedule_event(self._bot_step, after=1.0, args=(cell,))
            return

        if self.mode == "random" or self.random.random() < RAND_MOVE:
            target = self.random.choice(free)
        else:
            best = max(n.signal + n.marker for n in free)
            cand = [n for n in free
                    if abs((n.signal + n.marker) - best) < 1e-9]
            target = self.random.choice(cand)

        target.reserved_by = cell.unique_id
        self.schedule_event(self._arrive, after=TRAVEL, args=(cell, target))

    def _arrive(self, src: GridCell, dst: GridCell):
        if dst.reserved_by != src.unique_id:
            self.schedule_event(self._bot_step, after=1.0, args=(src,))
            return
        dst.bot_role = src.bot_role
        dst.bot_fuel = src.bot_fuel
        dst.bot_medicine = src.bot_medicine
        dst.reserved_by = None
        src.bot_role = NO_BOT
        src.bot_fuel = 0
        src.bot_medicine = 0
        self.schedule_event(self._bot_step, after=1.0, args=(dst,))

    def _check_stop(self):
        total = len(self.wound_cells)
        healed = sum(1 for c in self.wound_cells if c.state == HEALTHY)
        self.healed_fraction = healed / total
        self.healed.append(self.healed_fraction * 100)
        if self.stop_at_95 and self.healed_fraction >= TARGET:
            self.stop_time = self.time
            self.finished = True
            return  # no reschedule -> stops
        self.schedule_event(self._check_stop, after=CHECK_STOP)

    def _end_sim(self):
        self.finished = True

    # -- convenience -------------------------------------------------------
    def run_until(self, end_time: float):
        """Process every event up to and including `end_time`."""
        self.simulator.run_until(end_time)

    def state_grid(self) -> np.ndarray:
        """Tissue states as an array indexed [x, y], same layout as abm/swarm.py."""
        grid = np.zeros((GRID_W, GRID_H), dtype=int)
        for row in self.cells:
            for c in row:
                grid[c.x, c.y] = c.state
        return grid

    def bot_positions(self, role: int):
        """(x, y) of every active nanobot with the given role."""
        return [(c.x, c.y) for row in self.cells for c in row if c.bot_role == role]

    def run_until_finished(self):
        while not self.finished:
            self.simulator.run_next_event()   # process the next event in time order


# ---------------------------------------------------------------------------
# Experiment driver (same output format as before)
# ---------------------------------------------------------------------------
def run_one(mode, seed):
    m = WoundModel(mode=mode, seed=seed)
    m.run_until_finished()
    healed = sum(1 for c in m.wound_cells if c.state == HEALTHY)
    infected = sum(1 for row in m.cells for c in row if c.state == INFECTED)
    return {
        "mode": mode,
        "seed": seed,
        "stop_time": m.stop_time,
        "final_time": m.time,
        "healed_fraction": healed / len(m.wound_cells),
        "infected_cells": infected,
    }


def run_experiment(seeds=range(20), out_dir: Optional[Path] = None):
    rows = []
    for mode in ("signal", "random", "none"):
        for s in seeds:
            r = run_one(mode, s)
            rows.append(r)
            print(f"{mode:>7s} seed={s:02d}  stop={r['stop_time']}  "
                  f"healed={r['healed_fraction']:.3f}  "
                  f"infected={r['infected_cells']}")
    _summary(rows)
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / "des-mesa-table.csv"
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"Wrote {path}")


def _summary(rows):
    import statistics
    print("\n=== Summary (Mesa DES) ===")
    for mode in ("signal", "random", "none"):
        sub = [r for r in rows if r["mode"] == mode]
        reached = [r["stop_time"] for r in sub if r["stop_time"] is not None]
        healed = statistics.mean(r["healed_fraction"] for r in sub) * 100
        inf = statistics.mean(r["infected_cells"] for r in sub)
        if reached:
            print(f"{mode:<8} {len(reached):>2}/{len(sub)}  "
                  f"mean={statistics.mean(reached):.1f}  "
                  f"sd={statistics.pstdev(reached):.1f}  "
                  f"healed={healed:.1f}%  infected={inf:.1f}")
        else:
            print(f"{mode:<8}  0/{len(sub)}  did not heal  "
                  f"healed={healed:.1f}%  infected={inf:.1f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--experiment", action="store_true")
    ap.add_argument("--seeds", nargs=2, type=int, default=[0, 19])
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    if args.experiment or args.out:
        run_experiment(range(args.seeds[0], args.seeds[1] + 1), args.out)
    else:
        print(run_one("signal", 0))