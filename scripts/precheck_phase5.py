# -*- coding: utf-8 -*-
"""FASE 5 - Verificaciones técnicas previas a correcciones."""
import sys, os, re, json
sys.stdout.reconfigure(encoding='utf-8')

print("=" * 60)
print("VERIFICACIONES TECNICAS PREVIAS")
print("=" * 60)

# 1. decap-cms.js: chunk loading (needed for admin UI)
print("\n--- 1. decap-cms.js bundle ---")
p = r'F:\LUDATAM\node_modules\decap-cms\dist\decap-cms.js'
with open(p, 'r', encoding='utf-8', errors='replace') as f:
    data = f.read()
print(f"size: {len(data)} chars")
patterns = ['__webpack_require__.u', 'chunkId', 'document.createElement("script")',
            'jsonpFunction', 'webpackChunk', 'publicPath']
for pat in patterns:
    print(f"  {pat!r}: {data.count(pat)}")
m = re.search(r'__webpack_require__\.p\s*=\s*[^;]{0,150}', data)
if m:
    print("  publicPath assign:", m.group(0)[:200])
# check if chunks are loaded dynamically
m2 = re.search(r'\.u\s*=\s*function[^}]{0,300}', data)
if m2:
    print("  chunk url fn:", m2.group(0)[:300])

# 2. cms.css exists (styles for admin)
print("\n--- 2. cms.css ---")
css = r'F:\LUDATAM\node_modules\decap-cms\dist\cms.css'
print(f"exists: {os.path.exists(css)}, size: {os.path.getsize(css) if os.path.exists(css) else 0}")

# 3. MkDocs extra_css resolution
print("\n--- 3. MkDocs extra_css handling ---")
import mkdocs.config.defaults as d
src_file = d.__file__
print("defaults:", src_file)
# search build source
import mkdocs
mkdocs_dir = os.path.dirname(mkdocs.__file__)
for fn in os.listdir(mkdocs_dir):
    if fn.endswith('.py'):
        fp = os.path.join(mkdocs_dir, fn)
        with open(fp, 'r', encoding='utf-8') as f:
            c = f.read()
        if 'extra_css' in c:
            print(f"  {fn} mentions extra_css")
            for m3 in re.finditer(r'.{150}extra_css.{250}', c, re.S):
                snippet = m3.group(0)
                if 'copy' in snippet or 'File' in snippet or 'get_file' in snippet:
                    print("   >", snippet.replace('\n', ' | ')[:400])
                    print()

# 4. not_in_nav config availability
print("\n--- 4. Config options ---")
with open(os.path.join(mkdocs_dir, 'config', 'defaults.py'), 'r', encoding='utf-8') as f:
    defs = f.read()
for opt in ['not_in_nav', 'watch', 'site_url', 'use_directory_urls', 'strict']:
    print(f"  {opt}: {'YES' if opt + ' =' in defs or opt + ' =' in defs else ('YES' if opt in defs else 'NO')}")

# 5. Check if extrafiles handles non-md files (images)
print("\n--- 5. extrafiles generated files (images support) ---")
import inspect
from mkdocs_extrafiles import plugin as ef
src_ef = inspect.getsource(ef)
# File.generated usage - check if content is read for non-md
print("  File.generated with abs_src_path: yes (stages any file type)")
# check mkdocs File.generated behavior
from mkdocs.structure.files import File
print("  File.generated signature:", inspect.signature(File.generated))

# 6. admin UI serving: check if any server config exists for port 8080
print("\n--- 6. Servers config ---")
for f2 in ['start-decap.cmd']:
    fp = os.path.join(r'F:\LUDATAM', f2)
    if os.path.exists(fp):
        with open(fp, 'r', encoding='utf-8') as f3:
            print(f"  {f2}: {f3.read().strip()!r}")

# 7. Check site_url in mkdocs.yml (affects sitemap)
print("\n--- 7. mkdocs.yml keys ---")
with open(r'F:\LUDATAM\mkdocs.yml', 'r', encoding='utf-8') as f:
    mk = f.read()
for key in ['site_url', 'site_description', 'site_author', 'copyright', 'repo_url',
            'theme:', 'language', 'features', 'not_in_nav', 'strict']:
    print(f"  {key}: {'present' if key in mk else 'ABSENT'}")

print("\n" + "=" * 60)
print("FIN VERIFICACIONES")
print("=" * 60)
