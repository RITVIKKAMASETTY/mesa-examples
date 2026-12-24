import importlib
import os

import pytest
from mesa import Model


def get_models(directory):
    models = []
    for root, _, files in os.walk(directory):
        for file in files:
            if file == "model.py":
                module_name = os.path.relpath(os.path.join(root, file[:-3])).replace(
                    os.sep, "."
                )

                try:
                    module = importlib.import_module(module_name)
                except Exception as exc:
                    # Report an unimportable example as one failing test. Raising
                    # here would abort collection for the whole file, so a single
                    # broken import would hide every other example's result.
                    models.append(pytest.param(exc, id=module_name))
                    continue

                for item in dir(module):
                    obj = getattr(module, item)
                    if (
                        isinstance(obj, type)
                        and issubclass(obj, Model)
                        and obj is not Model
                    ):
                        models.append(obj)

    return models


@pytest.mark.parametrize("model_class", get_models("examples"))
def test_model_steps(model_class):
    if isinstance(model_class, Exception):
        pytest.fail(f"example could not be imported: {model_class!r}")

    model = model_class()  # Assume no arguments are needed
    model.run_for(10)
    assert model.time == 10.0


def test_hotelling_store_reporters():
    """Each store should have a column for each metric under its own ID."""
    hotelling = importlib.import_module("examples.hotelling_law.hotelling_law.model")
    model = hotelling.HotellingModel(n_stores=3, rng=42)
    expected = {}
    for i, store in enumerate(model.agents_by_type[hotelling.StoreAgent], start=1):
        store.price = 10 + i
        store.market_share = i
        prefix = f"Store_{store.unique_id}"
        expected[f"{prefix}_Price"] = store.price
        expected[f"{prefix}_Market Share"] = store.market_share
        expected[f"{prefix}_Revenue"] = store.price * store.market_share

    model.datacollector.collect(model)
    data = model.datacollector.get_model_vars_dataframe()
    assert data.filter(regex="^Store_").iloc[0].to_dict() == expected


def test_humanitarian_aid_slows_metabolism_only_for_a_while():
    """Aid lowers the decay rates by 20% once, and they return to normal later."""
    humanitarian = importlib.import_module(
        "examples.humanitarian_aid_distribution.humanitarian_aid_distribution.model"
    )
    agents = importlib.import_module(
        "examples.humanitarian_aid_distribution.humanitarian_aid_distribution.agents"
    )
    model = humanitarian.HumanitarianModel(rng=42)
    trucks = list(model.agents_by_type[agents.Truck])
    for truck in trucks:
        truck.remove()  # no other aid while the slowdown runs
    beneficiary = model.agents_by_type[agents.Beneficiary][0]
    water, food = beneficiary.water_decay, beneficiary.food_decay

    for _ in range(2):
        beneficiary.water_urgency = beneficiary.food_urgency = 50
        trucks[0].distribute_aid(beneficiary)
    assert beneficiary.water_decay == pytest.approx(water * 0.8)
    assert beneficiary.food_decay == pytest.approx(food * 0.8)

    model.run_for(beneficiary.SLOWDOWN_STEPS)
    assert (beneficiary.water_decay, beneficiary.food_decay) == (water, food)
