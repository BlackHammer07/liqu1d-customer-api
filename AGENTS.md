# AGENTS.md — Guía para el agente ejecutor (Customer API)

Implementas tareas de este repositorio **una a la vez**, siguiendo un brief del arquitecto. El responsable técnico (humano) aprueba todos los cambios.

## Fuentes de verdad (en este orden)

1. `docs/SPEC.md`: requisitos, contrato de API y criterios de aceptación.
2. `docs/ARCHITECTURE.md`: estructura, capas y diseño por módulo.
3. `docs/TASKS.md`: tareas, dependencias y prioridades.
4. El brief de la tarea en curso.

Si algo es ambiguo o contradictorio, **detente y pregunta**. No inventes requisitos.

## Flujo de trabajo

1. Lee el brief y las secciones de los docs que referencia.
2. Implementa **solo** lo que está dentro de alcance. No adelantes trabajo de otras tareas.
3. Ejecuta las verificaciones del brief.
4. Entrega el **reporte de ejecución** y espera la revisión.

**Está prohibido, salvo instrucción explícita del responsable técnico:**
- hacer commits, amend, rebase o push;
- marcar tareas en `docs/TASKS.md`;
- modificar `docs/*.md` o `AGENTS.md`;
- empezar la siguiente tarea.

## Comandos

```bash
python -m venv .venv
# PowerShell: .venv\Scripts\Activate.ps1   |   bash: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload          # http://localhost:8000/docs
pytest -q
ruff check . && ruff format --check .
# P1: alembic upgrade head · docker compose up --build
```

## Reglas de código

- Python 3.12, con anotaciones de tipo completas. Sin `Any` salvo justificación en el reporte.
- **Capas:**
  - el router solo maneja HTTP;
  - el service contiene las reglas de negocio y no importa `fastapi`;
  - el repository es el único que ejecuta consultas con la `Session`; `dependencies.py` solo la inyecta para construir el repository y el service.
- Respeta la tabla de dependencias permitidas de ARCHITECTURE §3.
- SQLAlchemy 2.x (API estilo 2.0): `Mapped[...]`, `mapped_column`, `select()`. No uses `session.query()`.
- Pydantic v2: `model_config = ConfigDict(...)`, `field_validator`, `model_dump`. No uses `class Config`, `@validator` ni `.dict()`.
- Errores de dominio: subclases de `DomainError`. No uses `HTTPException` en el service.
- **Transacciones:** ante un error en el commit, siempre `rollback()` y relanzar. Un `IntegrityError` solo se traduce a 409 si es la violación de UNIQUE sobre `email` (SPEC R-DB-1).
- Importa los modelos antes de cualquier `Base.metadata.create_all()`.
- Sin `print`: usa `logging`. Nunca registres emails ni otros datos personales.
- No añadas dependencias que no figuren en ARCHITECTURE sin aprobación. Fija versiones exactas.
- Nombres de código, comentarios y commits en inglés.

## Pruebas

- Cada AC de la tarea necesita una verificación; si es automatizable, un test.
- Tests de API con `TestClient` sobre SQLite en memoria (`StaticPool`) y una BD nueva por test. Nunca uses el archivo `customers.db`.
- Prueba comportamiento observable (status code, body, persistencia), no detalles internos.

## Seguridad

- Nunca incluyas `.env`, bases de datos, credenciales ni datos reales. Los datos de ejemplo usan `@example.com`.
- Las respuestas de error nunca contienen trazas ni mensajes internos.

## Definición de terminado (DoD)

- [ ] Se cumplen todos los AC de la tarea.
- [ ] `pytest -q` en verde (los tests nuevos y los existentes).
- [ ] `ruff check .` y `ruff format --check .` sin errores.
- [ ] No hay archivos fuera de alcance; `git status` solo muestra lo esperado.
- [ ] README actualizado si cambió la forma de ejecutar o usar la API.

## Plantilla del reporte de ejecución

```
# Reporte <TASK-ID>
## Archivos creados / modificados
- ruta — propósito
## Comandos ejecutados y resultado
- `comando` → resultado (resumen; salida completa si falla)
## Criterios de aceptación
- BE-AC-XX: cumplido / no cumplido — evidencia (test o comando)
## Desviaciones respecto al brief (y motivo)
## Preguntas o decisiones pendientes
```
