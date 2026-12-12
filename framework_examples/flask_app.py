"""Порівняльний Flask-застосунок (ЛР15). Запуск із папки проєкту:
python -m flask --app framework_examples.flask_app run --port 5000
"""
from flask import Flask, abort, jsonify, render_template

from .common import find_device, list_devices

app = Flask(__name__)


@app.get("/")                         # маршрут = декоратор над функцією
def index():
    return render_template("devices.html", devices=list_devices())


@app.get("/devices")
def devices():
    return jsonify(list_devices())


@app.get("/devices/<int:device_id>")  # конвертер int, як <int:pk> у Django
def detail(device_id):
    device = find_device(device_id)
    if device is None:
        abort(404)
    return jsonify(device)
