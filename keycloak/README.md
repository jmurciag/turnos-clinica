# Realm de Keycloak de Turnos Clínica

La app inicia sesión con Keycloak (OpenID Connect). `realm.json` es una plantilla lista para importar
con todo lo que la app necesita:

- **Realm** `turnos-clinica`.
- **Roles de realm** (los de los permisos y el workflow de la app):

  | Rol | Para qué lo usa la app |
  |---|---|
  | `ANDAMIO_ADMIN` | Administrador: puede todo, haya o no reglas |

- **Cliente** `turnos-clinica-frontend`: público (sin secreto, el frontend corre en el navegador), con *Standard flow* y
  PKCE, que acepta `http://localhost:5173` como redirect URI y origen web.
- **Usuario** `admin` con el rol `ANDAMIO_ADMIN` y la clave temporal `cambiar-esta-clave`: Keycloak pide cambiarla en el
  primer login.
- **Tema de inicio de sesión** `turnos-clinica` (carpeta `themes/turnos-clinica`): la pantalla de usuario y contraseña con
  los colores, las tipografías y el monograma de la app, y los textos en español. Ver
  [Tema de inicio de sesión](#tema-de-inicio-de-sesión).
- **Usuarios de prueba**, uno por cada rol de la app, para entrar con ese rol y ver solo lo que ese rol
  puede ver y hacer (ver [Usuarios para entrar](#usuarios-para-entrar)).

Elegir una de las tres opciones.

## Opción 1: con el docker-compose del backend (desarrollo)

El `docker-compose.yml` de los backends generados (Java o Python) levanta Keycloak en el puerto 8180 y
**importa este archivo solo** la primera vez:

```bash
docker compose up -d keycloak
```

Sin el backend a mano, el mismo Keycloak con Docker, desde la carpeta que contiene `keycloak/`:

```bash
docker run --name keycloak-turnos-clinica -p 8180:8080 \
  -e KC_BOOTSTRAP_ADMIN_USERNAME=admin -e KC_BOOTSTRAP_ADMIN_PASSWORD=admin \
  -v "$PWD/keycloak/realm.json:/opt/keycloak/data/import/realm.json:ro" \
  -v "$PWD/keycloak/themes/turnos-clinica:/opt/keycloak/themes/turnos-clinica:ro" \
  quay.io/keycloak/keycloak:26.0 start-dev --import-realm
```

Listo: el realm queda en `http://localhost:8180/realms/turnos-clinica` y la consola en
`http://localhost:8180/admin` (usuario `admin`, clave `admin`).

## Opción 2: importar la plantilla en un Keycloak existente

1. Entrar a la consola de administración (`https://<keycloak>/admin`) con un administrador del realm
   `master`.
2. Abrir el selector de realms (arriba a la izquierda) y elegir **Create realm**.
3. En **Resource file**, hacer clic en **Browse...** y elegir `keycloak/realm.json`. El nombre `turnos-clinica` se completa
   solo (se puede cambiar, pero entonces hay que cambiar también el issuer en el backend y en el frontend).
4. Dejar **Enabled** prendido y hacer clic en **Create**.
5. Si el frontend no va a correr en `http://localhost:5173`: **Clients** → `turnos-clinica-frontend` → pestaña **Settings** → cambiar
   **Valid redirect URIs** (`https://<frontend>/*`) y **Web origins** (`https://<frontend>`) → **Save**.
6. **Users** → `admin` → **Credentials** → **Reset password**: poner una clave propia (o entrar con la
   temporal y cambiarla).

Por línea de comandos es lo mismo:

```bash
kcadm.sh config credentials --server https://<keycloak> --realm master --user <admin>
kcadm.sh create realms -f keycloak/realm.json
```

## Opción 3: crearlo a mano, sin importar nada

1. **Realm**: selector de realms → **Create realm** → **Realm name** `turnos-clinica` → **Create**.
2. **Roles**: menú **Realm roles** → **Create role**, uno por cada uno de estos (el nombre tiene que ser
   exactamente así):
   - `ANDAMIO_ADMIN`
3. **Cliente del frontend**: **Clients** → **Create client**.
   - *General settings*: **Client type** `OpenID Connect`, **Client ID** `turnos-clinica-frontend` → **Next**.
   - *Capability config*: **Client authentication** apagado (cliente público), **Standard flow** prendido,
     **Direct access grants** apagado → **Next**.
   - *Login settings*: **Valid redirect URIs** `http://localhost:5173/*`, **Valid post logout redirect URIs** `+`,
     **Web origins** `http://localhost:5173` → **Save**.
   - Opcional, recomendado: pestaña **Advanced** → **Proof Key for Code Exchange Code Challenge Method**
     `S256` → **Save**.
4. **Usuario administrador**: **Users** → **Add user** → **Username** `admin`, un email, nombre y apellido,
   **Email verified** prendido → **Create**.
   - Pestaña **Credentials** → **Set password** → una clave, con **Temporary** prendido para que el usuario la
     cambie al entrar → **Save**.
   - Pestaña **Role mapping** → **Assign role** → filtro **Filter by realm roles** → `ANDAMIO_ADMIN` →
     **Assign**.
5. **Más usuarios**: igual que el anterior, asignando los roles que correspondan según la tabla de abajo
   (los de prueba de [Usuarios para entrar](#usuarios-para-entrar), con **Temporary** apagado).

## Tema de inicio de sesión

`themes/turnos-clinica` es un tema de Keycloak que hereda del de Keycloak 26 (`keycloak.v2`) y solo cambia el
aspecto: fondo con el color de la app, el monograma y el nombre arriba del formulario, botones y
tipografías de su marca visual, y los textos en español en infinitivo. El realm ya lo trae elegido
(**Realm settings** → **Themes** → **Login theme** = `turnos-clinica`).

- **Con Docker** (el docker-compose del backend o el `docker run` de arriba): se monta solo.
- **En un Keycloak existente**: copiar la carpeta `keycloak/themes/turnos-clinica` a la carpeta `themes/` de la
  instalación de Keycloak (o a `/opt/keycloak/themes/` en el contenedor) y reiniciarlo. Sin el tema
  instalado, Keycloak muestra su pantalla por defecto: la app funciona igual.
- Para cambiar colores o el monograma: cambiar la marca visual en Andamio y volver a exportar.

## Usuarios para entrar

| Usuario | Clave | Rol |
|---|---|---|
| `admin` | `cambiar-esta-clave` (temporal: Keycloak pide cambiarla) | `ANDAMIO_ADMIN` |

Los usuarios de prueba son solo para desarrollo: el frontend generado muestra a cada uno solo las
entidades, botones y transiciones que su rol tiene permitidos.

## Qué rol para quién

| Rol | Para qué lo usa la app |
|---|---|
| `ANDAMIO_ADMIN` | Administrador: puede todo, haya o no reglas |

`ANDAMIO_ADMIN` siempre puede todo. Sin ningún otro rol, un usuario puede iniciar sesión pero la app le
responde 403 en lo que no tenga permitido (deny-by-default, igual que en Andamio).

## Cómo se conecta la app con este realm

| Dónde | Variable | Valor en local |
|---|---|---|
| Backend Java | `SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_ISSUERURI` | `http://localhost:8180/realms/turnos-clinica` |
| Backend Python | `OIDC_ISSUER` | `http://localhost:8180/realms/turnos-clinica` |
| Frontend | `VITE_OIDC_AUTHORITY` | `http://localhost:8180/realms/turnos-clinica` |
| Frontend | `VITE_OIDC_CLIENT_ID` | `turnos-clinica-frontend` |

El backend toma los roles del claim `realm_access.roles` del token, y el usuario de `preferred_username`
y `email`: Keycloak los incluye por defecto (client scopes `roles`, `profile` y `email`).

## Antes de ir a producción

- Keycloak con `start` (no `start-dev`), HTTPS y base de datos propia.
- Redirect URIs y web origins con la URL real del frontend (nada de `localhost`).
- Cambiar la clave del usuario `admin` o borrarlo, borrar los usuarios `prueba-*` y crear los usuarios reales.
