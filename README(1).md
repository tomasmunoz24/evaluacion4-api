# API de Lugares — Evaluación N°4 Programación Back End

API REST con **Django REST Framework**, autenticación **Simple JWT**, permisos por objeto con
**Django Guardian** e integración externa con **Google OAuth 2.0** (iniciar sesión con Google).
Cada usuario registra lugares (nombre + dirección). Un lugar solo es visible para su dueño y para quienes él comparta.
Opcionalmente, si se define `GOOGLE_MAPS_API_KEY`, la API también obtiene latitud/longitud con Google Maps.

## Ejecución local
```bash
python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # y exporta las variables (o define DEBUG=True)
export DEBUG=True GOOGLE_MAPS_API_KEY=tu_key
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
python manage.py test
```
Documentación interactiva (Swagger): `/api/docs/`

## Endpoints
| Método | Ruta | Auth | Descripción |
|---|---|---|---|
| GET | `/` | No | Health check `{"status":"ok"}` |
| POST | `/api/auth/register/` | No | Crea usuario `{username, email, password}` |
| POST | `/api/auth/token/` | No | Login → `{access, refresh}` |
| POST | `/api/auth/token/refresh/` | No | Renueva token `{refresh}` |
| GET | `/api/auth/google/login/` | No | Redirige a Google para iniciar sesión |
| GET | `/api/auth/google/callback/` | No | Google vuelve aquí; devuelve `{access, refresh, user}` |
| POST | `/api/auth/google/` | No | Alternativa para frontend: `{id_token}` de Google → JWT |
| POST | `/api/auth/logout/` | No | Invalida refresh `{refresh}` (blacklist) |
| GET | `/api/places/` | JWT | Lista lugares accesibles (paginado, 10 por página) |
| POST | `/api/places/` | JWT | Crea lugar `{name, description?, address}`; geocodifica con Google Maps |
| GET | `/api/places/{id}/` | JWT + `view_place` | Detalle |
| PUT/PATCH | `/api/places/{id}/` | JWT + `change_place` | Edita (re-geocodifica si cambia `address`) |
| DELETE | `/api/places/{id}/` | JWT + `delete_place` | Elimina |
| POST | `/api/places/{id}/share/` | JWT (solo dueño) | Comparte `{username, can_edit}` |

Todas las rutas protegidas requieren el header `Authorization: Bearer <access>`.

### Ejemplo
```bash
curl -X POST $URL/api/auth/register/ -H "Content-Type: application/json" \
  -d '{"username":"ana","password":"Clave-Segura-123"}'
curl -X POST $URL/api/auth/token/ -H "Content-Type: application/json" \
  -d '{"username":"ana","password":"Clave-Segura-123"}'
curl -X POST $URL/api/places/ -H "Authorization: Bearer $ACCESS" -H "Content-Type: application/json" \
  -d '{"name":"Sede Maipú","address":"Av. Pajaritos 1234, Maipú"}'
```
Respuesta (JSON):
```json
{"id":1,"name":"Sede Maipú","description":"","address":"Av. Pajaritos 1234, Maipú",
 "latitude":-33.51,"longitude":-70.76,"formatted_address":"...","owner":"ana",
 "created_at":"...","updated_at":"..."}
```
Códigos: 200/201 OK · 400 validación · 401 sin token · 403 sin permiso · 404 no existe/no visible.

## Configurar Google OAuth (Google Cloud, sin tarjeta)
1. console.cloud.google.com → tu proyecto → **APIs y servicios → Pantalla de consentimiento de OAuth**.
   Tipo **Externo**, completa nombre y correo; en **Usuarios de prueba** agrega tu correo de Google.
2. **Credenciales → Crear credenciales → ID de cliente de OAuth → Aplicación web**.
3. En **URIs de redireccionamiento autorizados** agrega (exactamente):
   - `http://127.0.0.1:8000/api/auth/google/callback/`
   - `https://<tu-servicio>.onrender.com/api/auth/google/callback/`
4. Copia el **ID de cliente** y el **secreto** en las variables `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`
   (en local con `$env:GOOGLE_CLIENT_ID="..."` en PowerShell; en Render en *Environment*).
5. Prueba abriendo en el navegador `/api/auth/google/login/`: eliges tu cuenta y la API responde con el JWT.
   Usa el `access` en `Authorization: Bearer <access>` para llamar a `/api/places/`.

## Seguridad aplicada
- Contraseñas validadas y hasheadas; `SECRET_KEY` y API keys por variables de entorno.
- Access token 30 min, refresh 1 día con rotación y blacklist.
- Permisos por objeto (Guardian): un usuario no ve ni modifica lugares ajenos.
- Throttling (30/min anónimo, 120/min usuarios), HTTPS forzado, HSTS y cookies seguras en producción.

## Despliegue en Render (PPT 4)
1. Sube el proyecto a GitHub.
2. En Render: **New → Blueprint** y elige el repositorio (usa `render.yaml`: crea web service + PostgreSQL),
   o crea manualmente un Web Service con Build `./build.sh` y Start `gunicorn config.wsgi:application`.
3. Define `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` (y `DATABASE_URL` si no usas el Blueprint).
4. Cuando termine el deploy, la URL `https://<tu-servicio>.onrender.com/` debe responder `{"status":"ok"}`.
5. Crea un superusuario desde la pestaña **Shell** de Render: `python manage.py createsuperuser`.
