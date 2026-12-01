# Customer API

API REST para registrar y consultar clientes de una plataforma financiera. Implementa la creación de
clientes, el listado con filtro por estado, la consulta por identificador, la actualización de estado y un
endpoint de salud.

Funcionalidades implementadas:

- `GET /health` para comprobar que el servicio está en marcha.
- `POST /customers` para crear clientes (siempre con estado inicial `PENDING`).
- `GET /customers` para listar clientes, con filtro opcional `?status=`.
- `GET /customers/{customer_id}` para consultar un cliente por su UUID.
- `PATCH /customers/{customer_id}/status` para actualizar el estado.

## Stack

- Python 3.12
- FastAPI
- Pydantic v2
- SQLAlchemy 2.x (API estilo 2.0)
- SQLite
- Pytest
- Ruff

Las versiones exactas están fijadas en `requirements.txt` y `requirements-dev.txt`.

## Requisitos previos

- Python 3.12
- Git

`requirements.txt` contiene las dependencias de ejecución. `requirements-dev.txt` incluye las anteriores
y añade las herramientas de pruebas y lint (Pytest, httpx2 y Ruff).

## Instalación desde cero

Clona el repositorio y entra en el directorio:

```bash
git clone https://github.com/BlackHammer07/liqu1d-customer-api.git
cd liqu1d-customer-api
```

Crea y activa un entorno virtual. En PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Si PowerShell bloquea `Activate.ps1`, habilítalo solo para la sesión actual con
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`.

En bash (Linux/macOS):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

En Git Bash (Windows) se usa `py -3.12 -m venv .venv` y `source .venv/Scripts/activate`.

Copiar `.env.example` a `.env` es opcional: los valores por defecto funcionan sin `.env`.

PowerShell:

```powershell
Copy-Item .env.example .env
```

bash:

```bash
cp .env.example .env
```

## Configuración

| Variable | Valor por defecto | Uso |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./customers.db` | Conexión a la base de datos SQLite. |
| `CORS_ORIGINS` | `http://localhost:5173` | Orígenes permitidos por CORS, separados por comas. |

La base de datos `customers.db` se crea en el directorio desde el que ejecutas `alembic upgrade head` (la
raíz del repositorio si sigues estas instrucciones). El esquema lo gestiona Alembic y no se crea al arrancar
la API. Para reiniciar los datos, detén el servidor, borra el archivo `customers.db` y ejecuta
`alembic upgrade head`.

## Ejecución

Antes de arrancar la API por primera vez, crea el esquema aplicando las migraciones:

```bash
alembic upgrade head
```

Después, inicia el servidor:

```bash
uvicorn app.main:app --reload
```

La API queda disponible en http://localhost:8000, la documentación Swagger en
http://localhost:8000/docs y ReDoc en http://localhost:8000/redoc.

Si el puerto 8000 está ocupado, puedes usar otro:

```bash
uvicorn app.main:app --reload --port 8010
```

Los ejemplos de bash usan la variable `BASE_URL` para facilitar el cambio de puerto; los de PowerShell usan
`$BaseUrl` con el mismo propósito:

```bash
BASE_URL=http://localhost:8000
```

Si un frontend se sirve desde otro origen, ese origen debe incluirse en `CORS_ORIGINS` (separado por comas).

## Migraciones

El esquema se gestiona con Alembic y se aplica sobre la base de datos indicada por `DATABASE_URL`. La API no
crea ni migra tablas al arrancar, y nunca borra datos de forma automática.

### Uso normal

```bash
alembic upgrade head   # aplica las migraciones pendientes
alembic current        # muestra la revisión aplicada
alembic check          # comprueba que no hay diferencias pendientes con el modelo
```

### Operaciones destructivas

`alembic downgrade -1` y `alembic downgrade base` revierten migraciones y **borran la tabla `customers` y
sus datos**. Úsalas solo con bases de datos desechables. Para reiniciar una base de datos de desarrollo,
detén el servidor, borra `customers.db` y ejecuta `alembic upgrade head`.

### Adoptar una base de datos creada con `create_all`

Si tienes una base de datos heredada creada por versiones anteriores que usaban `create_all`, adóptala sin
perder datos:

1. Haz una copia de seguridad del archivo de base de datos y consérvala.
2. Comprueba la compatibilidad del esquema antes de marcar la versión. Desde la raíz del repositorio:

   ```bash
   python -c "import app.customers.models; from alembic.autogenerate import compare_metadata; from alembic.migration import MigrationContext; from sqlalchemy import create_engine; from app.config import get_settings; from app.database import Base; c = create_engine(get_settings().database_url, hide_parameters=True).connect(); print(compare_metadata(MigrationContext.configure(c), Base.metadata))"
   ```

   Debe mostrar `[]`. Esta comparación revisa tablas, columnas, tipos, nulabilidad y la restricción UNIQUE, pero
   **no compara las restricciones CHECK**: no es una garantía completa. Revisa también el DDL de la tabla:

   ```bash
   python -c "from sqlalchemy import create_engine, text; from app.config import get_settings; c = create_engine(get_settings().database_url, hide_parameters=True).connect(); print(c.execute(text('SELECT sql FROM sqlite_master WHERE name = :n'), {'n': 'customers'}).scalar())"
   ```

   Debe incluir `CONSTRAINT uq_customers_email UNIQUE (email)` y
   `CONSTRAINT customer_status CHECK (status IN ('ACTIVE', 'PENDING', 'BLOCKED'))`. Si alguna de las dos
   comprobaciones no coincide, no continúes.
3. Registra la revisión sin modificar el esquema: `alembic stamp 0001`.
4. Ejecuta `alembic check`; debe indicar que no hay nuevas operaciones. Si detecta diferencias, restaura la
   copia de seguridad. `alembic check` tiene la misma limitación que el paso 2: no valida las restricciones
   CHECK.

`alembic upgrade head` sobre esa base de datos falla porque la tabla ya existe, y no altera los datos.

## Docker

Construir y arrancar el contenedor:

```bash
docker compose up -d --build
```

El puerto del host es configurable. En bash:

```bash
API_PORT=8010 docker compose up -d --build
```

En PowerShell:

```powershell
$env:API_PORT='8010'
docker compose up -d --build
```

Consultar estado y logs:

```bash
docker compose ps
docker compose logs api
```

Las migraciones se aplican al arrancar el contenedor, antes de uvicorn. Si la migración falla, la API no
arranca. Los datos viven en el volumen `customer-data` y sobreviven a `docker compose down` y a un nuevo
`docker compose up`.

Sin Compose:

```bash
docker build -t customer-api .
docker run -d -p 8000:8000 -v customer-data:/data customer-api
```

Sin el volumen montado en `/data`, los datos se pierden al eliminar el contenedor.

Compose antepone el nombre del proyecto a los volúmenes: con el nombre por defecto (el del directorio), el volumen
real es `<directorio>_customer-data`, por ejemplo `liqu1d-customer-api_customer-data` si clonaste el repositorio
con su nombre por defecto; puedes comprobarlo con `docker volume ls`. Por eso,
`docker run -v customer-data:/data` usa un volumen **independiente** y no comparte los datos con el de Compose.
Para reutilizar los datos de Compose sin Compose, indica el nombre real del volumen en `-v`.

La imagen base `python:3.12-slim` es una etiqueta mutable. Para recibir actualizaciones de seguridad hay que
reconstruir con una base actualizada:

```bash
docker compose build --pull
```

**Operación destructiva:** `docker compose down -v` elimina el volumen `customer-data` y, con él, todos los
datos. Úsalo solo si quieres borrarlos.

## Integración con customer-dashboard

El dashboard de clientes ([`customer-dashboard`](https://github.com/BlackHammer07/liqu1d-customer-dashboard)) consume esta API con `GET /customers` y `GET /customers/{customer_id}`.

- `PUBLIC_API_BASE_URL=http://localhost:8000` apunta el dashboard a esta API.
- El origen del dashboard debe estar en `CORS_ORIGINS` (por defecto `http://localhost:5173`; ver "Configuración").
- Si cambias el puerto de cualquiera de los dos servicios, ajusta `PUBLIC_API_BASE_URL` y `CORS_ORIGINS` en consecuencia.

## Endpoints

| Método | Ruta | Descripción | Respuestas |
|---|---|---|---|
| `GET` | `/health` | Comprueba el estado del servicio. | `200` |
| `POST` | `/customers` | Crea un cliente. El estado inicial es `PENDING`. | `201` + `Location`, `409`, `422` |
| `GET` | `/customers` | Lista clientes; admite `?status=ACTIVE\|PENDING\|BLOCKED`. | `200`, `422` |
| `GET` | `/customers/{customer_id}` | Obtiene un cliente por UUID. | `200`, `404`, `422` |
| `PATCH` | `/customers/{customer_id}/status` | Actualiza el estado de un cliente. | `200`, `404`, `422` |

### Modelo `Customer`

```json
{
  "id": "3f8e2b8a-1c2d-4e5f-9a0b-123456789abc",
  "name": "Juan Pérez",
  "email": "juan@example.com",
  "status": "PENDING",
  "created_at": "2026-11-30T18:25:43.511000Z"
}
```

Estados permitidos: `ACTIVE`, `PENDING` y `BLOCKED` (distingue mayúsculas). Las fechas se devuelven en
ISO-8601 UTC con sufijo `Z` y el `id` es un UUID v4 en formato string.

### Formato de errores

Los errores de dominio y del servidor (`404`, `409`, `500`) tienen la forma:

```json
{ "detail": "Customer not found", "code": "CUSTOMER_NOT_FOUND" }
```

| Código HTTP | `code` | `detail` |
|---|---|---|
| `404` | `CUSTOMER_NOT_FOUND` | `Customer not found` |
| `409` | `EMAIL_ALREADY_EXISTS` | `A customer with this email already exists` |
| `500` | `INTERNAL_ERROR` | `Internal server error` |

Los errores de validación (`422`) usan el formato estándar de FastAPI:

```json
{ "detail": [ { "loc": ["body", "email"], "msg": "...", "type": "..." } ] }
```

## Ejemplos de uso

### bash (curl)

```bash
BASE_URL=http://localhost:8000

# Health
curl -s "$BASE_URL/health"

# Crear un cliente (201 y header Location)
curl -s -i -X POST "$BASE_URL/customers" \
  -H "Content-Type: application/json" \
  -d '{"name":"Juan Perez","email":"juan.perez@example.com"}'

# Email duplicado (409)
curl -s -i -X POST "$BASE_URL/customers" \
  -H "Content-Type: application/json" \
  -d '{"name":"Otro Juan","email":" Juan.Perez@EXAMPLE.COM "}'

# Listar todos los clientes
curl -s "$BASE_URL/customers"

# Filtrar por estado
curl -s "$BASE_URL/customers?status=PENDING"

# Estado no permitido en el filtro (422)
curl -s -i "$BASE_URL/customers?status=FOO"

# Obtener un cliente por id (sustituye <id devuelto> por el `id` de la respuesta del POST que creó el cliente)
CUSTOMER_ID=<id devuelto>
curl -s "$BASE_URL/customers/$CUSTOMER_ID"

# Cliente inexistente (404)
curl -s -i "$BASE_URL/customers/00000000-0000-4000-8000-000000000000"

# Actualizar el estado a ACTIVE (200)
curl -s -i -X PATCH "$BASE_URL/customers/$CUSTOMER_ID/status" \
  -H "Content-Type: application/json" \
  -d '{"status":"ACTIVE"}'

# Estado no permitido en el body (422)
curl -s -i -X PATCH "$BASE_URL/customers/$CUSTOMER_ID/status" \
  -H "Content-Type: application/json" \
  -d '{"status":"FOO"}'
```

Respuestas obtenidas al ejecutar los comandos:

```text
# GET /health
{"status":"ok"}

# POST /customers (201)
HTTP/1.1 201 Created
location: /customers/d74f5041-2a52-4933-981b-aa4b30d2f15b
content-type: application/json

{"id":"d74f5041-2a52-4933-981b-aa4b30d2f15b","name":"Juan Perez","email":"juan.perez@example.com","status":"PENDING","created_at":"2026-12-01T03:21:02.164466Z"}

# POST /customers duplicado (409)
HTTP/1.1 409 Conflict
{"detail":"A customer with this email already exists","code":"EMAIL_ALREADY_EXISTS"}

# GET /customers (200)
[{"id":"d74f5041-2a52-4933-981b-aa4b30d2f15b","name":"Juan Perez","email":"juan.perez@example.com","status":"PENDING","created_at":"2026-12-01T03:21:02.164466Z"}]

# GET /customers?status=PENDING (200)
[{"id":"d74f5041-2a52-4933-981b-aa4b30d2f15b","name":"Juan Perez","email":"juan.perez@example.com","status":"PENDING","created_at":"2026-12-01T03:21:02.164466Z"}]

# GET /customers?status=FOO (422)
HTTP/1.1 422 Unprocessable Entity
{"detail":[{"type":"enum","loc":["query","status"],"msg":"Input should be 'ACTIVE', 'PENDING' or 'BLOCKED'","input":"FOO","ctx":{"expected":"'ACTIVE', 'PENDING' or 'BLOCKED'"}}]}

# GET /customers/{id} (200)
{"id":"d74f5041-2a52-4933-981b-aa4b30d2f15b","name":"Juan Perez","email":"juan.perez@example.com","status":"PENDING","created_at":"2026-12-01T03:21:02.164466Z"}

# GET /customers/{id inexistente} (404)
HTTP/1.1 404 Not Found
{"detail":"Customer not found","code":"CUSTOMER_NOT_FOUND"}

# PATCH /customers/{id}/status (200)
HTTP/1.1 200 OK
{"id":"d74f5041-2a52-4933-981b-aa4b30d2f15b","name":"Juan Perez","email":"juan.perez@example.com","status":"ACTIVE","created_at":"2026-12-01T03:21:02.164466Z"}

# PATCH /customers/{id}/status con status FOO (422)
HTTP/1.1 422 Unprocessable Entity
{"detail":[{"type":"enum","loc":["body","status"],"msg":"Input should be 'ACTIVE', 'PENDING' or 'BLOCKED'","input":"FOO","ctx":{"expected":"'ACTIVE', 'PENDING' or 'BLOCKED'"}}]}
```

### PowerShell

```powershell
$BaseUrl = "http://localhost:8000"

# Health
Invoke-RestMethod -Uri "$BaseUrl/health" -Method Get

# Crear un cliente
$NewCustomer = @{
    name  = "Ana López"
    email = "ana.lopez@example.com"
} | ConvertTo-Json
$Customer = Invoke-RestMethod -Uri "$BaseUrl/customers" -Method Post `
    -ContentType "application/json; charset=utf-8" -Body $NewCustomer
$Customer
$CustomerId = $Customer.id

# Listar todos los clientes
Invoke-RestMethod -Uri "$BaseUrl/customers" -Method Get

# Filtrar por estado
Invoke-RestMethod -Uri "$BaseUrl/customers?status=PENDING" -Method Get

# Obtener un cliente por id
Invoke-RestMethod -Uri "$BaseUrl/customers/$CustomerId" -Method Get

# Actualizar el estado a ACTIVE
$NewStatus = @{
    status = "ACTIVE"
} | ConvertTo-Json
Invoke-RestMethod -Uri "$BaseUrl/customers/$CustomerId/status" -Method Patch `
    -ContentType "application/json; charset=utf-8" -Body $NewStatus
```

Respuestas obtenidas (Invoke-RestMethod devuelve objetos de PowerShell; para verlas en JSON, como abajo,
añade `| ConvertTo-Json -Depth 5` al comando):

```text
# GET /health
{"status":"ok"}

# POST /customers (201)
{"id":"d0637754-d0c6-459e-925e-531ec8d4f290","name":"Ana López","email":"ana.lopez@example.com","status":"PENDING","created_at":"2026-12-01T03:21:09.88503Z"}

# GET /customers (200, abreviado)
[
  {"id":"d0637754-d0c6-459e-925e-531ec8d4f290","name":"Ana López","email":"ana.lopez@example.com","status":"PENDING","created_at":"2026-12-01T03:21:09.88503Z"},
  {"id":"d74f5041-2a52-4933-981b-aa4b30d2f15b","name":"Juan Perez","email":"juan.perez@example.com","status":"ACTIVE","created_at":"2026-12-01T03:21:02.164466Z"}
]

# GET /customers?status=PENDING (200)
[{"id":"d0637754-d0c6-459e-925e-531ec8d4f290","name":"Ana López","email":"ana.lopez@example.com","status":"PENDING","created_at":"2026-12-01T03:21:09.88503Z"}]

# GET /customers/{id} (200)
{"id":"d0637754-d0c6-459e-925e-531ec8d4f290","name":"Ana López","email":"ana.lopez@example.com","status":"PENDING","created_at":"2026-12-01T03:21:09.88503Z"}

# PATCH /customers/{id}/status (200)
{"id":"d0637754-d0c6-459e-925e-531ec8d4f290","name":"Ana López","email":"ana.lopez@example.com","status":"ACTIVE","created_at":"2026-12-01T03:21:09.88503Z"}
```

### Codificación

La API recibe y devuelve JSON en UTF-8; los bodies deben enviarse en UTF-8 (si no, FastAPI puede responder
`400`). En Git Bash, los argumentos no ASCII pasados a `curl` pueden convertirse según la configuración
regional; si el nombre contiene acentos, envía el body desde un archivo UTF-8 o usa una terminal UTF-8. En
Windows PowerShell 5.1 los acentos pueden verse mal en la consola (o enviarse de forma incorrecta); se
recomienda PowerShell 7+ o comprobar el resultado en `/docs`.

## Pruebas y calidad

Ejecuta las pruebas:

```bash
pytest -q
```

Las pruebas cubren schemas, el modelo y sus restricciones de base de datos (UNIQUE y CHECK), repository,
service, errores, la API HTTP completa y las migraciones de Alembic. Usan SQLite en memoria o bases
temporales y no tocan `customers.db`.

Lint y formato:

```bash
ruff check .
ruff format --check .
```

## Arquitectura

Capas: `router` → `service` → `repository` → ORM. `dependencies.py` es el punto de composición que crea un
repository y un service por petición sobre la sesión de base de datos.

```text
alembic.ini              # configuración de Alembic
alembic/
├── env.py               # configuración de la conexión y target_metadata
├── script.py.mako
└── versions/
    └── 0001_create_customers.py

Dockerfile               # imagen de la API
docker-compose.yml       # servicio api y volumen de datos
.dockerignore

app/
├── __init__.py
├── main.py              # create_app(), CORS, handlers y routers
├── config.py            # Settings y get_settings()
├── database.py          # Base, engine, SessionLocal y get_db()
├── errors.py            # DomainError, ErrorResponse y handlers globales
├── health.py            # GET /health
└── customers/
    ├── __init__.py
    ├── models.py        # CustomerStatus y modelo ORM Customer
    ├── schemas.py       # CustomerCreate, CustomerStatusUpdate y CustomerRead
    ├── exceptions.py    # CustomerNotFoundError y EmailAlreadyExistsError
    ├── repository.py    # acceso a datos y transacciones
    ├── service.py       # reglas de negocio
    ├── dependencies.py  # composición por petición
    └── router.py        # endpoints /customers

tests/
├── conftest.py
├── test_config.py
├── test_health.py
├── test_customer_schemas.py
├── test_customer_models.py
├── test_customer_repository.py
├── test_customer_service.py
├── test_errors.py
├── test_customers.py
└── test_migrations.py
```

## Decisiones técnicas

- `id` es un UUID v4 en string, generado por el servidor.
- El email se normaliza (`strip` + minúsculas) y es único sin distinguir mayúsculas.
- Email duplicado → `409`; cliente inexistente → `404`; errores de validación → `422`.
- El estado inicial es `PENDING` y no hay reglas de transición entre estados.
- El listado se ordena por `created_at` descendente y, en empate, por `id` ascendente.
- `POST` y `PATCH` rechazan campos adicionales (`extra="forbid"`).
- `created_at` se genera en UTC y se serializa con sufijo `Z`.
- La unicidad del email se protege en tres niveles: pre-chequeo en el service, restricción UNIQUE en la
  base de datos e identificación explícita de la violación UNIQUE de `email` en SQLite.
- La base de datos aplica una restricción CHECK para los estados permitidos.
- El esquema se gestiona con Alembic (`alembic upgrade head`); la API no migra al arrancar y no borra datos
  automáticamente.
- La imagen Docker usa solo dependencias de runtime, ejecuta la API con un usuario sin privilegios, aplica
  las migraciones antes de uvicorn, persiste SQLite en un volumen y comprueba `/health` con un healthcheck
  basado en la stdlib.
- Los errores 500 son genéricos y no exponen detalles internos; los handlers no registran el mensaje de la
  excepción y SQLAlchemy oculta los parámetros SQL con `hide_parameters=True`.

## Limitaciones conocidas

- Sin autenticación ni autorización.
- Sin paginación: el listado devuelve todos los clientes.
- La identificación de la violación UNIQUE del email es específica de SQLite; usar otro motor exige
  adaptarla.
- El esquema no se crea automáticamente: hay que ejecutar `alembic upgrade head` antes de arrancar la API.
- No hay reglas de transición entre estados: cualquier estado válido puede pasar a cualquier otro.
- `EmailStr` acepta direcciones con nombre visible (`Nombre <email>`) y guarda solo la dirección.
- Logs: los handlers registran solo el tipo de excepción, el método y la ruta, y SQLAlchemy oculta los
  parámetros SQL. Aun así, el servidor (uvicorn) registra la traza completa de las excepciones no
  controladas, que puede incluir su mensaje; los logs deben tratarse como información sensible.
