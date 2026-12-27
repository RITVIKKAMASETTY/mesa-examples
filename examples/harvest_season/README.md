# Harvest Season

Farmers try to get their crop in before a storm, between the showers.

## Summary

Every farmer has one field to harvest. When it starts to rain they take shelter, and when it stops they continue where they left off. At the end of the season a storm destroys everything that is still on the fields.

![Left: when each farmer was harvesting, and how much of their field is done. Right: the crop harvested over time](harvest_season.png)

## What to Try

* Run the default season. Only two of the eight farmers finish, and the others lose what is left on the field.
* Set the average dry spell to 0.5 and the average shower to 0.2. The farmers are interrupted all the time, but that costs them no work.
* Make the showers longer. Now the farmers do lose crop, because there are fewer dry days.

## Mesa Features

This example uses the experimental [actions](https://mesa.readthedocs.io/latest/tutorials/13_agent_actions.html), and shows how agents can continue interrupted work:

* **Interrupt:** harvesting and taking shelter are both an `Action`. Shelter has a higher priority, so `interrupt_for` stops the harvest.
* **Resume:** when the rain stops, `on_idle` calls `resume()` on the same harvest, which then only takes the time that was left.
* **Partial results:** `on_progress` brings in the crop in proportion to the work done, each time a farmer stops.
* **Cancel:** the storm ends unfinished harvests for good, and `on_cancel` counts what is lost.
* **Duration per agent:** the duration of a harvest is a function of the farmer's field and speed.

The model has no `step` method. Everything happens when an action ends or the weather changes.

## How to Run

Install the requirements, from this folder:

```bash
pip install -r requirements.txt
```

Run the interactive app:

```bash
solara run app.py
```

Or compare different kinds of weather, over 200 seasons each:

```bash
python model.py
```

```
Dry spell  Shower  Interruptions  Crop saved
      0.3    0.15           37.6         89%
        3     1.5            3.7         88%
       12       6            0.8         88%
        3       3            2.9         74%
```

In the first three rows a shower lasts half as long as a dry spell. The farmers save about the same share of the crop, whether they are interrupted once or almost 40 times. Only more rain makes a difference, as in the last row.

## Files

* [agents.py](agents.py): The `Farmer`, and the `Harvest` and `Shelter` actions.
* [model.py](model.py): The `HarvestSeason` model with the weather, and its scenario.
* [app.py](app.py): The interactive app.
