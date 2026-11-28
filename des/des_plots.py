# Graphs for the DES version of the nanobot wound model, same layout as abm/swarm.py
# Compares: signal following swarm, randomly moving swarm, no nanobots
# Run with:  python des_plots.py   (saves des_healing_curves.png and des_snapshots.png)

import numpy as np
import matplotlib.pyplot as plt
from des_wound_healing import WoundModel, SCOUT, CLEANER, CARRIER, END_TIME

MAX_TIME = int(END_TIME)   # 400 time units, same as MAX_STEPS in the ABM
RUNS = 20                  # repeats for each condition

names = {"signal": "Signal following swarm", "random": "Random swarm", "none": "No nanobots"}
colours = {"signal": "#2a78d6", "random": "#eb6834", "none": "#898781"}
tissue = plt.matplotlib.colors.ListedColormap(["#f0efec", "#2a78d6", "#eb6834", "#1baf7a"])


def draw_bots(ax, model):
    # each type of nanobot gets its own shape (same as the ABM)
    shapes = {SCOUT: "^", CLEANER: "o", CARRIER: "s"}
    for role, shape in shapes.items():
        spots = model.bot_positions(role)
        if spots:
            x, y = zip(*spots)
            ax.scatter(x, y, s=22, marker=shape, c="black", edgecolors="white", linewidths=0.4)


def healing_time(model):
    # time until 95% of the wound is healthy (None if it never gets there)
    for t, h in enumerate(model.healed):
        if h >= 95:
            return t
    return None


if __name__ == "__main__":
    results = {}
    for mode in ["signal", "random", "none"]:
        curves, times = [], []
        for seed in range(RUNS):
            # run the full 400 time units so every curve has the same length
            model = WoundModel(mode, seed, stop_at_95=False)
            model.run_until(MAX_TIME)
            curves.append(model.healed[:MAX_TIME + 1])
            times.append(healing_time(model))
        results[mode] = (np.array(curves), times)

        done = [t for t in times if t is not None]
        final = np.array(curves)[:, -1]
        print(f"{mode:7s} healed in {len(done)}/{RUNS} runs | "
              f"mean time {np.mean(done) if done else float('nan'):.1f} "
              f"(sd {np.std(done) if done else float('nan'):.1f}, "
              f"min {min(done) if done else '-'}, max {max(done) if done else '-'}) | "
              f"healed at end {final.mean():.1f}%")

    # graph of healing over time
    plt.figure(figsize=(7, 4))
    for mode, (curves, _) in results.items():
        plt.plot(curves.mean(axis=0), color=colours[mode], linewidth=2, label=names[mode])
        plt.fill_between(range(MAX_TIME + 1), np.percentile(curves, 10, axis=0),
                         np.percentile(curves, 90, axis=0), color=colours[mode], alpha=0.15)
    plt.axhline(95, color="black", linestyle=":", linewidth=1)
    plt.xlabel("Simulation time")
    plt.ylabel("Wound healed (%)")
    plt.title(f"DES: average of {RUNS} runs (shaded band shows the 10th to 90th percentile)", fontsize=10)
    plt.legend(loc="lower right")
    plt.tight_layout()
    plt.savefig("des_healing_curves.png", dpi=150)

    # pictures of one run of each condition
    fig, axes = plt.subplots(3, 4, figsize=(10, 7.8))
    for row, mode in enumerate(["signal", "random", "none"]):
        model = WoundModel(mode, seed=3, stop_at_95=False)
        for col, stop in enumerate([0, 30, 60, 150]):
            if stop > 0:
                model.run_until(stop)
            ax = axes[row, col]
            ax.imshow(model.state_grid().T, cmap=tissue, vmin=0, vmax=3, origin="lower")
            draw_bots(ax, model)
            ax.set_title(f"{names[mode]}, time {stop}\n{model.healed[-1]:.0f}% healed", fontsize=8)
            ax.axis("off")
    fig.text(0.5, 0.01, "grey = healthy, blue = damaged, orange = infected, "
             "green = healing      ▲ scout   ● cleaner   ■ carrier", ha="center", fontsize=9)
    plt.tight_layout(rect=(0, 0.03, 1, 1))
    plt.savefig("des_snapshots.png", dpi=150)
    print("Saved des_healing_curves.png and des_snapshots.png")
