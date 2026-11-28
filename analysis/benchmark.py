"""
benchmark.py - computing resources and time precision of the ABM and the DES model

Run from the project folder:
    python analysis/benchmark.py            (20 runs per configuration)
    python analysis/benchmark.py --quick    (5 runs per configuration)

Prints three tables to the terminal:
  1. Run time, CPU time, peak memory and amount of work for each model and configuration
  2. Where the DES run time goes: model rules vs managing the event list
  3. Time precision: when exactly the wound reached 95% healed
"""
import argparse, gc, os, platform, statistics as st, sys, time, tracemalloc

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "abm"), os.path.join(HERE, "..", "des")]

import mesa
import numpy as np
import swarm as abm
import des_wound_healing as des

T_END = 400
CONFIGS = [("signal", "Signal-following"), ("random", "Random swarm"), ("none", "No nanobots")]


# --------------------------------------------------------------------------- runners
def run_abm(mode, seed):
    m = abm.Wound(mode, seed)
    work = 0
    for _ in range(T_END):
        work += 3 + len(m.agents)   # tissue update + chemical update + record, plus one action per active nanobot
        m.step()
    return m, T_END, work


def run_des(mode, seed):
    m = des.WoundModel(mode, seed, stop_at_95=False)
    sim, events = m.simulator, 0
    while sim.time < T_END and not m.finished:
        sim.run_next_event()
        events += 1
    return m, events, events


def timed(fn, mode, seed):
    gc.collect()
    w0, c0 = time.perf_counter(), time.process_time()
    out = fn(mode, seed)
    return time.perf_counter() - w0, time.process_time() - c0, out


def peak_mb(fn, mode, seed):
    gc.collect()
    tracemalloc.start()
    fn(mode, seed)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return peak / 1e6


# --------------------------------------------------------------------------- DES overhead
class TimedDES(des.WoundModel):
    """Same model; records how long the model rules take, so the rest is event-list cost."""
    def __init__(self, *a, **k):
        self.t_rules = 0.0
        self.t_sched = 0.0
        super().__init__(*a, **k)

    def schedule_event(self, *a, **k):
        t = time.perf_counter()
        r = super().schedule_event(*a, **k)
        self.t_sched += time.perf_counter() - t
        return r

    def _wrap(self, f, *a):
        s0, t = self.t_sched, time.perf_counter()
        f(*a)
        # time inside the handler, minus the scheduling it did (that belongs to the event list)
        self.t_rules += (time.perf_counter() - t) - (self.t_sched - s0)

    def _update_tissue(self, r):    self._wrap(super()._update_tissue, r)
    def _update_chemicals(self, r): self._wrap(super()._update_chemicals, r)
    def _bot_action(self, bot, r):  self._wrap(super()._bot_action, bot, r)
    def _record(self, r):           self._wrap(super()._record, r)


def des_overhead(mode, seed):
    gc.collect()
    m = TimedDES(mode, seed, stop_at_95=False)
    t = time.perf_counter()
    m.run_until(T_END)
    total = time.perf_counter() - t
    return total, m.t_rules


# --------------------------------------------------------------------------- precision
def precise_95(seed):  # noqa
    """DES: check the healed fraction after every event -> exact time the wound reached 95%."""
    m = des.WoundModel("signal", seed, stop_at_95=False)
    sim, w, exact = m.simulator, m.wound, None
    while sim.time < T_END:
        sim.run_next_event()
        if exact is None and (m.state[w] == des.HEALTHY).mean() >= 0.95:
            exact = sim.time
            break
    # the normal model only records at the end of each time unit, i.e. rounds the time up
    return exact, int(np.ceil(exact))


def stepped_95(seed):
    m = abm.Wound("signal", seed)
    for step in range(1, T_END + 1):
        m.step()
        if m.healed[-1] >= 95:
            return step


# --------------------------------------------------------------------------- printing
def line(ch="-", n=100): print(ch * n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="5 runs per configuration instead of 20")
    args = ap.parse_args()
    n_runs = 5 if args.quick else 20
    n_mem = 3 if args.quick else 5

    line("=")
    print(" COMPUTING RESOURCES: ABM vs DES (nanobot wound healing)")
    print(f" Machine: {platform.system()} {platform.release()}, {platform.machine()} | "
          f"Python {platform.python_version()} | Mesa {mesa.__version__} | NumPy {np.__version__}")
    print(f" Each run simulates {T_END} time units. Time: mean +/- SD over {n_runs} runs (seeds 0-{n_runs-1}). "
          f"Memory: peak over {n_mem} runs.")
    line("=")

    print("\n[1] RUN TIME, MEMORY AND WORK DONE PER RUN\n")
    print(f"{'Configuration':<18}{'Model':<6}{'Wall time (s)':>17}{'CPU time (s)':>14}{'Peak mem (MB)':>15}"
          f"{'Work units':>13}{'us per unit':>13}{'DES/ABM':>9}")
    line()
    summary = {}
    for mode, name in CONFIGS:
        res = {}
        for model, fn in [("ABM", run_abm), ("DES", run_des)]:
            W, C, U = [], [], []
            for seed in range(n_runs):
                w, c, (_, _, units) = timed(fn, mode, seed)
                W.append(w); C.append(c); U.append(units)
            M = [peak_mb(fn, mode, s) for s in range(n_mem)]
            res[model] = (st.mean(W), st.stdev(W), st.mean(C), st.mean(M), st.mean(U))
        for model in ("ABM", "DES"):
            w, sd, c, mem, u = res[model]
            ratio = f"x{res['DES'][0] / res['ABM'][0]:.2f}" if model == "DES" else ""
            print(f"{name if model == 'ABM' else '':<18}{model:<6}{w:>10.3f} +/- {sd:.3f}{c:>14.3f}{mem:>15.2f}"
                  f"{u:>13,.0f}{1e6 * w / max(u, 1):>13.1f}{ratio:>9}")
        summary[mode] = res
        line()
    print(" Work units: the same jobs in both models - 3 grid updates per time unit (tissue, chemicals, record)")
    print(" plus one action per active nanobot. In the ABM they run inside a loop; in the DES each one is an event.")

    print("\n[2] WHERE THE DES RUN TIME GOES (mean over runs)\n")
    print(f"{'Configuration':<18}{'Total (s)':>11}{'Model rules (s)':>17}{'Event list (s)':>16}{'Event-list share':>18}{'us per event':>14}")
    line(n=94)
    shares = {}
    for mode, name in CONFIGS:
        T, R = zip(*[des_overhead(mode, s) for s in range(n_runs)])
        tot, rules = st.mean(T), st.mean(R)
        shares[mode] = (tot - rules) / tot
        per_ev = 1e6 * (tot - rules) / summary[mode]["DES"][4]
        print(f"{name:<18}{tot:>11.3f}{rules:>17.3f}{tot - rules:>16.3f}{100 * shares[mode]:>17.1f}%{per_ev:>14.1f}")
    line(n=94)
    print(" Event list = creating each event, pushing it onto the heap, popping it and dispatching it.")
    print(" (Timing each handler adds a little overhead, so totals here are slightly above table [1].)")

    print("\n[3] TIME RESOLUTION: HOW FINELY EACH MODEL CAN TIME A CHANGE (seed 0)\n")
    print(f"{'Configuration':<18}{'ABM clock values':>18}{'DES clock values':>18}{'Smallest DES gap':>18}"
          f"{'Bot breakdowns':>16}{'DES breakdown times':>21}")
    line(n=109)
    for mode, name in CONFIGS:
        m = des.WoundModel(mode, 0, stop_at_95=False)
        sim, times, deaths, alive = m.simulator, [], [], len(m.agents)
        while sim.time < T_END:
            sim.run_next_event(); times.append(sim.time)
            if len(m.agents) < alive:
                deaths += [sim.time] * (alive - len(m.agents)); alive = len(m.agents)
        u = np.unique(times); gap = np.diff(u).min() if len(u) > 1 else float("nan")
        ex = ", ".join(f"{t:.3f}" for t in deaths[:2]) + (" ..." if deaths else "-")
        print(f"{name:<18}{T_END:>18,}{len(u):>18,}{gap:>18.2e}{len(deaths):>16}{ex:>21}")
    line(n=109)
    print(" ABM: the clock only takes whole-step values, so every change is known only to the step.")
    print(" DES: every event has its own time stamp, e.g. the exact moment each nanobot breaks down.")

    print("\n[4] DOES THE FINER CLOCK CHANGE THE HEALING TIME? (signal-following swarm)\n")
    print(f"{'Seed':<6}{'ABM: step reaching 95%':>24}{'DES: exact event time':>24}{'DES: recorded':>16}{'Event that crossed 95%':>25}")
    line(n=95)
    offsets = []
    for seed in range(n_runs):
        step = stepped_95(seed)
        exact, recorded = precise_95(seed)
        offsets.append(round(exact - (recorded - 1), 3))
        if seed < 6:
            print(f"{seed:<6}{step:>24}{exact:>24.3f}{recorded:>16}{'tissue update (+0.1)' if abs(offsets[-1]-0.1)<1e-9 else 'nanobot action':>25}")
    print("...")
    line(n=95)
    n_tissue = sum(abs(o - 0.1) < 1e-9 for o in offsets)
    print(f" In {n_tissue} of {n_runs} runs the wound crossed 95% at a tissue-update event (r - 1 + 0.1).")
    print(" Squares only turn healthy in the tissue update - a rule kept identical to the ABM - so the healing")
    print(" time can only change once per time unit and the DES's finer clock adds no precision to this measure.")
    print(" (ABM and DES use different random action orders, so their columns differ slightly run by run.)")

    print("\nSUMMARY")
    line()
    s = summary["signal"]
    print(f" * DES took x{summary['none']['DES'][0]/summary['none']['ABM'][0]:.2f} to "
          f"x{max(summary[m]['DES'][0]/summary[m]['ABM'][0] for m, _ in CONFIGS):.2f} the time of the ABM; "
          f"peak memory differed by under {max(abs(summary[m]['DES'][3]-summary[m]['ABM'][3]) for m,_ in CONFIGS):.2f} MB.")
    print(f" * {100*min(shares.values()):.0f}-{100*max(shares.values()):.0f}% of the DES run time is spent managing "
          "the event list (a roughly fixed cost per event)")
    print("   - the price of event-by-event timing.")
    print(" * The DES clock is far finer than the ABM's whole steps, but in this model healing can only happen")
    print("   at the tissue update, so the extra precision does not change the healing times.")
    line()


if __name__ == "__main__":
    main()
