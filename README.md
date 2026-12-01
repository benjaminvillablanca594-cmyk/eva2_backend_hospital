# Hospital · Gestión de Pacientes

Aplicación Django conectada a MySQL para registrar pacientes y seguir su atención: En Espera → Atendido → Derivado o Dado de alta. Tiene inicio de sesión con JWT (Access y Refresh Token), sesiones que se mantienen al cerrar el navegador, páginas protegidas con un decorador propio, una API REST con Django REST Framework y validaciones en el navegador y en el servidor.

Programación Backend · EVA4 · Prof. Eric Railef

## Integrantes y aportes

### EVA4

| Integrante | Rama | Aporte |
|---|---|---|
| Benja | `bejota` | JWT con SimpleJWT (Access 5 min, Refresh 1 día, rotación y lista negra), login web que guarda los tokens en la sesión de Django, sesión persistente de 30 minutos, tabla `SesionUsuario`, decorador `sesion_web_requerida`, `SessionJWTAuthentication`, mensajes para tokens ausentes, vencidos o inválidos, logout y revocación. |
| Compañero | `zut` | Documentación Swagger/OpenAPI con drf-spectacular (`/api/docs/`), colección de Postman con pruebas automáticas, página "Mis sesiones" con la API para listar y revocar sesiones, y revocación desde el panel admin. |

### EVA3

| Integrante | Rama | Aporte |
|---|---|---|
| Benja | `bejota` | Login y cierre de sesión con token, protección de páginas y endpoints, mensajes de error de la API, migración inicial y diseño (estilos, íconos, plantilla base y página de login). |
| Compañero | `zut` | Modelos `Paciente` y `Atencion` (FK), migraciones 0002 y 0003, API REST de pacientes con validaciones, formulario compartido y ficha con el avance de la atención. |

## Cómo ejecutar (Windows + XAMPP)

1. Enciende MySQL en XAMPP. Debe existir la base de datos `hospital`.
2. En la carpeta del proyecto:

```
py -3.12 -m venv venv          (o: python -m venv venv)
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

3. Abre http://127.0.0.1:8000/ e ingresa con el usuario creado.

## Documentación y pruebas de la API

- **Swagger UI:** http://127.0.0.1:8000/api/docs/ (también ReDoc en `/api/redoc/` y el archivo OpenAPI en `/api/schema/`).
  1. Abre `POST /api/token/` → **Try it out** → escribe usuario y contraseña → **Execute**.
  2. Copia el `access`, presiona **Authorize** y pégalo (Swagger agrega `Bearer`).
  3. Prueba cualquier ruta con **Try it out**.
- **Postman:** importa `postman/Hospital_API_JWT.postman_collection.json`. En las variables de la colección cambia `usuario` y `clave`, ejecuta **Login** (guarda los tokens solo) y luego el resto, o todo junto con **Run collection** (23 solicitudes con pruebas).

## Cómo funciona la sesión

1. `login.html` envía usuario y contraseña a `POST /web/login/` (con el token CSRF).
2. Django crea el **Access Token** (5 min) y el **Refresh Token** (1 día) y los guarda en la sesión (tabla `django_session`). El navegador recibe solo la cookie `sessionid` (HttpOnly, 30 minutos).
3. La sesión queda registrada en `hospitalapp_sesionusuario`: usuario, clave de sesión, `jti` del Refresh, IP, navegador, vencimiento y estado.
4. Cada página protegida pasa por `@sesion_web_requerida`: si no hay sesión válida, redirige al login. Si el Access venció, lo renueva con el Refresh.
5. La API toma el Access Token de la sesión (`SessionJWTAuthentication`) o del encabezado `Authorization: Bearer <access>` (Postman).
6. Al salir (`POST /web/logout/`) el Refresh queda en la lista negra (`token_blacklist_blacklistedtoken`), la sesión se marca como cerrada y se borra.
7. En **Mis sesiones** (`/sesiones/`) cada usuario ve sus sesiones y puede revocar cualquiera. El admin también puede revocarlas desde `/admin/` (acción "Revocar las sesiones seleccionadas").

## API

| Método | Ruta | Qué hace |
|---|---|---|
| POST | `/api/token/` | Recibe usuario y contraseña y devuelve `access` y `refresh` |
| POST | `/api/token/refresh/` | Recibe el `refresh` y devuelve un `access` nuevo (y un `refresh` nuevo) |
| POST | `/api/logout/` | Revoca el `refresh` (lista negra) |
| GET | `/api/perfil/` | Datos del usuario dueño del token |
| GET | `/api/sesiones/` | Lista las sesiones web del usuario |
| DELETE | `/api/sesiones/{id}/` | Revoca una sesión |
| GET | `/api/pacientes/` | Lista los pacientes (filtro opcional `?rut=`) |
| POST | `/api/pacientes/` | Crea un paciente: queda En Espera con su primera atención |
| GET | `/api/pacientes/{id}/` | Consulta un paciente con su historial |
| PUT | `/api/pacientes/{id}/` | Actualiza todos los datos del paciente |
| PATCH | `/api/pacientes/{id}/` | Avanza el estado con el detalle de la atención |
| DELETE | `/api/pacientes/{id}/` | Elimina el paciente y su historial |

Las rutas protegidas piden `Authorization: Bearer <access>`. Sin token, o con un token vencido o inválido, responden 401 con un mensaje que explica el problema.
