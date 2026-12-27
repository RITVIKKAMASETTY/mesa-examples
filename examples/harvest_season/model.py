"""Harvest season: get the crop in before the storm, between the showers.

Farmers harvest their fields while it's dry. A shower interrupts them, and when
it stops they continue where they left off. At the end of the season a storm
destroys everything that is still on the fields.
"""

from mesa import Model
from mesa.experimental.scenarios import Scenario

try:
    from .agents import Farmer
except ImportError:
    from agents import Farmer


class HarvestScenario(Scenario):
    """Scenario for the harvest season. All times are in days.

    Args:
        n_farmers: Number of farmers, with one field each.
        dry_spell: Average time between two showers.
        shower: Average length of a shower.
        storm_day: Day of the storm that ends the season.
        rng: Seed for the random number generator.
    """

    n_farmers: int = 8
    dry_spell: float = 3.0
    shower: float = 1.5
    storm_day: float = 20.0


class HarvestSeason(Model):
    """Farmers who harvest their fields between the showers.

    There is no step method. Everything happens when an action ends, or when the
    weather changes.

    Attributes:
        barn: Hectares of crop that were brought in, updated each time a farmer
            stops harvesting.
        lost: Hectares of crop that the storm destroyed.
        showers: The (start, end) of every shower until now.
    """

    def __init__(self, scenario: HarvestScenario = HarvestScenario) -> None:
        """Create the farmers and schedule the weather.

        Args:
            scenario: The parameters of the model.

        Raises:
            ValueError: If one of the times is not positive.
        """
        super().__init__(scenario=scenario)
        for name in ("dry_spell", "shower", "storm_day"):
            if not getattr(self.scenario, name) > 0:
                raise ValueError(f"{name} must be positive")

        self.barn = 0.0
        self.lost = 0.0
        self.showers: list[tuple[float, float]] = []

        for _ in range(self.scenario.n_farmers):
            Farmer(self, field=self.rng.uniform(5, 15), speed=self.rng.uniform(0.6, 1))

        self.schedule_next_shower()
        self.schedule_event(self.start_storm, at=self.scenario.storm_day)

    def schedule_next_shower(self) -> None:
        """Let it rain again after a random dry spell."""
        dry_spell = self.rng.exponential(self.scenario.dry_spell)
        self.schedule_event(self.start_shower, after=dry_spell)

    def start_shower(self) -> None:
        """Send everyone who is still harvesting inside until the rain stops."""
        duration = self.rng.exponential(self.scenario.shower)
        self.showers.append((self.time, self.time + duration))
        for farmer in self.agents_by_type[Farmer]:
            farmer.on_rain(duration)
        self.schedule_event(self.schedule_next_shower, after=duration)

    def start_storm(self) -> None:
        """End every harvest that isn't finished, and the season."""
        for farmer in self.agents_by_type[Farmer]:
            farmer.harvest.cancel()
        self.stop()

    @property
    def total_field(self) -> float:
        """Size of all fields together, in hectares."""
        return sum(farmer.field for farmer in self.agents_by_type[Farmer])


if __name__ == "__main__":
    N_SEASONS = 200
    print(f"{'Dry spell':>9} {'Shower':>7} {'Interruptions':>14} {'Crop saved':>11}")
    for dry_spell, shower in [(0.3, 0.15), (3, 1.5), (12, 6), (3, 3)]:
        saved = interruptions = 0
        for seed in range(N_SEASONS):
            scenario = HarvestScenario(dry_spell=dry_spell, shower=shower, rng=seed)
            model = HarvestSeason(scenario)
            model.run_until(scenario.storm_day)
            farmers = model.agents_by_type[Farmer]
            saved += model.barn / model.total_field
            starts = sum(len(farmer.work_periods) for farmer in farmers)
            interruptions += starts / len(farmers) - 1
        print(
            f"{dry_spell:>9} {shower:>7} {interruptions / N_SEASONS:>14.1f} "
            f"{saved / N_SEASONS:>11.0%}"
        )
