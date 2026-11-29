# Watch the three cases heal the same wound live in the DES model, side by side
# Same layout as abm/live_view.py
# Run with:  python des_live_view.py       (from a terminal or VS Code, not Jupyter)
# Run with:  python des_live_view.py gif   to save des_live_view.gif instead

import sys
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from des_wound_healing import WoundModel
from des_plots import draw_bots, names, colours, tissue

SEED = 3      # change this to see a different wound
FRAMES = 250  # one frame = one unit of simulation time

models = {mode: WoundModel(mode, SEED, stop_at_95=False) for mode in names}
fig, axes = plt.subplots(1, 4, figsize=(15, 4.2))
fig.suptitle("Discrete-event simulation", fontsize=11)
fig.text(0.5, 0.02, "grey = healthy, blue = damaged, orange = infected, "
         "green = healing      ▲ scout   ● cleaner   ■ carrier", ha="center", fontsize=9)


def update(frame):
    t = frame + 1
    for ax, (mode, model) in zip(axes, models.items()):
        model.run_until(t)   # process every event up to time t
        ax.clear()
        ax.imshow(model.state_grid().T, cmap=tissue, vmin=0, vmax=3, origin="lower")
        draw_bots(ax, model)
        ax.set_title(f"{names[mode]}\ntime {t}, {model.healed[-1]:.0f}% healed", fontsize=9)
        ax.axis("off")

    # healing graph on the right
    graph = axes[3]
    graph.clear()
    for mode, model in models.items():
        graph.plot(model.healed, color=colours[mode], label=names[mode])
    graph.axhline(95, color="black", linestyle=":", linewidth=1)
    graph.set_xlim(0, FRAMES)
    graph.set_ylim(0, 100)
    graph.set_xlabel("Simulation time")
    graph.set_ylabel("Wound healed (%)")
    graph.legend(loc="lower right", fontsize=7)


plt.subplots_adjust(left=0.02, right=0.98, top=0.80, bottom=0.18, wspace=0.25)
anim = FuncAnimation(fig, update, frames=FRAMES, interval=80, repeat=False, init_func=lambda: None)

if len(sys.argv) > 1 and sys.argv[1] == "gif":
    anim.save("des_live_view.gif", writer=PillowWriter(fps=15), dpi=80)
    print("Saved des_live_view.gif")
else:
    plt.show()
