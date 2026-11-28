# Run from anywhere:  python analysis/stats.py   (uses abm/swarm.py and des/des_wound_healing.py)
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "abm"), os.path.join(HERE, "..", "des")]
os.chdir(HERE)

import json, numpy as np
from scipy import stats
R = json.load(open("results.json"))
def tci(x):
    x=np.array(x,float); n=len(x)
    if n<2: return float('nan')
    return stats.t.ppf(0.975,n-1)*x.std(ddof=1)/np.sqrt(n)
S={}
for k,runs in R.items():
    T=[r["time95"] for r in runs]; Th=[t for t in T if t is not None]
    H=np.array([r["healed"] for r in runs])
    A=np.array([r["alive"] for r in runs])
    d=dict(n_healed=len(Th), mean=np.mean(Th) if Th else None, sd=np.std(Th,ddof=1) if len(Th)>1 else None,
           min=min(Th) if Th else None, max=max(Th) if Th else None, hw=tci(Th) if len(Th)>1 else None,
           median_cens=float(np.median([t if t is not None else 401 for t in T])),
           h50=H[:,50].mean(), h100=H[:,100].mean(), h200=H[:,200].mean(), h400=H[:,400].mean(), h400_sd=H[:,400].std(ddof=1),
           h400_hw=tci(H[:,400]),
           inf_end=np.mean([r["infected_end"] for r in runs]), inf_sd=np.std([r["infected_end"] for r in runs],ddof=1),
           alive50=A[:,50].mean(), alive100=A[:,100].mean(), alive200=A[:,200].mean(), alive400=A[:,400].mean(),
           cpu=np.mean([r["cpu"] for r in runs]))
    S[k]=d
    print(k, {a:(round(b,2) if isinstance(b,(float,np.floating)) else b) for a,b in d.items()})
def cens(k): return [r["time95"] if r["time95"] is not None else 401 for r in R[k]]
def fin(k): return [r["healed"][400] for r in R[k]]
print("\nWithin-model comparisons (Mann-Whitney, two-sided)")
for m in ["ABM","DES"]:
    print(m,"signal vs random time:", stats.mannwhitneyu(cens(f"{m}_signal"),cens(f"{m}_random")))
    print(m,"random vs none final%:", stats.mannwhitneyu(fin(f"{m}_random"),fin(f"{m}_none")))
    print(m,"signal vs none final%:", stats.mannwhitneyu(fin(f"{m}_signal"),fin(f"{m}_none")))
    print(m,"signal vs random h100:", stats.mannwhitneyu([r['healed'][100] for r in R[f'{m}_signal']],[r['healed'][100] for r in R[f'{m}_random']]))
print("\nABM vs DES")
for mode in ["signal","random","none"]:
    a,b=f"ABM_{mode}",f"DES_{mode}"
    print(mode,"time:",stats.mannwhitneyu(cens(a),cens(b)).pvalue, " final%:", stats.mannwhitneyu(fin(a),fin(b)).pvalue if mode!="signal" else "all 100",
          " h100:", stats.mannwhitneyu([r['healed'][100] for r in R[a]],[r['healed'][100] for r in R[b]]).pvalue)
print("none identical:", all(np.allclose(x['healed'],y['healed']) for x,y in zip(R['ABM_none'],R['DES_none'])))
print("fisher random reach:", stats.fisher_exact([[S['ABM_random']['n_healed'],20-S['ABM_random']['n_healed']],[S['DES_random']['n_healed'],20-S['DES_random']['n_healed']]]).pvalue)
# effect size: speed-up
for m in ["ABM","DES"]:
    print(m,"signal/random mean time ratio", S[f"{m}_signal"]['mean']/S[f"{m}_random"]['mean'])
# replication adequacy (paper style): n* = n (hw/hw*)^2
for k in ["ABM_signal","DES_signal"]:
    hw=S[k]['hw']; print(k,"hw",hw,"n needed for hw*=5:", 20*(hw/5)**2)
for k in S:
    print(k,"final% hw",S[k]['h400_hw'])
json.dump({k:{a:(float(b) if b is not None else None) for a,b in v.items()} for k,v in S.items()}, open("summary.json","w"), indent=1)
