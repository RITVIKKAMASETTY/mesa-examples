"""The farmers of the harvest season and what they do."""

from __future__ import annotations

from mesa import Agent, Model
from mesa.experimental.actions import Action, HasActions


class Harvest(Action):
    """Harvest the farmer's whole field, in as many attempts as it takes."""

    def __init__(self, farmer: Farmer) -> None:
        """Create the harvest of one field.

        Args:
            farmer: The farmer who harvests their field.
        """
        super().__init__(farmer, duration=lambda farmer: farmer.field / farmer.speed)

    def on_start(self) -> None:
        """Note when the farmer starts. This also runs when they resume."""
        self.agent.work_periods.append([self.model.time, None])

    def on_progress(self, delta: float) -> None:
        """Bring the crop of this attempt to the barn, finished or not."""
        self.model.barn += delta * self.agent.field

    def on_stop(self) -> None:
        """Note when the farmer stops."""
        self.agent.work_periods[-1][1] = self.model.time

    def on_cancel(self) -> None:
        """Lose the crop that is still on the field."""
        self.model.lost += (1 - self.progress) * self.agent.field


class Shelter(Action):
    """Wait until the rain stops. This is more important than the harvest."""

    def __init__(self, farmer: Farmer, duration: float) -> None:
        """Create the wait for one shower.

        Args:
            farmer: The farmer who takes shelter.
            duration: How long the shower lasts, in days.
        """
        super().__init__(farmer, duration=duration, priority=1)


class Farmer(HasActions, Agent):
    """A farmer who harvests a single field and takes shelter from the rain.

    Attributes:
        field: Size of the field, in hectares.
        speed: Hectares the farmer harvests per dry day.
        harvest: The harvest of the field. It's the same action all season.
        work_periods: The [start, end] of each time the farmer was harvesting.
            The end is None while they are still at it.
    """

    def __init__(self, model: Model, field: float, speed: float) -> None:
        """Create a farmer, who starts to harvest right away.

        Args:
            model: The model the farmer belongs to.
            field: Size of the field, in hectares.
            speed: Hectares the farmer harvests per dry day.
        """
        super().__init__(model)
        self.field = field
        self.speed = speed
        self.work_periods: list[list[float | None]] = []
        self.harvest = Harvest(self)
        self.start_action(self.harvest)

    @property
    def gathered(self) -> float:
        """Hectares harvested until now, including the current attempt."""
        return self.harvest.progress * self.field

    def on_rain(self, duration: float) -> None:
        """Interrupt the harvest to take shelter.

        Args:
            duration: How long the shower lasts, in days.
        """
        if self.is_busy:
            self.interrupt_for(Shelter(self, duration))

    def on_idle(self, previous: Action | None) -> None:
        """Continue the harvest where it was interrupted.

        Mesa calls this when an action has ended and the farmer has nothing to do.

        Args:
            previous: The action that ended.
        """
        if self.harvest.is_resumable:
            self.harvest.resume()
