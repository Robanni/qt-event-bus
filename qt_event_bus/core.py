from __future__ import annotations

import logging
from typing import Type, Callable
from weakref import WeakKeyDictionary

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
        self._slots: set[Callable] = set()
        self._object_slots: WeakKeyDictionary[QObject, set[Callable]] = WeakKeyDictionary()
        self._destroyed_handlers: dict[QObject, Callable] = {}

    @property
    def has_subscribers(self) -> bool:
        return bool(self._slots)

    def _bind_destroy_handler(self, obj: QObject) -> None:
        if obj in self._destroyed_handlers:
            return

        def _on_destroyed(_: object | None = None, *, qobj: QObject = obj) -> None:
            self._purge_object_slots(qobj)

        self._destroyed_handlers[obj] = _on_destroyed
        obj.destroyed.connect(_on_destroyed)

    def _purge_object_slots(self, obj: QObject) -> None:
        slots = self._object_slots.pop(obj, set())
        self._destroyed_handlers.pop(obj, None)
        for slot in list(slots):
            if slot not in self._slots:
                continue
            try:
                self.signal.disconnect(slot)
            except Exception:
                logger.debug(
                    "Slot was already detached by Qt during object cleanup for event %s",
                    self.event_type.__name__,
                    exc_info=True,
                )
            self._slots.discard(slot)
            logger.debug(
                "Auto-disconnected slot after QObject destruction for event %s",
                self.event_type.__name__,
            )

    def connect(self, slot: Callable) -> None:
        if slot in self._slots:
            logger.debug(
                "Ignored duplicate subscription for slot %s on event %s",
                slot,
                self.event_type.__name__,
            )
            return
        self.signal.connect(slot)
        self._slots.add(slot)
        if hasattr(slot, "__self__") and isinstance(slot.__self__, QObject):
            obj = slot.__self__
            object_slots = self._object_slots.setdefault(obj, set())
            object_slots.add(slot)
            self._bind_destroy_handler(obj)
        logger.debug("Connected slot %s to event %s", slot, self.event_type.__name__)

    def disconnect(self, slot: Callable) -> None:
        if slot not in self._slots:
            logger.debug(
                "Ignored disconnect for missing slot %s on event %s",
                slot,
                self.event_type.__name__,
            )
            return

        obj = slot.__self__ if hasattr(slot, "__self__") else None
        try:
            self.signal.disconnect(slot)
        except (TypeError, RuntimeError):
            logger.debug(
                "Qt disconnect reported missing slot %s for event %s",
                slot,
                self.event_type.__name__,
            )
        finally:
            self._slots.discard(slot)
            if isinstance(obj, QObject) and obj in self._object_slots:
                object_slots = self._object_slots[obj]
                object_slots.discard(slot)
                if not object_slots:
                    self._object_slots.pop(obj, None)
                    self._destroyed_handlers.pop(obj, None)
            logger.debug("Disconnected slot %s from event %s", slot, self.event_type.__name__)

    def emit(self, event: Event) -> None:
        logger.debug("Emitting event %s", event.__class__.__name__)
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
            logger.debug("Created new signal for event %s", event_type.__name__)
        return self._signals[event_type]

    def _cleanup_wrapper_if_empty(self, event_type: Type[Event]) -> None:
        wrapper = self._signals.get(event_type)
        if not wrapper or wrapper.has_subscribers:
            return
        self._signals.pop(event_type, None)
        wrapper.deleteLater()
        logger.debug("Removed signal wrapper for %s", event_type.__name__)

    def subscribe(self, event_type: Type[Event], slot: Callable) -> None:
        """
        Subscribe QObject slot to a specific event type.
        """
        wrapper = self._get_or_create_signal(event_type)
        wrapper.connect(slot)
        logger.info("Subscribed %s to %s", slot, event_type.__name__)

    def unsubscribe(self, event_type: Type[Event], slot: Callable) -> None:
        wrapper = self._signals.get(event_type)
        if not wrapper:
            logger.warning("Tried to unsubscribe from unregistered event %s", event_type.__name__)
            return
        wrapper.disconnect(slot)
        self._cleanup_wrapper_if_empty(event_type)
        logger.info("Unsubscribed %s from %s", slot, event_type.__name__)

    @Slot(object)
    def emit_event(self, event: Event) -> None:
        wrapper = self._signals.get(type(event))
        if not wrapper:
            logger.debug("No subscribers for event %s", type(event).__name__)
            return
        wrapper.emit(event)
        self._cleanup_wrapper_if_empty(type(event))
        logger.info("Event emitted: %s", type(event).__name__)
