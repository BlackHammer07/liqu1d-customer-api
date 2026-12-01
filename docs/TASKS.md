# TASKS — Customer API

## Convenciones

- **Prioridades:**
  - **P0:** obligatorio. Solo depende de otras P0; con todas las P0 completas, el repo es entregable.
  - **P1:** valorado.
  - **P2:** opcional, de última prioridad.
- **Estado:** `[ ]` pendiente · `[x]` completada · `[-]` descartada para esta entrega (no implementada). Solo se marca en el commit aprobado por el responsable técnico.
- **Commit:** `type(scope): summary [TASK-ID]`, por ejemplo `feat(customers): add customer service [BE-05]`. Lo hace el ejecutor (o el responsable) **únicamente después de la aprobación explícita** del responsable.
- **Verificación estándar** (desde BE-01): `pytest -q` y `ruff check . && ruff format --check .`.

## Resumen

| Estado | ID | Prio | Tarea | Depende de | AC |
|---|---|---|---|---|---|
| [x] | BE-01 | P0 | Base del proyecto, configuración, BD, app y `/health` | — | 01, 14 |
| [x] | BE-02 | P0 | Modelo ORM y schemas Pydantic | BE-01 | 03, 05, 12 |
| [x] | BE-03 | P0 | Errores de dominio y handlers | BE-01 | 10 |
| [x] | BE-04 | P0 | Repository | BE-02 | 06, 07 |
| [x] | BE-05 | P0 | Service | BE-03, BE-04 | 04, 11 |
| [x] | BE-06 | P0 | Router `/customers` + pruebas de API | BE-05 | 02–10, 13 |
| [x] | BE-07 | P0 | README | BE-06 | 15 |
| [x] | BE-08 | P1 | Alembic | BE-06 | 16 |
| [x] | BE-09 | P1 | Docker | BE-06 | 17 |
| [-] | BE-10 | P2 | mypy (descartada para esta entrega) | BE-06 | 18 |
| [-] | BE-11 | P2 | CI (GitHub Actions) (descartada para esta entrega) | BE-06 | 19 |

## Detalle

### BE-01 · P0 · Base del proyecto
- **Entregables:**
  - `.gitignore` (Python, `.venv`, `.env`, `*.db`, cachés).
  - `.gitattributes` (`* text=auto eol=lf`).
  - `requirements.txt` con fastapi, uvicorn[standard], sqlalchemy, pydantic, pydantic-settings y email-validator.
  - `requirements-dev.txt` con `-r requirements.txt`, pytest, httpx2 y ruff. Versiones exactas en ambos.
  - `pyproject.toml` con la configuración de ruff y pytest.
  - `.env.example`.
  - `app/__init__.py`, `app/config.py`, `app/database.py`, `app/health.py`, `app/main.py`.
  - `tests/conftest.py`, `tests/test_health.py`.
  - `README.md` mínimo (título y cómo ejecutar).
- **Fuera de alcance:** modelos, errores de dominio, endpoints de customers, Alembic y Docker.
- **AC:**
  - BE-AC-01.
  - `uvicorn app.main:app` arranca.
  - `pytest` y ruff en verde.
  - La configuración de CORS sale de `CORS_ORIGINS`.

### BE-02 · P0 · Modelo y schemas
- **Entregables:** `app/customers/__init__.py`, `models.py`, `schemas.py`; registro de los modelos antes de `create_all` en `main.py` y `conftest.py`; tests de schemas y de la CHECK constraint.
- **Puntos clave:**
  - `Enum(..., native_enum=False, create_constraint=True, name="customer_status")`.
  - `UniqueConstraint` con el nombre `uq_customers_email`.
  - Validador UTC en `CustomerRead`.
  - `extra="forbid"`.
  - Normalización del email.
- **AC:** BE-AC-03 (a nivel de schema), BE-AC-05 (a nivel de schema), BE-AC-12.

### BE-03 · P0 · Errores
- **Entregables:**
  - `app/errors.py` con `DomainError` y `register_exception_handlers`.
  - `app/customers/exceptions.py`.
  - Registro de los handlers en `create_app`.
  - Test del 500 genérico (ruta temporal registrada solo dentro del test, con `TestClient(..., raise_server_exceptions=False)`).
- **AC:** BE-AC-10.

### BE-04 · P0 · Repository
- **Entregables:** `app/customers/repository.py` y sus tests directos sobre la sesión de test (orden, filtro y rollback ante un error).
- **AC:** se habilitan BE-AC-06 y BE-AC-07; el repository hace `rollback` y relanza ante una excepción en el commit.

### BE-05 · P0 · Service
- **Entregables:** `app/customers/service.py`; `tests/test_customer_service.py` solo para R-DB-1 (un `IntegrityError` que no es por email se relanza; uno por email se traduce a 409).
- **AC:** BE-AC-04 (lógica) y BE-AC-11.

### BE-06 · P0 · Router y pruebas de API
- **Entregables:**
  - `app/customers/dependencies.py` (`get_customer_service`), `app/customers/router.py` y su registro en `create_app`.
  - `ErrorResponse` para OpenAPI.
  - `tests/test_customers.py` con **todos** los escenarios BE-AC-02…09.
- **AC:**
  - BE-AC-02…10 y BE-AC-13.
  - `/docs` muestra los 5 endpoints con sus respuestas de error.

### BE-07 · P0 · README
- **Contenido:**
  - Descripción.
  - Stack.
  - Requisitos (Python 3.12).
  - Instalación (venv + `pip install -r requirements-dev.txt`), con comandos para PowerShell y bash.
  - Ejecución (`uvicorn app.main:app --reload`).
  - Tests y lint.
  - Variables de entorno.
  - Tabla de endpoints.
  - Ejemplos `curl` de cada endpoint, incluidos los casos 409, 404 y 422.
  - Decisiones técnicas (D1–D12, resumidas).
  - Límites conocidos (sin paginación ni autenticación).
  - Estructura del proyecto.
- **AC:** BE-AC-15.

### BE-08 · P1 · Alembic
- **Entregables:**
  - `alembic` fijado en `requirements.txt`; `alembic.ini` y `alembic/` (`env.py` usa `Settings` e importa los modelos; `render_as_batch=True`; `hide_parameters=True`).
  - Migración `0001_create_customers` con UNIQUE y CHECK.
  - Eliminación de `create_all` del lifespan; `conftest.py` sin cambios.
  - `tests/test_migrations.py`: coincidencia entre la migración y el modelo, restricciones y downgrade/upgrade.
  - README: migraciones de uso normal separadas de las operaciones destructivas, y procedimiento manual para BD creadas con `create_all`.
- **Verificación:** pytest + Ruff; BD temporal nueva (`upgrade`, `check`, esquema), `downgrade`/`upgrade`, la API sobre la BD migrada y la adopción de una BD heredada sin pérdida de datos. Después, el arquitecto adapta y ejecuta `int01-verify`.
- **AC:** BE-AC-16; la suite completa sigue en verde.

### BE-09 · P1 · Docker
- **Entregables:**
  - `Dockerfile` (`python:3.12-slim`, usuario sin privilegios, `DATABASE_URL` por defecto en `/data`, `HEALTHCHECK` con la stdlib, `alembic upgrade head && exec uvicorn`).
  - `docker-compose.yml` (servicio `api`, `${API_PORT:-8000}`, volumen con nombre `customer-data`).
  - `.dockerignore` (incluidos los auxiliares de SQLite: `*.db-wal`, `*.db-shm` y `*.db-journal`).
  - Sección en el README: construcción, ejecución con y sin Compose, persistencia, actualización de la imagen base y la operación destructiva `down -v`.
- **Verificación:** proyecto Compose único por ejecución y limpieza solo de lo propio; usuario no root; `healthy`; API en el 8010 (comprobando antes que está libre); persistencia tras `down`/`up` y `--force-recreate`; pytest + Ruff.
- **AC:** BE-AC-17.

### BE-10 · P2 · mypy
- **Entregables:** mypy en `requirements-dev.txt`, configuración en `pyproject.toml` y las correcciones de tipos necesarias.
- **AC:** BE-AC-18.

### BE-11 · P2 · CI
- **Entregables:** `.github/workflows/ci.yml` que ejecuta ruff y pytest (y mypy si BE-10 está hecha) con Python 3.12.
- **AC:** BE-AC-19.
