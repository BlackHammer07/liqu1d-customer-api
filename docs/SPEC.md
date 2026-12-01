# SPEC — Customer API

API REST para registrar y consultar clientes de una plataforma financiera.

Leyenda: **[OF]** = requisito oficial (`requirements/backend.pdf`) · **[PROP]** = decisión técnica propuesta y aprobada.

## 1. Alcance

**Dentro de alcance**
- CRUD parcial de Customer: crear, listar (con filtro), obtener por id y actualizar el estado.
- Health check.
- Persistencia en SQLite.
- Pruebas automatizadas y README.

**Fuera de alcance**
- Autenticación y autorización.
- Paginación.
- Borrado y edición de `name`/`email`.
- Reglas de transición de estado.
- Despliegue en la nube.

## 2. Requisitos oficiales [OF]

| ID | Requisito |
|---|---|
| R1 | El modelo Customer tiene `id`, `name`, `email`, `status` y `created_at` |
| R2 | Estados permitidos: `ACTIVE`, `PENDING`, `BLOCKED` |
| R3 | `POST /customers` crea un cliente con `status = PENDING` |
| R4 | `GET /customers` lista clientes con filtro opcional `?status=` |
| R5 | `GET /customers/{customer_id}`: si no existe, responde con el status HTTP apropiado |
| R6 | `PATCH /customers/{customer_id}/status` actualiza el estado |
| R7 | No se permiten emails duplicados |
| R8 | Se valida el formato del email |
| R9 | Se validan los estados permitidos |
| R10 | Se usan modelos Pydantic |
| R11 | Los errores HTTP se manejan correctamente |
| R12 | La lógica de negocio está separada de los endpoints |
| R13 | La aplicación no está en un único archivo |
| R14 | Al menos 2 pruebas automatizadas |
| R15 | Extra: `GET /health` → `{"status": "ok"}` |
| R16 | Tecnología: Python, FastAPI, Pydantic y Git. Se valoran SQLAlchemy, Pytest, Alembic y Docker |
| R17 | El README incluye instrucciones de ejecución, dependencias y ejemplos de consumo |

## 3. Decisiones técnicas [PROP]

| ID | Decisión |
|---|---|
| D1 | `id` es un UUID v4 serializado como string (evita la enumeración de clientes). |
| D2 | No hay reglas de transición: cualquier estado válido puede pasar a cualquier otro. Repetir el estado actual devuelve 200. |
| D3 | Los errores de validación de entrada devuelven **422**. |
| D4 | Cliente inexistente → **404** `CUSTOMER_NOT_FOUND`. Un `customer_id` que no es UUID → **422**. |
| D5 | El email se normaliza (`strip` + minúsculas) antes de validar unicidad y guardar, así que la unicidad no distingue mayúsculas. Duplicado → **409** `EMAIL_ALREADY_EXISTS`. |
| D6 | `name` se recorta con `strip` y su longitud final debe estar entre 1 y 100 caracteres. |
| D7 | El listado se ordena por `created_at DESC, id ASC` y se devuelve como array plano, sin paginación (límite conocido). |
| D8 | `POST` y `PATCH` rechazan campos adicionales (`extra="forbid"`) → 422. El `status` inicial no lo puede fijar el cliente de la API. |
| D9 | `created_at` se genera en UTC y se serializa en ISO-8601 con sufijo `Z`. |
| D10 | Hay tres capas de protección contra duplicados: el service verifica antes de insertar, la BD tiene `UNIQUE(email)` y el `IntegrityError` se maneja según la regla R-DB-1. |
| D11 | `status` también se protege en la BD con una CHECK constraint (`create_constraint=True`). |
| D12 | Las tablas se crean en P0 con `create_all` al arrancar. En P1 (BE-08), Alembic reemplaza ese mecanismo: el esquema se crea con `alembic upgrade head`, un paso explícito, y la API no migra al arrancar. Las BD existentes se adoptan con un procedimiento manual, sin borrar datos. |

## 4. Reglas de validación y negocio

| Regla | Detalle |
|---|---|
| R-VAL-1 | `name`: string obligatorio; tras `strip`, longitud de 1 a 100. Vacío o solo espacios → 422. |
| R-VAL-2 | `email`: string obligatorio con formato válido (`EmailStr`) y longitud máxima de 254. Se guarda normalizado. |
| R-VAL-3 | `status`: exactamente `ACTIVE`, `PENDING` o `BLOCKED` (distingue mayúsculas). Cualquier otro valor, en body o en query, → 422. |
| R-BUS-1 | Al crear un cliente: `status = PENDING`, `id` y `created_at` los genera el servidor. |
| R-BUS-2 | Un email que ya existe (tras normalizar) → 409 `EMAIL_ALREADY_EXISTS`; no se crea ningún registro. |
| R-BUS-3 | Obtener o actualizar un cliente inexistente → 404 `CUSTOMER_NOT_FOUND`. |
| R-DB-1 | Si ocurre un `IntegrityError`, se ejecuta **siempre** `session.rollback()`. Se traduce a `EMAIL_ALREADY_EXISTS` **solo** si la violación corresponde a la restricción UNIQUE de `email`. En SQLite, el error original del driver es exactamente `UNIQUE constraint failed: customers.email`. En cualquier otro caso se relanza y termina en 500 genérico. |
| R-ERR-1 | Una excepción no controlada → 500 `INTERNAL_ERROR`, sin traza ni detalles internos en el body. Se registra en el log del servidor sin PII. |

## 5. Contrato de API (compartido)

> Este bloque es idéntico en `customer-api/docs/SPEC.md` y `customer-dashboard/docs/SPEC.md`. Todo cambio se aplica en ambos repos y requiere aprobación del responsable técnico.

**Convenciones**
- JSON UTF-8 con campos en `snake_case`.
- Fechas en ISO-8601 UTC con sufijo `Z`.
- `id` es un UUID v4 en formato string.
- Las rutas no llevan prefijo de versión.

### Recurso `Customer`

| Campo | Tipo | Notas |
|---|---|---|
| `id` | string (UUID v4) | Lo genera el servidor |
| `name` | string | 1–100 caracteres tras `strip` |
| `email` | string | Formato válido, normalizado a minúsculas y único |
| `status` | `"ACTIVE"` \| `"PENDING"` \| `"BLOCKED"` | Valor inicial: `PENDING` |
| `created_at` | string (ISO-8601 UTC) | Lo genera el servidor |

```json
{
  "id": "3f8e2b8a-1c2d-4e5f-9a0b-123456789abc",
  "name": "Juan Pérez",
  "email": "juan@example.com",
  "status": "PENDING",
  "created_at": "2026-11-30T18:25:43.511000Z"
}
```

### Endpoints

| Método y ruta | Request | Respuesta exitosa | Errores |
|---|---|---|---|
| `GET /health` | — | `200` `{"status": "ok"}` | — |
| `POST /customers` | Body `{"name": string, "email": string}`, sin campos adicionales | `201` `Customer` + header `Location: /customers/{id}` | `409` `EMAIL_ALREADY_EXISTS` · `422` |
| `GET /customers` | Query opcional `status` ∈ {ACTIVE, PENDING, BLOCKED} | `200` `Customer[]` ordenado por `created_at` desc (puede ser `[]`) | `422` |
| `GET /customers/{customer_id}` | `customer_id` UUID | `200` `Customer` | `404` `CUSTOMER_NOT_FOUND` · `422` |
| `PATCH /customers/{customer_id}/status` | Body `{"status": "ACTIVE" \| "PENDING" \| "BLOCKED"}`, sin campos adicionales | `200` `Customer` actualizado | `404` `CUSTOMER_NOT_FOUND` · `422` |

### Formato de errores

- **Errores de dominio y del servidor** (`404`, `409`, `500`):
  ```json
  { "detail": "Customer not found", "code": "CUSTOMER_NOT_FOUND" }
  ```
  | Código HTTP | `code` | `detail` |
  |---|---|---|
  | 404 | `CUSTOMER_NOT_FOUND` | `Customer not found` |
  | 409 | `EMAIL_ALREADY_EXISTS` | `A customer with this email already exists` |
  | 500 | `INTERNAL_ERROR` | `Internal server error` |
- **Errores de validación** (`422`): formato estándar de FastAPI.
  ```json
  { "detail": [ { "loc": ["body", "email"], "msg": "...", "type": "..." } ] }
  ```
- Los clientes de la API deben basarse en el **código HTTP**. `detail` solo se puede mostrar al usuario cuando es un string.

### Integración

- El backend habilita CORS para los orígenes de `CORS_ORIGINS`, una lista separada por comas. Valor por defecto: `http://localhost:5173`.
- El frontend define la URL base con `PUBLIC_API_BASE_URL`. Valor por defecto: `/api` (mock interno). Para usar el backend real: `http://localhost:8000`.

## 6. Criterios de aceptación

| AC | Criterio | Verificación | Prio |
|---|---|---|---|
| BE-AC-01 | `GET /health` → 200 `{"status":"ok"}` | Test | P0 |
| BE-AC-02 | Un POST válido → 201 con `status=PENDING`, `id` UUID, `created_at` terminado en `Z` y header `Location` correcto | Test | P0 |
| BE-AC-03 | `" Juan@Example.COM "` se guarda y devuelve como `juan@example.com` | Test | P0 |
| BE-AC-04 | Email duplicado, incluso con otras mayúsculas → 409 `EMAIL_ALREADY_EXISTS`, y el listado sigue teniendo un solo registro | Test | P0 |
| BE-AC-05 | Email inválido, `name` vacío o de solo espacios, campo faltante o campo extra (`status`) → 422 | Test parametrizado | P0 |
| BE-AC-06 | `GET /customers` → 200 con `[]` si está vacío; con datos, el orden es `created_at` desc | Test | P0 |
| BE-AC-07 | `?status=ACTIVE` devuelve solo ACTIVE; `?status=FOO` y `?status=active` → 422 | Test | P0 |
| BE-AC-08 | GET por id: existente → 200; UUID inexistente → 404 con `code`; id que no es UUID → 422 | Test | P0 |
| BE-AC-09 | PATCH válido → 200 y un GET posterior refleja el cambio; status inválido o campo extra → 422; id inexistente → 404 | Test | P0 |
| BE-AC-10 | Excepción no controlada → 500 `INTERNAL_ERROR` sin traza | Test (ruta de prueba registrada solo en el test) o revisión | P0 |
| BE-AC-11 | `IntegrityError` → rollback siempre; solo un email duplicado se traduce a 409 (R-DB-1) | Test unitario del service o revisión | P0 |
| BE-AC-12 | Una inserción directa con un `status` fuera del enum es rechazada por la BD (CHECK) | Test | P0 |
| BE-AC-13 | Los routers no contienen lógica de negocio ni consultas | Revisión | P0 |
| BE-AC-14 | `pytest` y `ruff check . && ruff format --check .` en verde | Comando | P0 |
| BE-AC-15 | El README incluye requisitos, instalación, ejecución, tests, `curl` por endpoint, decisiones y límites | Revisión | P0 |
| BE-AC-16 | `alembic upgrade head` crea el esquema completo (incluidos UNIQUE y CHECK) en una BD vacía | Comando | P1 |
| BE-AC-17 | `docker compose up --build` sirve en `:8000` y los datos persisten al reiniciar | Comando | P1 |
| BE-AC-18 | `mypy app` sin errores | Comando | P2 |
| BE-AC-19 | El workflow de CI ejecuta lint y tests en cada push | Revisión | P2 |
