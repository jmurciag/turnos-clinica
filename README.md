# Turnos Clínica

API para que pacientes reserven y cancelen turnos con médicos.

Proyecto Python (FastAPI, pytest) inicializado por Andamio Cuadrilla. Hexagonal con tests/test_arquitectura.py, pytest, SQLAlchemy, Postgres y Keycloak. Las historias se construyen sobre esta estructura, y las pruebas de arquitectura son las reglas del proyecto: el agente no puede modificarlas.

## Poner a funcionar la app

### 1. Requisitos

- Python 3.12 (`python3 --version`).
- Docker con Docker Compose, para la base de datos y Keycloak en local.
- Para el frontend: Node.js 20 o posterior.

### 2. Levantar Postgres y Keycloak

```bash
docker compose up -d
```

`docker-compose.yml` levanta Postgres en el puerto 5433 (base, usuario y clave `app`) y Keycloak en el
8180, que la primera vez **importa el realm `turnos-clinica`** desde `keycloak/realm.json`: los roles de la app,
el cliente del frontend y el usuario `admin` (clave temporal `cambiar-esta-clave`). Para crear el realm en otro
Keycloak, o a mano, seguir [keycloak/README.md](keycloak/README.md).

Esperar a que Keycloak termine de arrancar: `docker compose logs -f keycloak` muestra
`Listening on: http://0.0.0.0:8080`.

### 3. Instalar las dependencias

```bash
python3 -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Configurar y arrancar el backend

```bash
export DATABASE_URL=postgresql://turnos_clinica:turnos_clinica@localhost:5433/turnos_clinica
export DATABASE_SCHEMA=turnos_clinica
export OIDC_ISSUER=http://localhost:8180/realms/turnos-clinica
uvicorn app.main:app --reload --port 8080
```

Al arrancar corre `app/adaptadores/persistencia/schema.sql`, que crea el esquema `turnos_clinica` con sus tablas (de forma aditiva: nunca
borra nada). Comprobar que responde: `curl http://localhost:8080/salud`. El resto de los endpoints exige
un token de Keycloak (sin él responden 401).

Otras variables: `CORS_ORIGENES` (orígenes del frontend, por defecto `http://localhost:5173`),
`ARCHIVOS_*` (disco o S3/MinIO), `SMTP_*` y `NOTIFICACIONES_REMITENTE`. Con Docker:
`docker build -t turnos-clinica . && docker run -p 8080:8080 -e DATABASE_URL=... turnos-clinica` (dentro del
contenedor `localhost` es el propio contenedor: usar `host.docker.internal` para llegar a Postgres y a
Keycloak).

### 5. Usuarios y roles

Crear los usuarios en la consola de Keycloak (`http://localhost:8180/admin`, usuario y clave `admin`) y
asignarles los roles de la app: la tabla de [keycloak/README.md](keycloak/README.md#qué-rol-para-quién)
dice qué permite cada uno.

### Si algo falla

- **401 con un token válido**: el issuer del token tiene que ser exactamente `OIDC_ISSUER` (mismo host y
  puerto con los que entra el frontend a Keycloak).
- **403**: el usuario no tiene un rol con permiso para esa acción (ver la tabla de roles).
- **Error de CORS en el navegador**: agregar la URL del frontend a `CORS_ORIGENES`.
- **El puerto 8080 está ocupado** (por ejemplo, por Andamio): usar `--port 8090` y poner
  `VITE_API_BASE_URL=http://localhost:8090` en el frontend.

## Arquitectura

El proyecto es hexagonal, como el eject Java:

| Paquete | Qué tiene | Puede usar |
|---|---|---|
| `app/dominio` | Reglas de los campos, workflow, archivos, errores del negocio | Nada más (sin frameworks) |
| `app/aplicacion` | Casos de uso (`<tabla>_servicio*.py`) y puertos (`puertos.py`) | El dominio |
| `app/adaptadores/*` | Web (FastAPI), persistencia (SQLAlchemy), archivos, hooks, correo | Dominio y puertos; nunca otro adaptador |
| `app/configuracion` | Conecta los puertos con los adaptadores | Todo |

`tests/test_arquitectura.py` (`ArquitecturaTest`) verifica esas reglas sobre los imports: si falla, se
corrige el código, no la prueba. `tests/test_<tabla>_servicio.py` prueba los casos de uso con los puertos
simulados (`tests/falsos.py`) y `tests/test_<tabla>.py`, el contrato HTTP.

Para traer cambios hechos en Andamio: exportar de nuevo y correr `sh andamio-actualizar.sh <export.zip>`.
