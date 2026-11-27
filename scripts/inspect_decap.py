# -*- coding: utf-8 -*-
"""Inspecciona el bundle de Decap CMS para preparar su copia local."""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

DIST = r"F:\LUDATAM\node_modules\decap-cms\dist"
entry = os.path.join(DIST, "decap-cms.js")

with open(entry, "r", encoding="utf-8", errors="replace") as fh:
    data = fh.read()

print("entry size:", len(data))

for pattern in [
    r"__webpack_require__\.u\s*=\s*[^;]{0,400}",
    r"__webpack_require__\.miniCssF\s*=\s*[^;]{0,300}",
    r"__webpack_require__\.p\s*=\s*[^;]{0,200}",
]:
    match = re.search(pattern, data)
    print("PATTERN", pattern)
    print("  ", match.group(0) if match else "NOT FOUND")

css = os.path.join(DIST, "cms.css")
print("\ncms.css size:", os.path.getsize(css))
with open(css, "r", encoding="utf-8", errors="replace") as fh:
    print(fh.read()[:2000])

print("\nnon-map files by extension/size:")
total = 0
for name in sorted(os.listdir(DIST)):
    if name.endswith(".map"):
        continue
    size = os.path.getsize(os.path.join(DIST, name))
    total += size
    if size > 20000:
        print(f"  {name}: {size // 1024} KB")
print("total non-map size:", total // 1024, "KB")
