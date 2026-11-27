# -*- coding: utf-8 -*-
"""FASE 5 - Auditoría integral del sitio LUDATAM."""
import os, re, json, sys
from urllib.parse import unquote

BASE = r'F:\LUDATAM'
SITE = os.path.join(BASE, 'site')
sys.stdout.reconfigure(encoding='utf-8')

print("=" * 60)
print("FASE 5 - AUDITORIA INTEGRAL LUDATAM")
print("=" * 60)

# 1. Search index
print("\n--- 1. INDICE DE BUSQUEDA ---")
si = os.path.join(SITE, 'search', 'search_index.json')
if os.path.exists(si):
    with open(si, 'r', encoding='utf-8') as f:
        data = json.load(f)
    docs = data.get('docs', [])
    print(f"search_index.json: OK ({len(docs)} documentos indexados)")
    for d in docs:
        loc = d.get('location', '?')
        title = d.get('title', '?')
        print(f"  - {loc} | {title}")
else:
    print("search_index.json: NO EXISTE")

# 2. Broken links
print("\n--- 2. ENLACES INTERNOS ---")
broken = []
total_internal = 0
for root, dirs, files in os.walk(SITE):
    for fn in files:
        if not fn.endswith('.html'):
            continue
        full = os.path.join(root, fn)
        with open(full, 'r', encoding='utf-8') as f:
            html = f.read()
        for m in re.finditer(r'href="([^"]+)"', html):
            href = m.group(1)
            if href.startswith(('http://', 'https://', 'mailto:', '#', 'javascript:', 'data:')):
                continue
            if href.endswith(('.css', '.js', '.png', '.svg', '.ico', '.woff', '.woff2', '.ttf', '.map', '.json', '.xml', '.gz')):
                continue
            total_internal += 1
            href_clean = unquote(href.split('#')[0].split('?')[0])
            if not href_clean:
                continue
            target = os.path.normpath(os.path.join(root, href_clean))
            ok = False
            if os.path.isfile(target):
                ok = True
            elif os.path.isdir(target) and os.path.isfile(os.path.join(target, 'index.html')):
                ok = True
            elif not href_clean.endswith('/') and os.path.isfile(target + '.html'):
                ok = True
            if not ok:
                broken.append((os.path.relpath(full, SITE), href))
print(f"Enlaces internos revisados: {total_internal}")
print(f"Enlaces rotos: {len(broken)}")
for b in broken[:30]:
    print(f"  ROTO: {b[0]} -> {b[1]}")

# 3. Relations rendering
print("\n--- 3. RELACIONES EN FICHAS ---")
checks = {
    'juegos/game-001/index.html': ['ed-2027', 'estrategia'],
    'actividades/act-001/index.html': ['ed-2027', 'part-001', 'taller'],
    'conferencias/conf-001/index.html': ['ed-2027', 'part-001'],
    'ediciones/ed-2027/index.html': ['2027'],
    'novedades/news-001/index.html': ['ed-2027'],
    'participantes/part-001/index.html': ['Argentina'],
}
for page, keys in checks.items():
    full = os.path.join(SITE, page)
    if os.path.exists(full):
        with open(full, 'r', encoding='utf-8') as f:
            c = f.read()
        results = []
        for k in keys:
            results.append(f"{k}={'SI' if k in c else 'NO'}")
        print(f"  {page}: {', '.join(results)}")
    else:
        print(f"  {page}: FALTA")

# 4. Filters
print("\n--- 4. FILTROS ---")
catalog_pages = [
    'catalogo-juegos/index.html', 'actividades/index.html',
    'ediciones-anteriores/index.html', 'participantes/index.html',
    'conferencias/index.html', 'novedades/index.html',
]
for p in catalog_pages:
    full = os.path.join(SITE, p)
    if os.path.exists(full):
        with open(full, 'r', encoding='utf-8') as f:
            c = f.read()
        has_filter = ('data-edition' in c) or ('data-category' in c) or ('ludatam-filter' in c)
        print(f"  {p}: filtros={'SI' if has_filter else 'NO'}")
    else:
        print(f"  {p}: FALTA")

# 5. Images
print("\n--- 5. IMAGENES ---")
img_dirs = [
    os.path.join(BASE, 'content', 'images'),
    os.path.join(BASE, 'assets', 'images'),
    os.path.join(SITE, 'assets', 'images'),
]
for d in img_dirs:
    if os.path.exists(d):
        files = os.listdir(d)
        print(f"  {os.path.relpath(d, BASE)}: {len(files)} archivos {files if files else ''}")
    else:
        print(f"  {os.path.relpath(d, BASE)}: NO EXISTE")

# 6. HTML pages
print("\n--- 6. PAGINAS HTML ---")
html_files = []
for root, dirs, files in os.walk(SITE):
    for f in files:
        if f.endswith('.html'):
            rel = os.path.relpath(os.path.join(root, f), SITE)
            html_files.append(rel.replace(os.sep, '/'))
print(f"Total paginas HTML: {len(html_files)}")

# 7. Overrides usage
print("\n--- 7. OVERRIDE / CUSTOM_DIR ---")
with open(os.path.join(BASE, 'mkdocs.yml'), 'r', encoding='utf-8') as f:
    mk = f.read()
print(f"  custom_dir configurado: {'custom_dir' in mk}")
print(f"  overrides/ existe: {os.path.exists(os.path.join(BASE, 'overrides'))}")

# 8. Duplicate YAML keys check in admin config
print("\n--- 8. CONFIG DECAB: CLAVES DUPLICADAS ---")
with open(os.path.join(BASE, 'admin', 'config.yml'), 'r', encoding='utf-8') as f:
    lines = f.readlines()
top_keys = []
for i, line in enumerate(lines, 1):
    if line and not line[0].isspace() and not line.startswith('#') and ':' in line:
        key = line.split(':')[0].strip()
        top_keys.append((key, i))
seen = {}
for key, i in top_keys:
    if key in seen:
        print(f"  DUPLICADA: '{key}' en lineas {seen[key]} y {i}")
    else:
        seen[key] = i
print(f"  Claves de primer nivel: {[k for k, _ in top_keys]}")

# 9. Content provisional data
print("\n--- 9. DATOS PROVISIONALES EN CONTENIDO ---")
content_dir = os.path.join(BASE, 'content')
markers = ['por confirmar', 'ejemplo', 'provisorio', 'placeholder', 'TODO', 'FIXME', 'pendiente']
for sub in sorted(os.listdir(content_dir)):
    subpath = os.path.join(content_dir, sub)
    if not os.path.isdir(subpath):
        continue
    for fn in sorted(os.listdir(subpath)):
        full = os.path.join(subpath, fn)
        with open(full, 'r', encoding='utf-8') as f:
            c = f.read().lower()
        found = [m for m in markers if m in c]
        if found:
            print(f"  {sub}/{fn}: {found}")

docs_dir = os.path.join(BASE, 'docs')
for fn in sorted(os.listdir(docs_dir)):
    full = os.path.join(docs_dir, fn)
    with open(full, 'r', encoding='utf-8') as f:
        c = f.read().lower()
    found = [m for m in markers if m in c]
    if found:
        print(f"  docs/{fn}: {found}")

print("\n" + "=" * 60)
print("FIN AUDITORIA")
print("=" * 60)
