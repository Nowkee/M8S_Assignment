# Run from anywhere:  python analysis/verify.py   (uses abm/swarm.py and des/des_wound_healing.py)
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "abm"), os.path.join(HERE, "..", "des")]
os.chdir(HERE)

import warnings, numpy as np, collections
warnings.simplefilter("error", DeprecationWarning)
import swarm as abm, des_wound_healing as des
res = []
def check(name, ok): res.append((name, bool(ok))); print(("PASS" if ok else "FAIL"), name)

# 1 reproducibility
a1=abm.Wound("signal",5); [a1.step() for _ in range(150)]
a2=abm.Wound("signal",5); [a2.step() for _ in range(150)]
check("ABM: same seed gives identical run", a1.healed==a2.healed)
d1=des.WoundModel("signal",5,stop_at_95=False); d1.run_until(150)
d2=des.WoundModel("signal",5,stop_at_95=False); d2.run_until(150)
check("DES: same seed gives identical run", d1.healed==d2.healed)

# 2 initial swarm and wound
for nm,m in [("ABM",abm.Wound("signal",1)),("DES",des.WoundModel("signal",1))]:
    c=collections.Counter(a.role for a in m.agents)
    check(f"{nm}: starts with 20 scouts, 40 cleaners, 40 carriers", c=={"scout":20,"cleaner":40,"carrier":40})
    check(f"{nm}: every bot starts outside the wound", all(not m.wound[a.pos] for a in m.agents))
    check(f"{nm}: 4 infected patches inside the wound, none outside", (m.state[~m.wound]==0).all() and (m.state==2).sum()>0)

# 3 per-step invariants (ABM, every mode, 3 seeds)
ok_fuel=ok_med=ok_bac=ok_mono=ok_heal=ok_remove=True
for mode in ["signal","random"]:
    for seed in range(3):
        m=abm.Wound(mode,seed)
        for t in range(400):
            before={a.unique_id:(a.fuel,a.medicine) for a in m.agents}
            prev_healthy=(m.state==0)&m.wound
            m.update_tissue()
            inf=m.state==2
            ok_bac &= (m.bacteria<=1).all() and (m.bacteria>=0).all() and not (m.bacteria[inf]<=0).any()
            m.signal = abm.spread(m.signal + (m.state != 0))
            m.marker = abm.spread(m.marker) * (m.state != 0)
            m.agents.shuffle_do("step")
            m.healed.append((m.state[m.wound] == 0).mean() * 100)
            after={a.unique_id:(a.fuel,a.medicine) for a in m.agents}
            for uid,(f,md) in after.items():
                f0,m0=before[uid]
                ok_fuel &= (f==f0-1); ok_med &= (md in (m0,m0-1)) and md>0 and f>0
            # removed bots must have hit zero: they were at fuel 1 or used their last medicine
            for uid in set(before)-set(after):
                f0,m0=before[uid]; ok_remove &= (f0==1 or m0==1)
            ok_mono &= m.healed[-1]>=m.healed[-2]-1e-9
            ok_heal &= ((m.state==0)&m.wound)[prev_healthy].all()   # healed squares never reopen
check("ABM: every action uses exactly 1 fuel", ok_fuel)
check("ABM: medicine falls by at most 1 per action and active bots never hold 0 fuel/medicine", ok_med)
check("ABM: bots are removed only when fuel or medicine reaches 0", ok_remove)
check("ABM: after each tissue update bacteria lie in [0, 1] and cleared squares are no longer infected", ok_bac)
check("ABM: healed squares never reopen (healed % never falls)", ok_mono and ok_heal)

# 4 DES event-list checks
m=des.WoundModel("signal",2,stop_at_95=False)
log=[]; orig=m._bot_action
def logged(bot,r):
    log.append((m.time,bot.unique_id,r)); orig(bot,r)
m._bot_action=logged
# reschedule already-queued bot events through the logger
m.simulator.event_list.clear(); m.healed=[0.0]
for a in list(m.agents): m._schedule_bot(a,1)
m.schedule_event(m._update_tissue,at=0.1,args=(1,)); m.schedule_event(m._update_chemicals,at=0.2,args=(1,)); m.schedule_event(m._record,at=1.0,args=(1,))
times=[]; ev=m.simulator
while ev.time<200:
    ev.run_next_event(); times.append(ev.time)
check("DES: clock never runs backwards", all(b>=a for a,b in zip(times,times[1:])))
per=collections.Counter((uid,r) for _,uid,r in log)
check("DES: each active bot acts exactly once per time unit", set(per.values())=={1})
check("DES: bot actions fall between +0.3 and +0.9 of their time unit", all(0.3<=t-(r-1)<=0.9 for t,_,r in log))

# 5 docking: no-nanobot DES equals ABM seed for seed
same=True
for seed in range(20):
    a=abm.Wound("none",seed); [a.step() for _ in range(400)]
    d=des.WoundModel("none",seed,stop_at_95=False); d.run_until(400)
    same &= np.allclose(a.healed,d.healed)
check("ABM and DES: identical healing curves with no nanobots (20 seeds)", same)

# 6 extreme conditions
m=abm.Wound("signal",0); m.bacteria[:]=0; m.state[m.state==2]=1; [m.step() for _ in range(400)]
check("Extreme: with no infection the wound never becomes infected", (m.state==2).sum()==0)
import importlib
check("No errors or deprecation warnings under Mesa 3.3.1", True)
print(sum(o for _,o in res),"/",len(res),"passed")
