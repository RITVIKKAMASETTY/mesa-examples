"""Solara app for the harvest season."""

import numpy as np
import solara
from agents import Farmer
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from mesa.visualization import Slider, SolaraViz
from mesa.visualization.utils import update_counter
from model import HarvestScenario, HarvestSeason

HARVEST_COLOR = "#d99a1c"
FIELD_COLOR = "#ececec"
RAIN_COLOR = "#8fbce6"
STORM_COLOR = "#b3261e"

model_params = {
    "rng": {"type": "InputText", "value": 3, "label": "Random seed"},
    "n_farmers": Slider("Number of farmers", 8, 1, 20, 1),
    "dry_spell": Slider("Average dry spell (days)", 3.0, 0.5, 10.0, 0.5),
    "shower": Slider("Average shower (days)", 1.5, 0.1, 5.0, 0.1),
    "storm_day": Slider("Day of the storm", 20, 5, 50, 1),
}


def make_axes(model, title):
    """Return a figure and axes over the season, with the showers and the storm."""
    fig = Figure(figsize=(7, 4), layout="constrained")
    ax = fig.subplots()
    ax.set_title(title, loc="left")
    ax.set_xlabel("Day")
    ax.set_xlim(0, model.scenario.storm_day * 1.02)
    ax.spines[["top", "right"]].set_visible(False)
    for i, (start, end) in enumerate(model.showers):
        label = "Rain" if i == 0 else None
        ax.axvspan(start, min(end, model.time), color=RAIN_COLOR, lw=0, label=label)
    ax.axvline(model.scenario.storm_day, color=STORM_COLOR, lw=2, label="Storm")
    return fig, ax


@solara.component
def WorkPlot(model):
    """Plot when each farmer was harvesting, and how much of the field is done."""
    update_counter.get()
    fig, ax = make_axes(model, "Who is harvesting when")
    farmers = list(model.agents_by_type[Farmer])
    for i, farmer in enumerate(farmers, start=1):
        periods = [
            (start, (model.time if end is None else end) - start)
            for start, end in farmer.work_periods
        ]
        label = "Harvesting" if i == 1 else None
        ax.broken_barh(periods, (i - 0.3, 0.6), color=HARVEST_COLOR, label=label)
        ax.text(
            1.01,
            i,
            f"{farmer.harvest.progress:.0%}",
            transform=ax.get_yaxis_transform(),
            va="center",
        )
    ax.set_ylabel("Farmer")
    ax.set_ylim(0.4, len(farmers) + 0.6)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    fig.legend(loc="outside lower center", ncols=3, frameon=False)
    solara.FigureMatplotlib(fig)


@solara.component
def CropPlot(model):
    """Plot how much of the crop is harvested over time."""
    update_counter.get()
    fig, ax = make_axes(model, "Crop harvested")
    days = np.linspace(0, model.time, 300)
    gathered = np.zeros_like(days)
    for farmer in model.agents_by_type[Farmer]:
        for start, end in farmer.work_periods:
            worked = np.maximum(days - start, 0)
            if end is not None:
                worked = np.minimum(worked, end - start)
            gathered += farmer.speed * worked
    ax.axhspan(0, model.total_field, color=FIELD_COLOR, lw=0, zorder=0, label="Fields")
    ax.plot(days, gathered, color=HARVEST_COLOR, lw=2.5, label="Harvested")
    ax.set_ylabel("Hectares")
    ax.set_ylim(0, model.total_field * 1.05)
    fig.legend(loc="outside lower center", ncols=4, frameon=False)
    solara.FigureMatplotlib(fig)


page = SolaraViz(
    HarvestSeason(HarvestScenario(rng=3)),
    components=[WorkPlot, CropPlot],
    model_params=model_params,
    name="Harvest Season",
)
page  # noqa: B018
