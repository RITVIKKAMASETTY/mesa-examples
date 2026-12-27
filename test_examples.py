import importlib
import os
from unittest.mock import Mock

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


def test_aco_tsp_tours_visit_every_city_once():
    """Every tour should be complete, also after the first step."""
    aco_tsp = importlib.import_module("examples.aco_tsp.aco_tsp.model")
    model = aco_tsp.AcoTspModel(num_agents=5)
    for _ in range(3):
        model.run_for(1)
        for ant in model.agents:
            tour = ant.tsp_solution
            assert sorted(tour) == sorted(model.grid.G.nodes)
            length = sum(model.grid.G[a][b]["distance"] for a, b in zip(tour, tour[1:]))
            assert ant.tsp_distance == pytest.approx(length)


@pytest.mark.parametrize("model_class", get_models("examples"))
def test_model_steps(model_class):
    if isinstance(model_class, Exception):
        pytest.fail(f"example could not be imported: {model_class!r}")

    model = model_class()  # Assume no arguments are needed
    model.run_for(10)
    assert model.time == 10.0


def test_aco_tsp_stops_at_max_steps():
    """The ants should count their steps and stop after max_steps."""
    aco_tsp = importlib.import_module("examples.aco_tsp.aco_tsp.model")
    model = aco_tsp.AcoTspModel(num_agents=2, max_steps=3)
    model.run_for(10)

    data = model.datacollector.get_model_vars_dataframe()
    assert data["num_steps"].tolist() == [0, 1, 2, 3]
    assert model.time == 3
    assert model.stopped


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


def test_caching_and_replay_stops_when_everyone_is_happy():
    """The run should end in the first step in which all agents are happy."""
    schelling = importlib.import_module("examples.caching_and_replay.model")
    model = schelling.Schelling(homophily=2, rng=42)
    model.run_for(200)

    happy = model.datacollector.get_model_vars_dataframe()["happy"]
    assert model.stopped
    assert model.time < 200
    assert happy.iloc[-1] == len(model.agents)
    assert (happy.iloc[:-1] < len(model.agents)).all()


def test_server_utilization_includes_unfinished_service():
    """Count only the busy time elapsed by each observation, even across runs."""
    mmc_queue = importlib.import_module("examples.mmc_queue.model")
    model = mmc_queue.MMcQueue(n_servers=2, rng=42)
    # Alternate service durations and interarrival times. The servers are busy
    # over [0, 4] and [1, 3], with no further arrivals until time 11.
    model.rng = Mock()
    model.rng.exponential.side_effect = [4.0, 1.0, 2.0, 10.0]

    assert model.server_utilization == 0.0
    model.run_until(2)
    assert model.server_utilization == 3 / 4
    model.run_until(3)
    assert model.server_utilization == 5 / 6
    model.run_until(5)
    assert model.server_utilization == 6 / 10


@pytest.mark.parametrize(
    ("mode", "consumer_preferences"),
    [
        ("default", "default"),
        ("moving_only", "price"),
    ],
)
def test_hotelling_reproducibility(mode, consumer_preferences):
    """Models with the same seed should produce identical trajectories."""
    hotelling = importlib.import_module("examples.hotelling_law.hotelling_law.model")
    m1 = hotelling.HotellingModel(
        mode=mode, consumer_preferences=consumer_preferences, rng=42
    )
    m2 = hotelling.HotellingModel(
        mode=mode, consumer_preferences=consumer_preferences, rng=42
    )
    m1.run_for(10)
    m2.run_for(10)

    df1 = m1.datacollector.get_model_vars_dataframe()
    df2 = m2.datacollector.get_model_vars_dataframe()
    assert df1.equals(df2)


@pytest.mark.parametrize("seed", range(5))
def test_harvest_season_interruptions_cost_no_work(seed):
    """Farmers should gather exactly what fits in the dry time before the storm."""
    harvest = importlib.import_module("examples.harvest_season.model")
    # Many short showers, so every farmer is interrupted often
    scenario = harvest.HarvestScenario(dry_spell=0.5, shower=0.3, rng=seed)
    model = harvest.HarvestSeason(scenario)
    model.run_for(100)
    assert model.time == scenario.storm_day
    assert model.stopped

    wet = sum(min(end, model.time) - start for start, end in model.showers)
    farmers = list(model.agents)
    assert min(len(farmer.work_periods) for farmer in farmers) > 5
    for farmer in farmers:
        possible = farmer.speed * (model.time - wet)
        assert farmer.gathered == pytest.approx(min(farmer.field, possible))

    assert model.barn == pytest.approx(sum(farmer.gathered for farmer in farmers))
    assert model.barn + model.lost == pytest.approx(model.total_field)


def test_harvest_season_shower_pauses_and_storm_cancels():
    """Work should pause in the rain, go on after it, and end with the storm."""
    harvest = importlib.import_module("examples.harvest_season.model")
    scenario = harvest.HarvestScenario(n_farmers=1, dry_spell=1e9, storm_day=6, rng=1)
    model = harvest.HarvestSeason(scenario)
    (farmer,) = model.agents
    speed = farmer.speed  # at most 1, so the field takes at least 5 dry days

    model.run_until(2)
    farmer.on_rain(3)
    model.run_until(4)
    assert farmer.harvest.is_resumable
    assert farmer.gathered == pytest.approx(2 * speed)
    assert model.barn == pytest.approx(2 * speed)

    model.run_until(6)
    assert farmer.work_periods == [[0, 2], [5, 6]]
    assert model.barn == pytest.approx(3 * speed)
    assert model.lost == pytest.approx(farmer.field - 3 * speed)
    assert model.stopped
