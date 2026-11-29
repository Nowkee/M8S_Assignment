# Run from anywhere:  python analysis/collect.py   (uses abm/swarm.py and des/des_wound_healing.py)
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "abm"), os.path.join(HERE, "..", "des")]
os.chdir(HERE)

# Runs both models for seeds 0-19, full 400 time units, and saves everything needed for the report
import json, time
import numpy as np
import swarm as abm
import des_wound_healing as des

def ht(h): return next((t for t, v in enumerate(h) if v >= 95), None)
out = {}
for model_name in ["ABM", "DES"]:
    for mode in ["signal", "random", "none"]:
        runs = []
        for seed in range(20):
            t0 = time.time()
            if model_name == "ABM":
                m = abm.Wound(mode, seed)
                alive = [len(m.agents)]
                for _ in range(400):
                    m.step(); alive.append(len(m.agents))
                infected = int((m.state == abm.INFECTED).sum())
                healed = list(map(float, m.healed))
            else:
                m = des.WoundModel(mode, seed, stop_at_95=False)
                alive = [len(m.agents)]
                for t in range(1, 401):
                    m.run_until(t); alive.append(len(m.agents))
                infected = int((m.state == des.INFECTED).sum())
                healed = list(map(float, m.healed))
            runs.append(dict(seed=seed, healed=healed, time95=ht(healed), infected_end=infected,
                             alive=alive, cpu=time.time() - t0))
        out[f"{model_name}_{mode}"] = runs
        print(model_name, mode, "done", flush=True)
json.dump(out, open("results.json", "w"))
