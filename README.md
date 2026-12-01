# Customer API

API REST para registrar y consultar clientes de una plataforma financiera.

## Instalación

Requiere Python 3.12.

PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

bash:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Ejecución

```bash
uvicorn app.main:app --reload
```

La documentación interactiva está en http://localhost:8000/docs.

## Tests y lint

```bash
pytest -q
ruff check . && ruff format --check .
```
