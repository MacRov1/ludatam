# ARQUITECTURA — LUDATAM

**Encuentro Latinoamericano de Educación y Cultura Lúdica**

## 1. Diagrama de la arquitectura

```
  ┌──────────────────────┐          ┌──────────────────────────┐
  │   Decap CMS (UI)     │          │  decap-server (Node.js)  │
  │  /admin/ — Vue,      │  HTTP    │  proxy local en 8081      │
  │  local_backend       │ ───────▶ │  lee/escribe en disco     │
  │  dist/ no compilado  │ POST     │  (sin auth, solo local)   │
  └──────────┬───────────┘  info    └────────────┬─────────────┘
             │                                    │
             │ guarda registros en               │ lee/escribe
             ▼                                    ▼
  ┌─────────────────────────────────────────────────────────────┐
  │              content/ (fuente de verdad)                      │
  │  ediciones/  juegos/  actividades/  participantes/           │
  │  conferencias/  novedades/                                  │
  │  cada archivo: front matter YAML + cuerpo Markdown          │
  │  + docs/assets/images/ (imágenes publicadas)               │
  └──────────┬──────────────────────────────────────────────────┘
             │  (extras) extrafiles plugin lee content/**
             ▼
  ┌─────────────────────────────────────────────────────────────┐
  │        extrafiles: copia content/** a site/<carpeta>/       │
  │        como documentación Markdown con front matter          │
  └──────────┬──────────────────────────────────────────────────┘
             │  `mkdocs build`
             ▼
  ┌─────────────────────────────────────────────────────────────┐
  │   hooks/ludatam.py (antes de renderizar cada página)        │
  │                                                               │
  │  1. on_config: carga y valida content/*.md (IDs, tipos)     │
  │     → registros en memoria (RECORDS, BY_ID)                  │
  │  2. on_page_markdown: transforma el Markdown de cada página  │
  │     a. héroes de página (hero div desde el H1)               │
  │     b. fichas individuales: aviso provisional + datos +     │
  │        relaciones cruzadas (links entre entidades)           │
  │     c. catálogos: filtros + contador + grid de tarjetas      │
  │     d. programación: cronograma por fecha/hora/lugar         │
  │     e. distintivo «Demostración» cuando demo: true          │
  │  3. renderiza el sitio final (Jinja + Material)              │
  └──────────┬──────────────────────────────────────────────────┘
             ▼
  ┌─────────────────────────────────────────────────────────────┐
  │                    site/ (sitio estático)                     │
  │   HTML + CSS (assets/css/ludatam.css + ludatam/*.css)      │
  │   + JS (assets/js/ludatam.js, filtros y dropdowns)          │
  │   + búsqueda (assets/javascripts/workers/search.*.js)        │
  │   + sitemap.xml + admin/ (panel publicado como estático)    │
  └─────────────────────────────────────────────────────────────┘
             ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ mkdocs serve / hosting estático: http://127.0.0.1:8000       │
  │ admin publicado en /admin/ (login cosmético; ver §5)        │
  └─────────────────────────────────────────────────────────────┘
```

## 2. Flujo de contenido: de la escritura al sitio

1. **Autoría local** (`mkdocs serve`): un autor edita un `content/<colección>/<id>.md` (o usa el panel en `/admin/`, que hace lo mismo visualmente).
2. **Detección de cambios**: MkDocs observa `content/` (plugin `extrafiles` define `on_serve()` con `server.watch()`); cada cambio dispara un rebuild.
3. **Registro al volar**: durante `on_config`, el hook lee todos los `.md` de `content/`, valida estructura mínima y guarda los metadatos en memoria (`RECORDS` por tipo y `BY_ID` por identificador).
4. **Transformación por página**: durante `on_page_markdown` y `on_page_content`, el hook inyecta el HTML generado para fichas, catálogos, cronograma, héroes y avisos.
5. **Render final**: MkDocs/Jinja genera el HTML final; Material añade búsqueda, navegación, cabeceras y pie.

## 3. Responsabilidades de cada capa

| Componente | Qué hace | Qué no hace |
|---|---|---|
| `content/` | Almacena los registros en Markdown/YAML | No sabe de HTML ni de visualización |
| `hooks/ludatam.py` | Transforma metadatos a HTML (fichas, catálogos, cronograma) | No edita el contenido |
| `docs/assets/js/ludatam.js` | Filtros en el navegador, cronometraje de catálogo, dropdowns | No carga datos del servidor |
| `docs/assets/css/` | Sistema visual (tokens, base, navegación, páginas, responsive, cronograma) | No lógica de negocio |
| `theme_overrides/` | Cabeceras, pies y 404 en Jinja (solo local) | No cambia el tema en disco de Material |
| `admin/config.yml` | Esquema del CMS (colecciones, widgets, relaciones) | No valida datos por sí mismo |
| `scripts/validate_contents.py` | Validación de datos y relaciones (YAML, patrones de ID, referencias) | No genera el sitio |
| `scripts/test_phase*.py` | Verificación integral post-build (links, búsqueda, panel, relaciones) | No modifica el contenido |

## 4. Flujo de verificación (sin redacción a máquina)

1. `python scripts/validate_contents.py` → OK si 6/6 válidos.
2. `python -m mkdocs build --clean` → sin errores ni warnings.
3. `test_phase5.py` → 129 checks de navegación, búsqueda, relaciones, panel.
4. `test_phase6.py` → 63 checks de rediseño y españolización.
5. `test_phase7.py` → 41 checks del CRUD de Decap (crea/lee/edita/borra registros de prueba, luego limpia).
6. `test_phase8.py` → 74 checks de cronograma, imágenes, video, edición 2025, demo.

## 5. Consideraciones de entorno local y producción

- **`mkdocs serve -a 127.0.0.1:8000`**: sirve el sitio en loopback sólo.
- **`decap-server`**: proxy `local_backend` en `127.0.0.1:8081` y `::1:8081`.
  - Cualquier persona con acceso al proceso o a la máquina puede leer/escribir los archivos.
  - El panel publicado (`/admin/`) contiene un botón «Iniciar sesión» cosmético (un clic), **sin autenticación** (ver `PROPUESTA-TECNICA.md` §4.1).
- Para pasar a producción con varios organizadores: `backend: { name: git-gateway }` + **Git Gateway + Netlify Identity** (o GitHub/GitLab OAuth), `editorial_workflow` y deploy estático vía CI.
