"""Спільні дані Flask-прикладу: пристрої варіанта 5 (вигадані, лише в пам'яті)."""
DEVICES = (
    {"id": 1, "name": "Мережа стійка", "serial": "V05-A"},
    {"id": 2, "name": "Мережа шафа", "serial": "V05-B"},
    {"id": 3, "name": "Офіс", "serial": "V05-C"},
)


def list_devices():
    # Нові словники, щоб клієнт не міг змінити вихідний набір.
    return [dict(d) for d in DEVICES]


def find_device(device_id):
    return next((dict(d) for d in DEVICES if d["id"] == device_id), None)
