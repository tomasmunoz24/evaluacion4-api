from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()
GEO = {"latitude": -33.5, "longitude": -70.7, "formatted_address": "Maipú, Chile"}


class ApiTests(APITestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana", password="Clave-Segura-123")
        self.beto = User.objects.create_user("beto", password="Clave-Segura-123")

    def login(self, username):
        r = self.client.post("/api/auth/token/",
                             {"username": username, "password": "Clave-Segura-123"})
        self.assertEqual(r.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")

    def test_register_and_requires_auth(self):
        r = self.client.post("/api/auth/register/",
                             {"username": "nuevo", "password": "Otra-Clave-456"})
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("password", r.data)
        self.assertEqual(self.client.get("/api/places/").status_code, 401)

    @patch("places.views.geocode", return_value=GEO)
    def test_crud_and_guardian_isolation(self, _):
        self.login("ana")
        r = self.client.post("/api/places/", {"name": "Casa", "address": "Maipú"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["latitude"], -33.5)
        pid = r.data["id"]

        self.login("beto")
        self.assertEqual(self.client.get("/api/places/").data["count"], 0)
        self.assertEqual(self.client.get(f"/api/places/{pid}/").status_code, 404)

    @patch("places.views.geocode", return_value=GEO)
    def test_share_read_only(self, _):
        self.login("ana")
        pid = self.client.post("/api/places/", {"name": "Casa", "address": "Maipú"}).data["id"]
        r = self.client.post(f"/api/places/{pid}/share/", {"username": "beto"})
        self.assertEqual(r.status_code, 200)

        self.login("beto")
        self.assertEqual(self.client.get(f"/api/places/{pid}/").status_code, 200)
        self.assertEqual(self.client.patch(f"/api/places/{pid}/", {"name": "X"}).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/places/{pid}/").status_code, 403)

    def test_create_without_google_key_still_works(self):
        self.login("ana")
        r = self.client.post("/api/places/", {"name": "Sin mapa", "address": "Algún lugar"})
        self.assertEqual(r.status_code, 201)
        self.assertIsNone(r.data["latitude"])
