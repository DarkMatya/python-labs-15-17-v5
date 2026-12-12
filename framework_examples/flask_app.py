"""Порівняльний Flask-застосунок (ЛР15-18). Запуск із папки проєкту:
python -m flask --app framework_examples.flask_app run --port 5000
"""
from flask import Flask, abort, jsonify, render_template, request

from .common import find_device, list_devices

app = Flask(__name__)


@app.get("/")                         # маршрут = декоратор над функцією
def index():
    q = request.args.get("q", "").strip()
    devices = list_devices()
    if q:  # той самий алгоритм пошуку, що й у Django (casefold)
        devices = [d for d in devices if q.casefold() in d["name"].casefold()]
    return render_template("devices.html", devices=devices, q=q)


@app.get("/devices")
def devices():
    q = request.args.get("q", "").strip()
    items = list_devices()
    if q:
        items = [d for d in items if q.casefold() in d["name"].casefold()]
    return jsonify(items)


@app.get("/devices/<int:device_id>")  # конвертер int, як <int:pk> у Django
def detail(device_id):
    device = find_device(device_id)
    if device is None:
        abort(404)
    return jsonify(device)
