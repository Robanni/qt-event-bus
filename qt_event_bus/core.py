from __future__ import annotations

import logging
from typing import Type, Callable

from PySide6.QtCore import QObject, Signal, Slot

logger = logging.getLogger("qt_event_bus")


class Event:
    pass


class EventSignalWrapper(QObject):
    """
    Lightweight QObject that provides a single Qt signal for a specific event type.
    """

    signal: Signal = Signal(object)

    def __init__(self, event_type: Type[Event]) -> None:
        super().__init__()
        self.event_type = event_type
        self._connections: list[tuple[QObject, Callable]] = []

    def connect(self, slot: Callable) -> None:
        self.signal.connect(slot)
        if hasattr(slot, "__self__") and isinstance(slot.__self__, QObject):
            obj = slot.__self__
            obj.destroyed.connect(lambda _: self.disconnect(slot))
            self._connections.append((obj, slot))
        logger.debug(f"Connected slot {slot} to event {self.event_type.__name__}")

    def disconnect(self, slot: Callable) -> None:
        try:
            self.signal.disconnect(slot)
            self._connections = [
                (obj, s) for (obj, s) in self._connections if s != slot
            ]
            logger.debug(
                f"Disconnected slot {slot} from event {self.event_type.__name__}"
            )
        except (TypeError, RuntimeError):
            pass

    def emit(self, event: Event) -> None:
        logger.debug(f"Emitting event {event.__class__.__name__}")
        self.signal.emit(event)


class QtEventBus(QObject):
    """
    Central event bus for PySide6 that dynamically creates signals for each event type.
    """

    def __init__(self) -> None:
        super().__init__()
        self._signals: dict[Type[Event], EventSignalWrapper] = {}
        logger.info("QtEventBus initialized")

    def _get_or_create_signal(self, event_type: Type[Event]) -> EventSignalWrapper:
        if event_type not in self._signals:
            self._signals[event_type] = EventSignalWrapper(event_type)
            logger.debug(f"Created new signal for event {event_type.__name__}")
        return self._signals[event_type]

    def subscribe(self, event_type: Type[Event], slot: Callable) -> None:
        """
        Subscribe QObject slot to a specific event type.
        """
        wrapper = self._get_or_create_signal(event_type)
        wrapper.connect(slot)
        logger.info(f"Subscribed {slot} to {event_type.__name__}")

    def unsubscribe(self, event_type: Type[Event], slot: Callable) -> None:
        wrapper = self._signals.get(event_type)
        if not wrapper:
            logger.warning(
                f"Tried to unsubscribe from unregistered event {event_type.__name__}"
            )
            return
        wrapper.disconnect(slot)
        logger.info(f"Unsubscribed {slot} from {event_type.__name__}")

        # Clean up wrapper if no connections remain
        if not wrapper._connections:
            self._signals.pop(event_type, None)
            wrapper.deleteLater()
            logger.debug(f"Removed signal wrapper for {event_type.__name__}")

    @Slot(object)
    def emit_event(self, event: Event) -> None:
        wrapper = self._signals.get(type(event))
        if not wrapper:
            logger.debug(f"No subscribers for event {type(event).__name__}")
            return
        wrapper.emit(event)
        logger.info(f"Event emitted: {type(event).__name__}")
