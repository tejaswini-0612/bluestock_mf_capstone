"""One chart style for every notebook, so figures read as one set."""
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from config import FIG_DIR

MAUVE, CORAL, TEAL, OCHRE, PINK, OLIVE, PLUM, ROSE = PALETTE = [
    "#a05cab", "#dd6b4f", "#1f9e93", "#c9901f", "#e07aae", "#5f8f3a", "#7c4a9e", "#c8455c"]
INK, MUTED, GRID, CONTEXT = "#191919", "#666666", "#e6e6e6", "#c9cdd2"
SEQUENTIAL = LinearSegmentedColormap.from_list("seq", ["#fbeef6", "#d3a3d3", "#a05cab", "#4f2358"])
DIVERGING = LinearSegmentedColormap.from_list("div", ["#1f9e93", "#efefef", "#a05cab"])


def use_style() -> None:
    """Apply the shared matplotlib settings."""
    plt.rcParams.update({
        "figure.figsize": (10, 5), "figure.dpi": 90, "savefig.dpi": 160, "savefig.bbox": "tight",
        "font.size": 10.5, "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.titlepad": 12, "axes.labelcolor": MUTED, "axes.edgecolor": GRID, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID,
        "grid.linewidth": 0.7, "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
        "axes.prop_cycle": plt.cycler(color=PALETTE), "lines.linewidth": 1.8, "legend.frameon": False,
    })


def save(fig, name: str) -> None:
    """Save a figure to reports/figures and show it."""
    fig.savefig(FIG_DIR / f"{name}.png")
    plt.show()
