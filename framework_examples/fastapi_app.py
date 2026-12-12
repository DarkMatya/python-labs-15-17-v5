"""Порівняльний FastAPI-застосунок (ЛР18) - той самий JSON API, що й у Flask.

Запуск із папки проєкту:
    python -m uvicorn framework_examples.fastapi_app:app --host 127.0.0.1 --port 8001
Документація OpenAPI генерується автоматично: /docs і /openapi.json.
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .common import find_device, list_devices

app = FastAPI(title="Кімната мережевого обладнання (варіант 5)")


class DeviceResponse(BaseModel):
    """Схема відповіді: FastAPI перевіряє її і описує в OpenAPI."""
    id: int
    name: str
    serial: str


@app.get("/devices", response_model=list[DeviceResponse])
def devices(q: str = ""):
    # Той самий алгоритм пошуку, що й у Django та Flask (casefold).
    items = list_devices()
    if q.strip():
        items = [d for d in items if q.strip().casefold() in d["name"].casefold()]
    return items


@app.get("/devices/{device_id}", response_model=DeviceResponse)
def detail(device_id: int):  # анотація int: "abc" -> 422 ще до виклику функції
    device = find_device(device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Пристрій не знайдено")
    return device
