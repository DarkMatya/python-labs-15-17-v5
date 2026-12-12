"""ЛР18: порівняння Flask і FastAPI на однаковому контракті JSON API.

Окремий запуск:  python -m unittest framework_examples.test_frameworks -v
(також входить до загального manage.py test -v 2).
"""
import unittest

from fastapi.testclient import TestClient

from .common import DEVICES, find_device
from .fastapi_app import app as fastapi_app
from .flask_app import app as flask_app

V05_A = {"id": 1, "name": "Мережа стійка", "serial": "V05-A"}


class FrameworkContractTests(unittest.TestCase):
    def setUp(self):
        self.flask = flask_app.test_client()
        self.fastapi = TestClient(fastapi_app)
        self.addCleanup(self.fastapi.close)

    def test_list_same(self):
        a, b = self.flask.get("/devices"), self.fastapi.get("/devices")
        self.assertEqual((a.status_code, b.status_code), (200, 200))
        self.assertEqual(a.get_json(), b.json())
        self.assertEqual([d["serial"] for d in b.json()], ["V05-A", "V05-B", "V05-C"])

    def test_search_same(self):
        a = self.flask.get("/devices", query_string={"q": "мережа"}).get_json()
        b = self.fastapi.get("/devices", params={"q": "мережа"}).json()
        self.assertEqual(a, b)
        self.assertEqual([d["serial"] for d in b], ["V05-A", "V05-B"])
        self.assertEqual(self.fastapi.get("/devices", params={"q": "неіснуючий-зразок"}).json(), [])

    def test_detail(self):
        self.assertEqual(self.flask.get("/devices/1").get_json(), V05_A)
        self.assertEqual(self.fastapi.get("/devices/1").json(), V05_A)

    def test_missing_404(self):
        self.assertEqual(self.flask.get("/devices/999").status_code, 404)
        response = self.fastapi.get("/devices/999")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Пристрій не знайдено"})

    def test_wrong_type(self):
        # Flask: конвертер <int:...> не збігся -> маршруту немає -> 404.
        # FastAPI: маршрут є, але параметр не int -> помилка валідації 422.
        self.assertEqual(self.flask.get("/devices/abc").status_code, 404)
        response = self.fastapi.get("/devices/abc")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"][0]["loc"], ["path", "device_id"])

    def test_post_405(self):
        self.assertEqual(self.flask.post("/devices/1").status_code, 405)
        self.assertEqual(self.fastapi.post("/devices/1").status_code, 405)

    def test_openapi_schema(self):
        response = self.fastapi.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        schema = response.json()
        self.assertIn("/devices/{device_id}", schema["paths"])
        self.assertEqual(set(schema["components"]["schemas"]["DeviceResponse"]["required"]),
                         {"id", "name", "serial"})
        self.assertEqual(self.fastapi.get("/docs").status_code, 200)

    def test_copy_independence(self):
        device = find_device(1)
        device["name"] = "Змінено копію"
        self.assertEqual(DEVICES[0]["name"], "Мережа стійка")
        self.assertIsNone(find_device(999))


if __name__ == "__main__":
    unittest.main()
