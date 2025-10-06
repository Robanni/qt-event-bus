# qt-event-bus

**Simple Qt EventBus for PySide6**  

`qt_event_bus` — лёгкий и удобный EventBus для PySide6, позволяющий централизованно управлять событиями между `QObject`-подписчиками и их слотами.  
Идеально подходит для средних проектов, где GUI и бизнес-логика разделены, и нужна динамическая подписка на события.

---

## 🔹 Особенности

- Поддержка динамических событий (подписка на любые типы, наследующие `Event`)
- Сигналы и слоты PySide6 (`QObject`) остаются родными
- Простая интеграция в существующие проекты PySide6
- Управление подписчиками через `subscribe` / `unsubscribe`
- Автоматическая очистка подписок при удалении объектов
- Лёгкий, без сторонних зависимостей, полностью на Python 3.12

---

## Пример использования

```python
class MyEvent(Event):
    pass


class Receiver(QWidget):
    @Slot(object)
    def handle_event(self, event: MyEvent):
        print("Received event!", event)


bus = QtEventBus()
r = Receiver()
bus.subscribe(MyEvent, r.handle_event)

bus.emit_event(MyEvent())
```

---

## 🔹 Установка

Для локальной разработки:

```bash
pip install git+https://github.com/Robanni/qt-event-bus.git
