"""Occupancy rule engine for activity and overcrowding events."""

from __future__ import annotations

from dataclasses import dataclass, field

from office_cv_analytics.models import AlertEvent


@dataclass
class RoomRuleState:
    previous_occupancy: int = 0
    overcrowd_streak: int = 0
    overcrowded: bool = False
    seen_activity: bool = False


@dataclass
class RuleEngine:
    hold_frames: int = 3
    _rooms: dict[str, RoomRuleState] = field(default_factory=dict)

    def evaluate(
        self,
        *,
        room_id: str,
        room_name: str,
        occupancy: int,
        threshold: int,
    ) -> list[AlertEvent]:
        state = self._rooms.setdefault(room_id, RoomRuleState())
        events: list[AlertEvent] = []

        if occupancy > 0 and state.previous_occupancy == 0:
            events.append(
                AlertEvent(
                    room_id=room_id,
                    room_name=room_name,
                    event_type="activity_started",
                    occupancy=occupancy,
                    threshold=threshold,
                    message=f"{room_name}: activity started ({occupancy} people).",
                )
            )
            state.seen_activity = True

        if occupancy >= threshold:
            state.overcrowd_streak += 1
        else:
            state.overcrowd_streak = 0

        if state.overcrowd_streak >= self.hold_frames and not state.overcrowded:
            state.overcrowded = True
            events.append(
                AlertEvent(
                    room_id=room_id,
                    room_name=room_name,
                    event_type="overcrowding",
                    occupancy=occupancy,
                    threshold=threshold,
                    message=(
                        f"{room_name}: overcrowding detected "
                        f"({occupancy} people, threshold {threshold})."
                    ),
                )
            )
        elif state.overcrowded and occupancy < threshold:
            state.overcrowded = False
            events.append(
                AlertEvent(
                    room_id=room_id,
                    room_name=room_name,
                    event_type="occupancy_cleared",
                    occupancy=occupancy,
                    threshold=threshold,
                    message=(
                        f"{room_name}: occupancy back under threshold ({occupancy}/{threshold})."
                    ),
                )
            )

        state.previous_occupancy = occupancy
        return events

    def is_overcrowded(self, room_id: str) -> bool:
        return self._rooms.get(room_id, RoomRuleState()).overcrowded
