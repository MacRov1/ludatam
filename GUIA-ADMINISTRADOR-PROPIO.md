# Administrador propio de LUDATAM

## Inicialización

```powershell
cd F:\LUDATAM
python -m pip install -r requirements.txt
python scripts\create_admin_user.py prueba@gmail.com 12345678
python -c "import sys; sys.path.insert(0,'.'); from backend.admin_main import migrate_from_markdown; print('migrated:', migrate_from_markdown())"
```

## Ejecución local

```powershell
cd F:\LUDATAM
python -m uvicorn backend.admin_main:app --host 127.0.0.1 --port 8000
```

Abrir:

```text
http://127.0.0.1:8000/admin/
```

## Producción

El backend FastAPI no puede ejecutarse como servidor persistente dentro de Netlify. Debe desplegarse en un servicio compatible (Render, Railway, Fly.io u otro) y configurar la URL base del API en el panel administrativo.

Netlify continuará construyendo el sitio público con `netlify.toml`.
PY