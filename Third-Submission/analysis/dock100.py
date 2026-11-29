# Run from anywhere:  python analysis/dock100.py   (uses abm/swarm.py and des/des_wound_healing.py)
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "abm"), os.path.join(HERE, "..", "des")]
os.chdir(HERE)

import json, numpy as np, swarm as abm, des_wound_healing as des
from scipy import stats
def ht(h): return next((t for t, v in enumerate(h) if v >= 95), None)
out={}
for mode in ["signal","random"]:
    for name in ["ABM","DES"]:
        T=[];F=[];H100=[]
        for seed in range(100):
            if name=="ABM":
                m=abm.Wound(mode,seed); [m.step() for _ in range(400)]
            else:
                m=des.WoundModel(mode,seed,stop_at_95=False); m.run_until(400)
            T.append(ht(m.healed)); F.append(m.healed[400]); H100.append(m.healed[100])
        out[f"{name}_{mode}"]=dict(T=T,F=F,H100=H100)
for mode in ["signal","random"]:
    a,b=out[f"ABM_{mode}"],out[f"DES_{mode}"]
    for nm,d in [("ABM",a),("DES",b)]:
        th=[t for t in d["T"] if t is not None]
        print(mode,nm,len(th),"/100 mean",round(np.mean(th),1),"sd",round(np.std(th,ddof=1),1),"final",round(np.mean(d["F"]),1),"h100",round(np.mean(d["H100"]),1))
    c=lambda d:[t if t is not None else 401 for t in d["T"]]
    print("  MW time p=",round(stats.mannwhitneyu(c(a),c(b)).pvalue,3),
          " MW h100 p=",round(stats.mannwhitneyu(a["H100"],b["H100"]).pvalue,3),
          " MW final p=",(round(stats.mannwhitneyu(a["F"],b["F"]).pvalue,3) if mode=="random" else "-"))
    if mode=="random":
        na=sum(t is not None for t in a["T"]); nb=sum(t is not None for t in b["T"])
        print("  Fisher reach p=",round(stats.fisher_exact([[na,100-na],[nb,100-nb]]).pvalue,3))
json.dump(out,open("dock100.json","w"))
