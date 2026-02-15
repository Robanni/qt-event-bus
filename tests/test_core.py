from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Slot

from qt_event_bus import Event, QtEventBus


class TestEvent(Event):
    pass


def _app() -> QCoreApplication:
    app = QCoreApplication.instance()
    if app is None:
        app = QCoreApplication([])
    return app


def test_unsubscribe_keeps_other_function_subscribers() -> None:
    bus = QtEventBus()
    calls: list[str] = []

    def first(_: TestEvent) -> None:
        calls.append("first")

    def second(_: TestEvent) -> None:
        calls.append("second")

    bus.subscribe(TestEvent, first)
    bus.subscribe(TestEvent, second)

    bus.unsubscribe(TestEvent, first)
    bus.emit_event(TestEvent())

    assert calls == ["second"]
    assert TestEvent in bus._signals


def test_duplicate_subscribe_is_idempotent() -> None:
    bus = QtEventBus()
    calls = 0

    def handler(_: TestEvent) -> None:
        nonlocal calls
        calls += 1

    bus.subscribe(TestEvent, handler)
    bus.subscribe(TestEvent, handler)
    bus.emit_event(TestEvent())

    assert calls == 1

    bus.unsubscribe(TestEvent, handler)
    bus.emit_event(TestEvent())

    assert calls == 1
    assert TestEvent not in bus._signals


def test_destroyed_qobject_slot_is_auto_removed() -> None:
    app = _app()
    bus = QtEventBus()

    class Receiver(QObject):
        @Slot(object)
        def on_event(self, _: TestEvent) -> None:
            pass

    receiver = Receiver()
    bus.subscribe(TestEvent, receiver.on_event)

    receiver.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()

    assert TestEvent in bus._signals
    assert not bus._signals[TestEvent].has_subscribers

    bus.emit_event(TestEvent())
    assert TestEvent not in bus._signals
