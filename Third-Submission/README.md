# Nanobot Swarm for Wound Healing: Agent Based Model vs Discrete Event Simulation

**Models:** [abm/swarm.py](abm/swarm.py) (ABM) and [des/des_wound_healing.py](des/des_wound_healing.py) (DES), Python with Mesa 3.3.1

**Report:** [Project-Report-3.pdf](../Report/Project-Report-3.pdf)

## 1. Aim

In the [First Submission](../First-Submission/) we built an agent based model (ABM) in Python, and in the [Second Submission](../Second-Submission/) we rebuilt it as a cellular automaton in NetLogo. In both, a nanobot swarm that follows chemical signals healed the wound much faster than a swarm that moves randomly, and the wound never healed without nanobots. For this submission we built the same model a second time as a discrete event simulation (DES) and compared it with the ABM. We wanted to see if the two approaches give the same results when they use the same rules, and how they are different to build and run. We compared the same three cases in both models:

1. a swarm that follows chemical signals,
2. the same swarm but moving randomly,
3. no nanobots at all.

## 2. The Models

**The wound.** The skin is a 40 by 40 grid. An oval of 331 squares in the middle is the wound, and every square is healthy, damaged, infected or healing. At the start every wound square is damaged, and four round patches of infection (radius 3, bacteria 0.6) are placed randomly inside the wound. Bacteria grow logistically and the body kills them slowly, infection can spread to open squares next to it, and the body heals the wound slowly from its healthy edges inwards. Healed squares never reopen.

**The swarm.** 100 nanobots start in a gel band just outside the wound. Each one has 300 units of fuel and 30 doses of medicine, and it breaks down when either runs out. Unhealed squares give off a damage signal that spreads and fades, and scouts leave a marker on unhealed squares.

<table>
<tr><th>Role</th><th>Number</th><th>What it does</th><th>Uses medicine</th></tr>
<tr><td>Scout</td><td>20</td><td>Adds 2 to the marker of an unhealed square, then keeps moving</td><td>No</td></tr>
<tr><td>Cleaner</td><td>40</td><td>Stays on an infected square and removes 0.2 bacteria</td><td>Yes, 1 dose</td></tr>
<tr><td>Carrier</td><td>40</td><td>Stays on a damaged or healing square that is not infected and adds 0.25 healing</td><td>Yes, 1 dose</td></tr>
</table>

A nanobot with no work moves to the neighbour with the highest score: signal plus marker, minus 0.3 for every nanobot already on that square. 15% of the time it takes a random step instead. In the random swarm every step is random. All other rules and all the numbers are the same in both models and the same as in the First Submission.

**The ABM.** Each nanobot is a Mesa agent. The tissue, bacteria, healing, signal and marker are 40 by 40 NumPy arrays. Every time step has a fixed order: update the tissue, spread the signal and marker, let each nanobot act once in a new random order, then record the percentage healed.

**The DES.** The DES uses Mesa's discrete event simulator (`mesa.experimental.devs.DEVSimulator`), which keeps a list of future events in time order. The clock jumps from one event to the next. There are four types of event. In the time unit between r - 1 and r:

<table>
<tr><th>Event</th><th>When it happens</th></tr>
<tr><td>Tissue update</td><td>r - 1 + 0.1</td></tr>
<tr><td>Chemical update (signal and marker)</td><td>r - 1 + 0.2</td></tr>
<tr><td>Nanobot action (one per nanobot)</td><td>A random time between r - 1 + 0.3 and r - 1 + 0.9</td></tr>
<tr><td>Record percentage healed (stop at 95%)</td><td>r</td></tr>
</table>

Each event schedules its own next occurrence one time unit later. Because each nanobot acts at a random time, the nanobots act in a random order in every time unit, the same as the shuffle in the ABM.

**How we measured it.** The healing time is the first time when at least 95% of the wound is healthy. We also recorded the percentage healed at times 50, 100, 200 and 400, the infected squares at time 400 and the active nanobots over time. Each case was run with seeds 0 to 19 for 400 time units. The same seed gives the same wound and the same start positions in both models.

**Verification and validation.** [analysis/verify.py](analysis/verify.py) runs automated checks on both models, for example: the same seed gives the same run, fuel goes down by exactly one per action, healed squares never reopen, and the DES clock never goes back. All checks passed with no deprecation warnings. Without nanobots, both models give identical healing curves for all 20 seeds. With 20 runs, the 95% confidence half width of the signal swarm healing time was 4.1 (ABM) and 4.7 (DES) time units, so 20 runs were enough.

## 3. Results

![Healing over time in the DES](results/des_healing_curves.png)

_Figure 1: Average percentage of the wound healed over 20 runs of each case in the DES. The shaded band is the 10th to 90th percentile._

<table>
<tr><th>Model</th><th>Case</th><th>Runs that reached 95% (out of 20)</th><th>Mean healing time (time units)</th><th>Fastest and slowest run</th><th>Healed at t = 400</th><th>Infected squares at t = 400</th></tr>
<tr><td>ABM</td><td>Signal following swarm</td><td>20</td><td>72.5 (sd 8.8)</td><td>64 and 98</td><td>100%</td><td>0</td></tr>
<tr><td>ABM</td><td>Random swarm</td><td>13</td><td>242.2 (sd 47.6)</td><td>181 and 321</td><td>96.0%</td><td>13.3</td></tr>
<tr><td>ABM</td><td>No nanobots</td><td>0</td><td>did not heal</td><td>none</td><td>53.6%</td><td>153.3</td></tr>
<tr><td>DES</td><td>Signal following swarm</td><td>20</td><td>74.3 (sd 10.1)</td><td>63 and 99</td><td>100%</td><td>0</td></tr>
<tr><td>DES</td><td>Random swarm</td><td>18</td><td>229.5 (sd 51.1)</td><td>155 and 345</td><td>97.9%</td><td>6.9</td></tr>
<tr><td>DES</td><td>No nanobots</td><td>0</td><td>did not heal</td><td>none</td><td>53.6%</td><td>153.3</td></tr>
</table>

_Table 1: Results from 20 runs of each case. The random swarm time is only the average of the runs that reached 95%._

![Snapshots of one wound in the DES](results/des_snapshots.png)

_Figure 2: The same wound (seed 3) under each case in the DES._

**Signal following swarm.** It healed the wound in every run, on average in 72.5 (ABM) and 74.3 (DES) time units, and no infection was left at the end. The signal and the scout markers lead the cleaners to the infected patches early, before the infection can spread.

**Random swarm.** It took about 3.3 (ABM) and 3.1 (DES) times longer and did not reach 95% in 7 (ABM) and 2 (DES) runs. The real gap is bigger, because the failed runs are not in the average.

**No nanobots.** No run healed. Only about 54% of the wound healed by t = 400 and about 153 squares were still infected. All differences between the three cases are significant (Mann-Whitney test, p < 0.001).

**Swarm use.** The signal swarm loses about a third of its nanobots between t = 40 and t = 100 because cleaners and carriers use up their medicine. Coordination also wastes some medicine: about 17% (ABM) and 15% (DES) of cleaner doses went on squares that another cleaner had already cleared in the same time unit, against less than 1% for the random swarm.

## 4. ABM vs DES

<table>
<tr><th>Case</th><th>Measure</th><th>p, 20 runs</th><th>p, 100 runs</th></tr>
<tr><td>Signal following</td><td>Time to 95% healed (Mann-Whitney)</td><td>0.560</td><td>0.925</td></tr>
<tr><td>Signal following</td><td>% healed at t = 100 (Mann-Whitney)</td><td>0.892</td><td>0.662</td></tr>
<tr><td>Random</td><td>Time to 95% healed (Mann-Whitney)</td><td>0.046</td><td>0.458</td></tr>
<tr><td>Random</td><td>% healed at t = 100 (Mann-Whitney)</td><td>0.525</td><td>0.352</td></tr>
<tr><td>Random</td><td>Runs reaching 95% (Fisher's exact)</td><td>0.127</td><td>0.084</td></tr>
<tr><td>No nanobots</td><td>Healing curve</td><td>identical</td><td>-</td></tr>
</table>

_Table 2: Two sided p values for the difference between the ABM and the DES._

For the signal swarm the two models give the same results. For the random swarm the healing time was just significant at 20 runs (p = 0.046), because 7 ABM runs failed against 2 DES runs. With 100 runs ([analysis/dock100.py](analysis/dock100.py)) there was no significant difference, so the gap at 20 runs was chance in the random order of the nanobots. The two models use different random numbers for this order.

Both models are fast. A 400 time unit run took less than half a second. The DES was a little slower (0.46 s against 0.34 s for the signal swarm) because it manages a list of events instead of a simple loop ([analysis/benchmark.py](analysis/benchmark.py)).

The approaches are more different in how the model is written than in what it gives. The ABM is the natural way to describe what each nanobot does. The DES needs a decision about when each event happens in a time unit, but this makes the timing visible. For example, travel or treatment times could be added as event delays without changing the rest of the model.

## 5. Conclusion

Built separately from the same rules, the ABM and the DES gave statistically matching results, which supports that both are correct. In both, the signal following swarm healed 95% of the wound in every run, about three times faster than the random swarm, and the body alone healed only about half of the wound in 400 time units. Because the two swarms are different only in how the nanobots move, coordination through the signal and the scout markers is what makes the swarm work.

The limitations of the earlier submissions still apply. All the numbers are design assumptions, so the time units are not real time. The wound is flat with simple biology, nanobots move one square per time unit with no travel time, the role mix is fixed, and several cleaners can waste medicine on the same square.

## Files

<table>
<tr><th>Path</th><th>What it is</th></tr>
<tr><td><code>abm/swarm.py</code></td><td>The ABM from the First Submission. Running it saves <code>healing_curves.png</code> and <code>snapshots.png</code></td></tr>
<tr><td><code>abm/live_view.py</code></td><td>Live animation of the ABM (add <code>gif</code> to save <code>live_view.gif</code>)</td></tr>
<tr><td><code>des/des_wound_healing.py</code></td><td>The DES model on Mesa's <code>DEVSimulator</code></td></tr>
<tr><td><code>des/des_plots.py</code></td><td>Saves <code>des_healing_curves.png</code> and <code>des_snapshots.png</code></td></tr>
<tr><td><code>des/des_live_view.py</code></td><td>Live animation of the DES (add <code>gif</code> to save <code>des_live_view.gif</code>)</td></tr>
<tr><td><code>analysis/verify.py</code></td><td>Verification checks on both models</td></tr>
<tr><td><code>analysis/collect.py</code></td><td>Runs both models for seeds 0 to 19 and saves <code>results.json</code></td></tr>
<tr><td><code>analysis/stats.py</code></td><td>Reads <code>results.json</code> and saves the statistics to <code>summary.json</code></td></tr>
<tr><td><code>analysis/dock100.py</code></td><td>ABM vs DES comparison with 100 runs, saves <code>dock100.json</code></td></tr>
<tr><td><code>analysis/benchmark.py</code></td><td>Run time, memory and time precision of both models</td></tr>
<tr><td><code>results/</code></td><td>The DES figures used in this README</td></tr>
</table>

## How to run

From this folder, install the packages (Python 3.11 or newer):

```bash
pip install -r requirements.txt
```

Run the models and their figures from their own folders:

```bash
cd des
python des_wound_healing.py --experiment --seeds 0 19 --out results
python des_plots.py
python des_live_view.py
cd ../abm
python swarm.py
python live_view.py
```

`--out results` writes `des-mesa-table.csv` in `des/results/`. The plot scripts save their pictures in the folder they are run from.

The analysis scripts can be run from anywhere. They save their JSON files in `analysis/`:

```bash
python analysis/verify.py
python analysis/collect.py
python analysis/stats.py
python analysis/dock100.py
python analysis/benchmark.py --quick
```

Run `collect.py` before `stats.py`. `benchmark.py` without `--quick` does 20 runs per case instead of 5.

## References

1. Mesa: Agent based modeling in Python, https://mesa.readthedocs.io
2. R. G. Sargent, "Verification and validation of simulation models," _J. Simulation_, vol. 7, no. 1, pp. 12 to 24, 2013.
3. R. Axtell, R. Axelrod, J. M. Epstein, and M. D. Cohen, "Aligning simulation models: A case study and results," _Comput. Math. Organ. Theory_, vol. 1, no. 2, pp. 123 to 141, 1996.
4. A. M. Law, _Simulation Modeling and Analysis_, 5th ed. McGraw-Hill, 2015.

The full reference list is in the report.
