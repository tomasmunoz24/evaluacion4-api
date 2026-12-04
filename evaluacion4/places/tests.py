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


from django.test import override_settings  # noqa: E402


@override_settings(GOOGLE_CLIENT_ID="cid", GOOGLE_CLIENT_SECRET="secret")
class GoogleOAuthTests(APITestCase):
    INFO = {"aud": "cid", "iss": "accounts.google.com", "email": "ana@gmail.com",
            "email_verified": "true", "given_name": "Ana", "family_name": "Pérez"}

    def test_login_redirects_to_google(self):
        r = self.client.get("/api/auth/google/login/")
        self.assertEqual(r.status_code, 302)
        self.assertIn("accounts.google.com", r["Location"])
        self.assertIn("client_id=cid", r["Location"])

    def test_callback_rejects_bad_state(self):
        r = self.client.get("/api/auth/google/callback/?code=x&state=falso")
        self.assertEqual(r.status_code, 400)

    @patch("places.google_oauth.verify_id_token", return_value=INFO)
    @patch("places.google_oauth.exchange_code", return_value="tok")
    def test_full_flow_returns_jwt_and_usable_token(self, *_):
        loc = self.client.get("/api/auth/google/login/")["Location"]
        state = loc.split("state=")[1].split("&")[0]
        r = self.client.get(f"/api/auth/google/callback/?code=abc&state={state}")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)
        self.assertEqual(User.objects.get(email="ana@gmail.com").username, "ana")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        self.assertEqual(self.client.get("/api/places/").status_code, 200)

    @patch("places.google_oauth.verify_id_token", return_value=INFO)
    def test_id_token_endpoint_reuses_existing_user(self, _):
        User.objects.create_user("ana", email="ana@gmail.com", password="x")
        r = self.client.post("/api/auth/google/", {"id_token": "t"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(User.objects.filter(email="ana@gmail.com").count(), 1)

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_not_configured(self):
        self.assertEqual(self.client.get("/api/auth/google/login/").status_code, 503)
