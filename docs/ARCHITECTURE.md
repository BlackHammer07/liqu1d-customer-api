# ARCHITECTURE — Customer API

## 1. Stack

| Componente | Elección | Nota |
|---|---|---|
| Lenguaje | Python 3.12 | |
| Framework | FastAPI | Endpoints síncronos (`def`); FastAPI los ejecuta en un threadpool |
| Validación | Pydantic v2 + `email-validator` | |
| Configuración | `pydantic-settings` | |
| ORM | SQLAlchemy 2.x (API estilo 2.0) | Estilo tipado (`Mapped[...]`, `select()`) |
| Base de datos | SQLite | `DATABASE_URL`, por defecto `sqlite:///./customers.db` |
| Tests | Pytest + `fastapi.testclient.TestClient` (requiere `httpx2`) | |
| Lint y formato | Ruff | |
| Migraciones | Alembic | P1 |
| Contenedores | Docker + Docker Compose | P1 |
| Tipado estático | mypy | P2 |
| CI | GitHub Actions | P2 |

**Dependencias:**
- `requirements.txt` (runtime) y `requirements-dev.txt` (incluye `-r requirements.txt` más las herramientas de desarrollo), con versiones exactas (`==`).
- `pyproject.toml` solo contiene la configuración de herramientas (ruff, pytest y, en P2, mypy).

## 2. Estructura

```
customer-api/
├── AGENTS.md
├── README.md
├── docs/
│   ├── SPEC.md
│   ├── ARCHITECTURE.md
│   └── TASKS.md
├── app/
│   ├── __init__.py
│   ├── main.py              # create_app(), lifespan, CORS, handlers, routers; expone `app`
│   ├── config.py            # Settings (DATABASE_URL, CORS_ORIGINS) + get_settings()
│   ├── database.py          # Base, engine, SessionLocal, get_db()   (NO importa modelos)
│   ├── errors.py            # DomainError, ErrorResponse + register_exception_handlers(app)
│   ├── health.py            # router GET /health
│   └── customers/
│       ├── __init__.py
│       ├── models.py        # CustomerStatus(StrEnum), Customer (ORM)
│       ├── schemas.py       # CustomerCreate, CustomerStatusUpdate, CustomerRead
│       ├── exceptions.py    # CustomerNotFoundError, EmailAlreadyExistsError
│       ├── repository.py    # CustomerRepository
│       ├── service.py       # CustomerService
│       ├── dependencies.py  # get_customer_service(): construye repository + service por petición
│       └── router.py        # endpoints /customers
├── tests/
│   ├── conftest.py                # BD en memoria, override de get_db, client
│   ├── test_config.py
│   ├── test_health.py
│   ├── test_errors.py
│   ├── test_customer_schemas.py
│   ├── test_customer_models.py
│   ├── test_customer_repository.py
│   ├── test_customer_service.py
│   └── test_customers.py          # pruebas de API (HTTP)
├── requirements.txt
├── requirements-dev.txt
├── pyproject.toml
├── .env.example
├── .gitignore
└── .gitattributes
# P1 (BE-08): alembic.ini, alembic/env.py, alembic/script.py.mako, alembic/versions/0001_create_customers.py,
#             tests/test_migrations.py
# P1 (BE-09): Dockerfile, docker-compose.yml, .dockerignore
# P2: .github/workflows/ci.yml
```

## 3. Capas y dependencias permitidas

```
HTTP → router.py → service.py → repository.py → models.py (ORM) → SQLite
          │             │
       schemas.py   exceptions.py → errors.DomainError → handlers (errors.py)

dependencies.py (composición por petición): get_db() → CustomerRepository(session) → CustomerService → router
```

| Módulo | Responsabilidad | Puede importar | No puede importar |
|---|---|---|---|
| `router.py` | HTTP: parámetros, status codes, headers y `response_model`; delega en el service | `service` (tipo `CustomerService`), `schemas`, `dependencies`, `errors.ErrorResponse`, `models.CustomerStatus` (solo el enum, para validar el filtro `?status=`) | `repository`, `database`, el modelo ORM `Customer`, `sqlalchemy` (incluida `Session`) |
| `dependencies.py` | Composición: crea `CustomerRepository(session)` y `CustomerService` por petición | `fastapi.Depends`, `sqlalchemy.orm.Session`, `database.get_db`, `repository`, `service` | `router`, `models` |
| `service.py` | Reglas de negocio (R-BUS-*, R-DB-1); lanza excepciones de dominio | `repository`, `models`, `exceptions`, `schemas` | `fastapi` |
| `repository.py` | Acceso a datos, transacción por operación (commit, refresh y rollback) | `models`, `sqlalchemy` | `fastapi`, `schemas`, `exceptions` |
| `models.py` | Mapeo ORM y enum de dominio | `database.Base`, `sqlalchemy` | resto de la app |
| `schemas.py` | Contratos de entrada y salida, normalización | `models.CustomerStatus`, `pydantic` | `sqlalchemy`, `fastapi` |
| `errors.py` | Excepción base, modelo `ErrorResponse` y handlers globales | `fastapi`, `pydantic` | módulos de feature |

## 4. Diseño por módulo

### `config.py`
- `Settings(BaseSettings)` con:
  - `database_url: str = "sqlite:///./customers.db"`;
  - `cors_origins: str = "http://localhost:5173"`, separada por comas;
  - la propiedad `cors_origin_list: list[str]`.
- Lee `.env` si existe.
- `get_settings()` se cachea con `functools.lru_cache`.

### `database.py`
- `class Base(DeclarativeBase)`.
- `engine = create_engine(settings.database_url, connect_args={"check_same_thread": False}, hide_parameters=True)`. El `connect_args` solo se aplica si la URL empieza por `sqlite`. `hide_parameters=True` evita que los errores de SQLAlchemy incluyan parámetros SQL (p. ej., emails) en sus mensajes y en los logs (R-ERR-1).
- `SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)`.
- `get_db() -> Iterator[Session]` es un generador que cierra la sesión en `finally`.
- **No importa modelos**, para evitar importaciones circulares.

### Registro de modelos antes de `create_all` (obligatorio)
- `Base.metadata` solo conoce las tablas cuyos modelos ya se importaron.
- En `app/main.py`, el lifespan hace un import explícito `import app.customers.models  # noqa: F401  (registers tables)` (o lo importa al inicio del módulo) **antes** de `Base.metadata.create_all(bind=engine)`.
- `tests/conftest.py` importa `app.customers.models` antes de `create_all`.
- En P1, `alembic/env.py` importa `app.customers.models` y usa `target_metadata = Base.metadata`.
- **Desde BE-08**, la aplicación ya no ejecuta `create_all`: el esquema lo crea `alembic upgrade head`. `create_all` solo se mantiene en `tests/conftest.py`, para tener BD en memoria aisladas y rápidas. `tests/test_migrations.py` garantiza que la migración y el modelo coinciden.

### `customers/models.py`
- `class CustomerStatus(StrEnum)` con ACTIVE, PENDING y BLOCKED.
- Tabla `customers`:

  | Columna | Tipo SQLAlchemy | Restricciones |
  |---|---|---|
  | `id` | `Uuid` | PK, `default=uuid4` |
  | `name` | `String(100)` | NOT NULL |
  | `email` | `String(254)` | NOT NULL; `UniqueConstraint("email", name="uq_customers_email")` |
  | `status` | `Enum(CustomerStatus, native_enum=False, create_constraint=True, name="customer_status", length=16)` | NOT NULL, `default=CustomerStatus.PENDING`, CHECK en la BD |
  | `created_at` | `DateTime(timezone=True)` | NOT NULL, `default=lambda: datetime.now(UTC)` |

### Fechas UTC
- El valor siempre se genera en UTC: `datetime.now(UTC)`.
- SQLite no guarda la zona horaria y devuelve un `datetime` *naive*.
- `CustomerRead` define un `field_validator("created_at")`:
  - si es naive, le asigna `tzinfo=UTC`;
  - si ya trae zona, lo convierte con `.astimezone(UTC)`.
- Pydantic v2 serializa un `datetime` UTC con sufijo `Z`.
- Este es el **único** punto de normalización. Sin `TypeDecorator`.

### `customers/schemas.py`
- `CustomerCreate`:
  - `model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)`;
  - `name: str = Field(min_length=1, max_length=100)`;
  - `email: EmailStr`, con un validador que lo pasa a minúsculas y comprueba la longitud máxima de 254.
- `CustomerStatusUpdate`: `extra="forbid"`; `status: CustomerStatus`.
- `CustomerRead`: `from_attributes=True`; campos `id: UUID`, `name`, `email`, `status`, `created_at: datetime` (más el validador UTC).
- `HealthResponse` vive en `health.py`.

### `errors.py`
- `class DomainError(Exception)` con los atributos de clase `status_code: int`, `code: str` y `detail: str`.
- `register_exception_handlers(app)` registra dos handlers:
  - `DomainError` → `JSONResponse(status_code, {"detail", "code"})`;
  - `Exception` → `logger.error("Unhandled %s on %s %s", <tipo>, <método>, <ruta>)` y luego 500 `{"detail": "Internal server error", "code": "INTERNAL_ERROR"}`. Se usa `logger.error` sin `exc_info` (no `logger.exception`) para no registrar el mensaje de la excepción, que podría contener PII.
  - Riesgo residual conocido: Starlette vuelve a lanzar la excepción tras el handler de 500 y el servidor (uvicorn) registra la traza completa. La principal fuente de PII en esas trazas, los parámetros SQL, queda cubierta por `hide_parameters=True`.
- Los 422 se dejan con el handler por defecto de FastAPI.
- `class ErrorResponse(BaseModel)` con `detail: str` y `code: str`. Solo documenta en OpenAPI las respuestas 404/409 del contrato.

### `customers/exceptions.py`
- `CustomerNotFoundError(DomainError)`: 404 `CUSTOMER_NOT_FOUND`.
- `EmailAlreadyExistsError(DomainError)`: 409 `EMAIL_ALREADY_EXISTS`.

### `customers/repository.py`
`CustomerRepository(session: Session)` con estos métodos:

| Método | Comportamiento |
|---|---|
| `add(customer: Customer) -> Customer` | `add` → `commit` → `refresh`. Ante **cualquier** excepción en el commit: `rollback()` y relanzar |
| `get_by_id(customer_id: UUID) -> Customer \| None` | |
| `get_by_email(email: str) -> Customer \| None` | |
| `list_customers(status: CustomerStatus \| None = None) -> list[Customer]` | Ordena por `created_at DESC, id ASC` |
| `update_status(customer: Customer, status: CustomerStatus) -> Customer` | `commit`/`refresh`, con `rollback` ante una excepción |

Función de módulo `is_email_unique_violation(error: IntegrityError) -> bool`: devuelve `True` solo si `str(error.orig) == "UNIQUE constraint failed: customers.email"` (constante `EMAIL_UNIQUE_VIOLATION`). Específica de SQLite; distingue el PK duplicado (`customers.id`), CHECK y NOT NULL. Migrar a otro motor exige adaptar esta función.

### `customers/service.py`
`CustomerService(repository: CustomerRepository)` con estos métodos:

**`create(data: CustomerCreate) -> Customer`**
1. Si `get_by_email` encuentra el email → `EmailAlreadyExistsError`.
2. Crea `Customer(name, email, status=PENDING)` y llama a `repository.add`.
3. Si ocurre `IntegrityError` (el repository ya hizo rollback): si `is_email_unique_violation(exc)` → `EmailAlreadyExistsError` (encadenado con `from exc`); en otro caso → `raise` (termina en 500).

**`get(customer_id) -> Customer`**
- `CustomerNotFoundError` si no existe.

**`list_customers(status) -> list[Customer]`**

**`update_status(customer_id, data: CustomerStatusUpdate) -> Customer`**
- `CustomerNotFoundError` si no existe.

### `customers/dependencies.py`
- `get_customer_service(db: Annotated[Session, Depends(get_db)]) -> CustomerService` devuelve `CustomerService(CustomerRepository(db))`: un repository y un service nuevos por petición, sobre la sesión de `get_db`.
- Es el único punto donde se ensamblan las capas, y lo que se sobrescribe en los tests a través de `get_db`.

### `customers/router.py`
- `router = APIRouter(prefix="/customers", tags=["customers"])`. Las rutas usan `""` y `"/{customer_id}"`, para que `/customers` funcione sin redirección por la barra final.
- El service se recibe con `ServiceDep = Annotated[CustomerService, Depends(get_customer_service)]`, importando `get_customer_service` de `dependencies.py`.
- `POST ""`: `status_code=201`, `response_model=CustomerRead`; fija `response.headers["Location"] = f"/customers/{customer.id}"`.
- `GET ""`: `status: CustomerStatus | None = Query(default=None)`, `response_model=list[CustomerRead]`.
- `GET "/{customer_id}"`: `customer_id: UUID`.
- `PATCH "/{customer_id}/status"`.
- Documentación OpenAPI con `responses={404: ..., 409: ...}` usando el modelo `ErrorResponse(detail: str, code: str)` de `app/errors.py`.

### `main.py`
- `create_app() -> FastAPI`:
  - title y version;
  - lifespan: importaba los modelos y ejecutaba `create_all` hasta P0; se elimina en BE-08 (no hay migración automática al arrancar);
  - `CORSMiddleware(allow_origins=settings.cors_origin_list, allow_methods=["GET","POST","PATCH"], allow_headers=["Content-Type"])`;
  - `register_exception_handlers`;
  - `include_router` de health y customers.
- A nivel de módulo: `app = create_app()`.

## 5. Estrategia de pruebas
- **Tests de API** (`TestClient`) como suite principal: cubren BE-AC-01…10 y 12, organizados por endpoint, con `pytest.mark.parametrize` para las variantes de 422.
- **Fixture de BD:**
  - `create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})`;
  - `Base.metadata.create_all` (tras importar los modelos) y `drop_all` al terminar, con una BD nueva por test;
  - `app.dependency_overrides[get_db]`.
- **El cliente de pruebas no ejecuta el lifespan,** para no tocar el archivo `customers.db`: se crea `TestClient(app)` sin el contexto `with`. Si el lifespan llegara a ejecutarse, debe usar el engine de la configuración, no el de test.
- **Tests del repository y del service para R-DB-1:** usan violaciones **reales** de SQLite (email duplicado, PK duplicado, CHECK, NOT NULL; las que no son de email, con SQL directo) y nunca mensajes de error fabricados. Para simular la carrera o un error ajeno al email, se aplica `monkeypatch` sobre los métodos del repository (`get_by_email`, `add`). En el test de un error ajeno al email con el email ya existente, `get_by_email` devuelve `None` solo en la primera llamada (el pre-chequeo), delega en el método real en las siguientes y se verifica que hubo exactamente una llamada. Así el test detecta cualquier consulta posterior al rollback.
- **BE-AC-10:** se registra una ruta que lanza `RuntimeError` en una app creada dentro del test y se usa `TestClient(app, raise_server_exceptions=False)`; de lo contrario, el cliente relanza la excepción en lugar de devolver el 500.
- **BE-AC-12:** se inserta con SQL directo (`text("INSERT ...")`) un status inválido y se verifica que lanza `IntegrityError`.
- No hay una cifra mínima de tests: el criterio es cubrir cada AC con prueba automatizada.

## 6. Configuración

| Variable | Default | Uso |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./customers.db` | Conexión a la BD |
| `CORS_ORIGINS` | `http://localhost:5173` | Orígenes permitidos, separados por comas |

`.env.example` documenta ambas variables. `.env` y `*.db` están en `.gitignore`.

## 7. Evolución P1 y P2
- **Alembic (BE-08):**
  - **Dependencia:** `alembic` con versión exacta en `requirements.txt` (runtime, la necesita BE-09).
  - **`alembic init alembic`:**
    - `alembic.ini` con `script_location = %(here)s/alembic` y sin URL;
    - `env.py` lee `DATABASE_URL` de `Settings`, importa los modelos y usa `render_as_batch=True` (SQLite);
    - el engine se crea con `NullPool` y `hide_parameters=True`;
    - `fileConfig(..., disable_existing_loggers=False)`;
    - nunca se imprime la URL ni las credenciales.
  - **Migración `0001_create_customers`:** `revision = "0001"`; misma tabla que el modelo, con PK `Uuid`, `uq_customers_email` y la CHECK `customer_status`. `downgrade` elimina la tabla.
  - **Arranque:** se elimina `create_all` del lifespan. `alembic upgrade head` es un paso explícito antes de uvicorn (en BE-09, `alembic upgrade head && uvicorn`).
  - **BD creadas con `create_all`:** se adoptan solo a mano:
    1. copia de seguridad, que se conserva;
    2. comprobar la compatibilidad con `compare_metadata` (`[]`);
    3. `alembic stamp 0001`, que solo registra la revisión, sin modificar ni validar el esquema;
    4. `alembic check`.
    Nunca se borran datos automáticamente.
  - **Pruebas (`tests/test_migrations.py`):** BD en `tmp_path`.
    - Tras `upgrade head`, `compare_metadata` devuelve `[]`.
    - La UNIQUE y la CHECK existen, con su nombre y contenido.
    - La BD rechaza con `IntegrityError` un email duplicado (R-DB-1) y un estado inválido insertados por SQL.
    - `downgrade base` y `upgrade head` funcionan.
- **Docker (BE-09):**
  - **Imagen:**
    - una sola etapa con `python:3.12-slim`, una etiqueta mutable: las actualizaciones de seguridad requieren reconstruir con `--pull`;
    - solo las dependencias de runtime (`requirements.txt`);
    - se copian `app/`, `alembic/` y `alembic.ini`;
    - usuario sin privilegios con UID fijo, propietario de `/data`;
    - `EXPOSE 8000`.
  - **`ENV DATABASE_URL=sqlite:////data/customers.db`** por defecto: la imagen funciona también sin Compose si se monta un volumen en `/data`.
  - **`HEALTHCHECK`** sobre `/health` con `urllib` de la stdlib, sin curl ni wget.
  - **`CMD`:** `sh -c "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"`. Si la migración falla, la API no arranca; la aplicación sigue sin migrar por sí misma (D12).
  - **`.dockerignore`:** excluye `.git`, `.venv`, cachés, `tests/`, `docs/`, `.env*` y los archivos SQLite (`*.db`, `*.db-wal`, `*.db-shm`, `*.db-journal`, `*.sqlite3`).
  - **`docker-compose.yml`** con un único servicio `api`:
    - puerto `${API_PORT:-8000}:8000` y `CORS_ORIGINS` con `http://localhost:5173` por defecto;
    - `DATABASE_URL` explícita;
    - volumen con nombre `customer-data:/data`;
    - `restart: unless-stopped`.
    - `docker compose down -v` es destructivo: borra el volumen.
- **P2:** mypy (`strict` razonable) y un workflow de CI con ruff y pytest (más mypy).
