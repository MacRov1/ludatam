# Informe de Auditoría Integral de Aceptación y Validación Funcional Real — LUDATAM

**Fecha de la auditoría:** 21 de noviembre de 2026  
**Proyecto auditado:** `F:\LUDATAM`  
**Alcance:** sitio público, CMS local, agente IA, contenido, responsive, accesibilidad por teclado y suites automatizadas  
**Tipo de auditoría:** exclusiva. No se corrigieron defectos ni se modificaron archivos de código, configuración o contenido. Únicamente se generaron este informe y las evidencias en `F:\LUDATAM\EVIDENCIAS-AUDITORIA\`.

---

## 1. Resumen ejecutivo

La auditoría se realizó sobre **40 rutas públicas**, con navegación e interacción real en navegador, más el panel administrativo Decap, el agente IA y la ejecución de **9 suites/procedimientos automatizados**.

**Veredicto técnico:** la infraestructura funciona correctamente (0 enlaces internos rotos entre 2.259 referencias, 0 errores JavaScript, 0 IDs duplicados, 40/40 rutas cargan, todas las suites funcionales pasan).  
**Veredicto de aceptación:** **NO APTO para aceptación final sin correcciones**, por discrepancias de contenido y requisitos, no por fallos de infraestructura.

Hallazgos priorizados: **1 CRÍTICO, 3 ALTO, 3 MEDIO, 2 BAJO y 1 MEJORA**.

El bloqueo principal es la contradicción entre el requisito de mostrar **Junio de 2027** como próxima edición y el estado real del sitio, que muestra **«Fecha por confirmar»** y advierte explícitamente que junio de 2027 **no está confirmado por fuentes oficiales**. Además, una parte sustancial del contenido publicado —incluido todo el cronograma interactivo— es demostración ficticia marcada como tal. La decisión editorial previa priorizó la veracidad; este informe documenta la discrepancia sin inventar confirmaciones oficiales.

---

## 2. Entorno y metodología

### 2.1 Entorno

| Elemento | Valor |
|---|---|
| Raíz real del proyecto | `F:\LUDATAM` (`F:\(0)LUDATAM` es sólo el directorio de sesión y estaba vacío) |
| Sitio estático | `mkdocs serve` en `http://127.0.0.1:8000/` |
| CMS | `decap-server` en `127.0.0.1:8081`, panel en `http://127.0.0.1:8000/admin/` |
| Backend IA | `uvicorn backend.main:app` en `http://127.0.0.1:8500/` |
| Salud del backend | `{"status":"ok","service":"ludatam-backend","version":"0.2.0-fase3","port":8500}` |
| Estado del agente | `modo: "desactivado"`, `openai_clave_configurada: false`, `openai_requerida: true` |
| Navegador | Navegador real integrado en OpenCode, con inspección de DOM, consola, eventos de teclado y capturas |
| Línea base de integridad | `C:\Users\Juan\AppData\Local\Temp\opencode\audit-baseline.txt`, 448 hashes SHA256 calculados antes de iniciar los servicios |

### 2.2 Metodología

1. Inventario de estructura, rutas, colecciones y suites desde el repositorio.
2. Recorrido de las 40 rutas públicas en navegador, comprobando título, H1, imágenes, errores de consola, solapes y desbordes.
3. Interacción real: menú móvil, buscador global, filtros del catálogo, tarjetas, limpieza, FAB del asistente, conversación, reinicio y cierre del panel.
4. Auditoría del CMS en navegador: acceso, seis colecciones, campos editoriales, biblioteca de medios y rutas auxiliares.
5. Prueba del agente IA sin OpenAI, sin claves y sin modificar configuración, incluida una simulación controlada de backend caído mediante rechazo de `fetch` en la página.
6. Capturas a 7 resoluciones obligatorias más ventana reducida, verificando las dimensiones reales de cada PNG mediante su cabecera.
7. Reejecución de todos los tests existentes, conservando salida completa y código de salida.
8. Verificación de enlaces internos, IDs duplicados e idioma declarado en los 40 HTML generados.

**Nota sobre las capturas:** el navegador integrado tiene un viewport reducido fijo. Para obtener resoluciones exactas se insertó un iframe con `viewport` controlado y se capturó el documento completo; cada archivo PNG fue verificado por cabecera (por ejemplo, `inicio-1920x1080.png` → `1920×1080`).

---

## 3. Matriz de requisitos

Estado: **C** = cumple, **P** = parcial, **NC** = no cumple, **NV** = no verificable en las condiciones de la auditoría.

| ID | Requisito | Estado | Evidencia / observación |
|---|---|---|---|
| R-IN-01 | Inicio con presentación clara e identidad visual coherente | C | H1 único, hero, secciones, logotipo, paleta coherente en las 40 rutas. |
| R-IN-02 | Próxima edición = **Junio de 2027** | **NC** | Inicio muestra «Próxima edición · fecha por confirmar», «Fecha por confirmar» y «Junio de 2027 es una referencia no confirmada…». Ver AUD-001. |
| R-IN-03 | Novedades y accesos directos | C | Bloque «MANTENETE AL DÍA» y tarjetas de acceso a secciones. |
| R-IN-04 | Navegación clara y enlaces funcionales | C | 0 enlaces rotos; menú superior y desplegables operativos; menú móvil verificado. |
| R-IN-05 | Responsive y elementos visuales correctos | P | Sin FAB/footer solapado en 8 tamaños; recorte de texto en fichas demo a 320–390 px (AUD-006). |
| R-IN-06 | Botones/enlaces funcionales | C | Filtros, búsqueda, FAB, limpieza y botones de volver operativos. |
| R-IN-07 | Sin mensajes contradictorios ni contenido vacío/ficticio | **NC** | Avisos de «contenido de demostración» conviven con fichas y cronograma ficticios (AUD-002, AUD-003). |
| R-ED-01 | Consultar y navegar años / fichas por edición | C | `/ediciones/`, `/ediciones-anteriores/`, `/proxima-edicion/`, fichas `ed-2025` y `ed-2027`. |
| R-ED-02 | Sin años duplicados o incorrectos | C | Únicos años 2025 y 2027; IDs únicos validados. |
| R-ED-03 | Edición 2025 correcta | C | Edición Cero, 13/06/2025, UNQ, fuente y programa verificables. |
| R-ED-04 | Edición 2027 como próxima | P | Existe como «próxima», pero marcada provisional y demo, sin fecha (AUD-001). |
| R-CAT-01 | Juegos por edición, filtros, categorías, búsqueda | C | ed-2025 → 2 juegos; ed-2027 → 1; categoría estrategia → 1; «herencias» → 1. |
| R-CAT-02 | Sin resultados, limpieza y combinación | C | 0 resultados con mensaje visible; «Limpiar filtros» restablece 3/3. |
| R-FIC-01 | Ficha de juego completa | P | Nombre, descripción, tipo, institución y edición presentes; imagen/equipo/enlaces ausentes en varios registros (AUD-005). |
| R-CRO-01 | Día, horario, lugar, descripción, participantes y enlaces | P | Tabla oficial 2025 correcta; el cronograma interactivo sólo tiene 5 sesiones ficticias de 2027 (AUD-003). |
| R-CRO-02 | Distinguir provisional de oficial | C | Distintivos «Histórico verificado», «Provisional» y «Demostración» en tarjetas y fichas. |
| R-PAR-01 | Foto, nombre, presentación, institución y actividad | P | Sólo 1 de 6 participantes tiene foto; afiliación y vínculos incompletos en varios (AUD-005). |
| R-CON-01 | Conferencias con título, descripción, participantes, edición y video/enlace | P | `conf-001` incrusta video con enlace alterno; `conf-002` informa correctamente que no hay grabación. Pero `conf-001` es demo (AUD-002). |
| R-INFO-01 | Objetivos, organización, contacto y formas de participar | C | `/presentacion/` y `/contacto/` coherentes con ediciones y novedades. |
| R-ACC-01 | Accesibilidad por teclado | P | 16 Tab sucesivos recorren controles sin trampa de foco; falta «Saltar a contenido» en Inicio (AUD-007). |
| R-AUX-01 | Rutas auxiliares y error | C | `/404.html` en español con enlace de regreso; `/index.html` correcto; `/admin/` carga. |

---

## 4. Inventario de páginas y rutas

Se recorrieron **40/40 rutas** sin errores de consola ni fallos de carga. Lista completa en `../EVIDENCIAS-AUDITORIA/logs/rutas-publicas.txt`.

| Grupo | Cantidad | Rutas |
|---|---:|---|
| principales | 13 | `/`, `/index.html`, `/presentacion/`, `/contacto/`, `/ediciones/`, `/ediciones-anteriores/`, `/proxima-edicion/`, `/catalogo-juegos/`, `/actividades/`, `/programacion/`, `/participantes/`, `/conferencias/`, `/novedades/` |
| fichas de actividad | 11 | `/actividades/act-001/` … `/actividades/act-011/` |
| fichas de juego | 3 | `/juegos/game-001/`, `game-002`, `game-003` |
| fichas de participante | 6 | `/participantes/part-001/` … `part-006/` |
| fichas de conferencia | 2 | `/conferencias/conf-001/`, `conf-002/` |
| novedades | 2 | `/novedades/news-001/`, `news-002/` |
| auxiliares / error / CMS | 3 | `/404.html`, `/admin/`, más `/index.html` ya contabilizada |

Total según enumeración del build: **40 rutas** (incluye `/admin/` y `/404.html`).

Comprobaciones globales sobre los 40 HTML: **2.645 referencias**, **2.259 internas**, **0 rotas**, **0 `href="#"`**, **0 IDs duplicados**, **40/40 con `lang="es"`**. Dominios externos detectados: `127.0.0.1:8000`, `www.unq.edu.ar`, `www.youtube.com`, `example.com`.

---

## 5. Inventario de funcionalidades interactivas

| Funcionalidad | Resultado real |
|---|---|
| Menú hamburguesa móvil | Funciona: `#__drawer` pasa el sidebar de `left:-242px` a `left:0px`; navegación visible y utilizable a 320 px. |
| Buscador global (MkDocs) | Funciona con pulsaciones de teclado reales: «Pico-8» → 10 documentos. La asignación programática de `value` no lo dispara, lo cual es esperable. |
| Selector de edición del catálogo | Funciona: 2025 → 2 juegos, 2027 → 1 juego. |
| Selector de categoría | Funciona: «estrategia» → 1 juego. |
| Búsqueda del catálogo | Funciona: «herencias» → 1 resultado. |
| Sin resultados | Funciona: mensaje vacío visible con 0/3. |
| Limpiar filtros | Funciona: restablece 3/3 y oculta el mensaje. |
| Combinación de filtros | Funciona (edición + categoría reducen el conjunto). |
| Tarjetas y enlaces a fichas | Funcionan; enlaces a actividades en `/programacion/` verificados (5/5). |
| Botón flotante del asistente | Abre/cierra panel, `aria-expanded` correcto, reinicio de conversación operativo. |
| Filtros de programación | Selectores de edición/tipo y búsqueda presentes y operativos sobre 5 sesiones demo. |
| Volver al principio | Presente y funcional. |
| Agenda / ICS | No existe funcionalidad de exportación (AUD-009). |
| Accesibilidad por teclado | Foco recorre controles; sin trampas detectadas; laguna menor en Inicio (AUD-007). |

Detalle en `../EVIDENCIAS-AUDITORIA/logs/filtros-y-cms.txt`.

---

## 6. Auditoría del CMS

| Aspecto | Resultado |
|---|---|
| Acceso | `/admin/` carga Decap local; botón «Iniciar sesión» sin credenciales; panel en español. |
| Colecciones | 6: ediciones (2), juegos (3), participantes (6), actividades (11), conferencias (2), novedades (2). Coinciden con `content/`. |
| Campos editoriales | Presentes: estado, contenido provisional, contenido de demostración, estado editorial, fuente (nombre/URL), fecha de verificación y observaciones. El campo «Fecha (opcional)» advierte que sólo se complete con fuente oficial. |
| Biblioteca de medios | 5 archivos: `favicon.svg`, `hero-ludatam.svg`, `demo-juego.svg`, `demo-avatar.svg`, `ludatam-logo.svg`. |
| Pruebas de escritura | No se modificaron registros reales. `test_phase7.py` creó, leyó, editó y borró registros/imagen con sufijo `test-fase7` y confirmó que no quedaron restos. |
| Rutas auxiliares | `/admin/#/media` directo muestra «No encontrado»; el botón «Medios» sí abre el diálogo (AUD-008). |

**Conclusión CMS:** operativo y seguro para la auditoría; apto para edición local. No se detectaron pérdidas de datos ni escritura sobre registros reales.

---

## 7. Auditoría del agente IA

- Backend en `8500` operativo: `/health` responde `ok` y `/agent/status` indica `modo: desactivado`, sin clave OpenAI.
- El panel informa claramente «IA EN PREPARACIÓN» y, al enviar un mensaje, «El asistente de IA todavía no está habilitado en este sitio…».
- Se enviaron **8 preguntas representativas** (qué es LUDATAM, cuándo es la próxima edición, juegos, actividades, participantes de conferencias, cómo participar, dónde encontrar información de una edición y una pregunta sobre información inexistente). Las 8 recibieron el mismo mensaje de degradación; no se inventaron respuestas.
- Simulación de backend no disponible: mensaje «No pude hablar con el asistente (no hay conexión con el backend)… El sitio sigue funcionando con normalidad», con el input rehabilitado.
- No se activó OpenAI, no se usaron claves, no se modificó configuración ni se realizaron llamadas pagas.

**Conclusión IA:** el degradado es correcto y seguro. La funcionalidad de respuesta inteligente es **no verificable** en estas condiciones (AUD/NV), y debe tratarse como pendiente de habilitación, no como aprobada.

Detalle en `../EVIDENCIAS-AUDITORIA/logs/agente-ia.txt`.

---

## 8. Validación visual y responsive

| Resolución | `clientW` | `scrollW` | Imágenes rotas | Solape FAB/footer |
|---|---:|---:|---:|---|
| 1920×1080 | 1905 | 1905 | 0 | No |
| 1440×900 | 1425 | 1425 | 0 | No |
| 1280×720 | 1265 | 1265 | 0 | No |
| 1024×768 | 1009 | 1009 | 0 | No |
| 768×1024 | 753 | 753 | 0 | No |
| 390×844 | 375 | 375 | 0 | No |
| 360×800 | 345 | 345 | 0 | No |
| 320×582 (ventana reducida) | 305 | 305 | 0 | No, pero tabla desbordada |

Evidencias: `../EVIDENCIAS-AUDITORIA/screenshots/inicio-*.png`, `catalogo-*.png`, `programacion-390x844.png`, `menu-abierto-320.png`, `agente-panel-320.png`, `cms-login-320.png`.

**Falso positivo descartado:** `demo-juego.svg` y `demo-avatar.svg` aparecieron inicialmente con `naturalWidth=0` en los listados. Se comprobó que tienen `loading="lazy"` y están fuera de pantalla (`top` 4100 px y 5934 px); al desplazarse, cargan correctamente (250×150 y 150×150). **No son imágenes rotas.**

**Problema real:** en fichas demo, `scrollWidth=530` frente a `clientW=375/305`, por texto dentro de avisos `display:flex` que no ajusta línea; `html{overflow-x:hidden}` recorta el contenido (AUD-006).

Detalle en `../EVIDENCIAS-AUDITORIA/logs/metricas-responsive.txt`.

---

## 9. Auditoría de contenido y veracidad

- 26 registros válidos: 2 ediciones, 3 juegos, 6 participantes, 11 actividades, 2 conferencias y 2 novedades.
- 10 registros marcados como provisionales y 10 como demostración.
- La edición 2025 está verificada con fuente UNQ (09/06/2025) y fecha de verificación 2026-11-21.
- La edición 2027 no tiene `date`, está `provisional: true`, `demo: true` y `estado_editorial: pendiente`.
- `conf-002` no declara video porque la fuente no informa grabación: conducta correcta, sin ficción.
- `game-002` y `game-003` declaran explícitamente «Imagen y enlaces propios: no informados en la fuente oficial»: sin dato inventado, pero incompleto frente al requisito.
- El cronograma interactivo contiene **5 sesiones ficticias de 2027** con lugares «Aula magna (ficticia)», «Sala de demostración (ficticia)» y «Salón de muestras (ficticio)». La jornada real de 2025 sólo está en una tabla estática.
- No se encontraron años duplicados, IDs duplicados ni títulos de página repetidos, salvo el patrón genérico de participantes (AUD-004).

No se realizó una nueva verificación externa en esta auditoría; se documenta la discrepancia entre el requisito «Junio de 2027» y las fuentes ya citadas por el propio sitio, sin afirmar una confirmación oficial inexistente.

---

## 10. Tests automatizados

Ejecutados el 21/11/2026 desde `F:\LUDATAM`, sin modificar ninguna suite. Logs completos en `../EVIDENCIAS-AUDITORIA/logs/`.

| Suite | Comando | Salida | Comprobaciones | Errores / advertencias |
|---|---|---|---:|---|
| Validador de contenidos | `python scripts/validate_contents.py` | exit 0 | 26/26 archivos válidos | 0 errores, 0 advertencias |
| FASE 5 | `python scripts/test_phase5.py` | exit 0 | **129 PASS / 0 FAIL** | Build sin errores ni advertencias |
| FASE 6 | `python scripts/test_phase6.py` | exit 0 | **63 PASS / 0 FAIL** | Sin errores |
| FASE 7 | `python scripts/test_phase7.py` | exit 0 | **41 PASS / 0 FAIL** | Crea/borra datos `test-fase7`; sin restos |
| FASE 8 | `python scripts/test_phase8.py` | exit 0 | **74 PASS / 0 FAIL** | Sin errores |
| JS básico | `node test-ludatam.js` | exit 0 | Pruebas básicas completadas | Aviso informativo de MkDocs 2 |
| Precheck FASE 5 | `python scripts/precheck_phase5.py` | exit 0 | 49 líneas de verificación | Sin errores |
| Auditoría FASE 5 | `python scripts/audit_phase5.py` | **exit 1** | 243 líneas | `PermissionError: [Errno 13] … 'F:\\LUDATAM\\docs\\admin'` y falsos positivos desde `404.html` (fallo preexistente, no introducido en esta auditoría) |
| Inspect Decap | `python scripts/inspect_decap.py` | exit 0 | 32 líneas, bundles locales | Sin errores |

**Observación:** los tests verificaron estructura, build y reglas, pero **no sustituyen** a la validación funcional real; de hecho, las suites pasan aunque existan los hallazgos AUD-001 a AUD-009. Algunas suites ejecutan builds de `site/`; el cotejo SHA256 final confirmó que no alteraron ningún archivo respecto de la línea base.

---

## 11. Problemas encontrados

### AUD-001 — CRÍTICO — Inicio / Próxima edición
- **Descripción:** el requisito exige mostrar **Junio de 2027** como próxima edición; el sitio muestra «Fecha por confirmar» y advierte que junio de 2027 no debe citarse como fecha oficial.
- **Requisito:** R-IN-02, R-ED-04.
- **Reproducción:** abrir `/` o `/proxima-edicion/` y leer la tarjeta «Próxima edición».
- **Esperado:** «Junio de 2027» como próxima edición.
- **Obtenido:** «Próxima edición · fecha por confirmar», «FECHA Por confirmar» y «No hay anuncio oficial…».
- **Evidencia:** `site/index.html` líneas 829, 891, 950, 1040; `screenshots/inicio-1920x1080.png`.
- **Archivo:** `content/ediciones/ed-2027.md`, `docs/index.md`, `theme_overrides/partials/footer.html`.
- **Recomendación:** decidir formalmente entre (a) publicar junio de 2027 con fuente verificable y actualizar el contenido editorial, o (b) mantener la posición de veracidad y ajustar el requisito de aceptación. No publicar la fecha como confirmada sin fuente.

### AUD-002 — ALTO — Todo el sitio
- **Descripción:** 10 registros provisionales y 10 de demostración se publican dentro del sitio, con nombres, biografías, juegos, charlas y noticias ficticios. Están señalizados, pero siguen siendo contenido no real accesible y navegable.
- **Requisito:** R-IN-07, R-CON-01.
- **Reproducción:** abrir `/juegos/game-001/`, `/conferencias/conf-001/`, `/participantes/part-001/`, `/novedades/news-001/` o cualquier ficha `act-001`…`act-005`.
- **Esperado:** contenido de muestra aislado del sitio de producción o eliminado antes de la entrega.
- **Obtenido:** avisos «CONTENIDO DE DEMOSTRACIÓN · MUESTRA PARA ILUSTRAR EL FUNCIONAMIENTO DEL SITIO» junto a datos inventados.
- **Evidencia:** `content/*/*.md`, `site/conferencias/conf-001/index.html`.
- **Recomendación:** mover las demos a una sección `/demo/` no indexada y fuera de la navegación principal, o retirarlas; conservar hooks y suites con fixtures de prueba, no con páginas publicadas.

### AUD-003 — ALTO — `/programacion/`
- **Descripción:** el cronograma interactivo contiene únicamente 5 sesiones de la edición 2027 ficticia, con lugares explícitamente «ficticios». La edición real 2025 aparece sólo en una tabla estática, sin tarjetas enlazadas a fichas de actividad.
- **Requisito:** R-CRO-01.
- **Reproducción:** abrir `/programacion/`, sección «Programación registrada»: «5 de 5 resultados», todas con `data-edition="ed-2027"`.
- **Esperado:** cronograma con las actividades verificadas de 2025 y sus enlaces, y la demo claramente separada.
- **Obtenido:** cronograma interactivo 100% demo; fechas y lugares inventados («SÁBADO 9»).
- **Evidencia:** `screenshots/programacion-390x844.png`; inspección DOM de `.ludatam-card`.
- **Recomendación:** generar las tarjetas del cronograma desde `act-006`…`act-011` (2025) y exponer las demos tras un filtro explícito «Sólo demostración».

### AUD-004 — MEDIO — Fichas de participantes
- **Descripción:** las seis fichas tienen `<title>` genérico (`Part 001 - LUDATAM` … `Part 006 - LUDATAM`) aunque el H1 contiene el nombre real.
- **Requisito:** R-PAR-01, accesibilidad y SEO.
- **Reproducción:** abrir cualquier `/participantes/part-00X/` y comparar título de pestaña con H1.
- **Esperado:** `<title>Nombre real — LUDATAM</title>`.
- **Obtenido:** `<title>Part 00X - LUDATAM</title>`.
- **Evidencia:** `site/participantes/part-001/index.html` línea 28 y homólogos.
- **Recomendación:** definir `title` en el frontmatter de cada participante o ajustar la plantilla/hook que construye el título.

### AUD-005 — MEDIO — Fichas de juegos, participantes y actividades
- **Descripción:** campos exigidos por el requisito están ausentes o vacíos: 2/3 juegos sin imagen ni enlaces propios; 5/6 participantes sin foto; 4/11 actividades sin participantes; `conf-002` sin video (correctamente explicado). El sitio lo declara como «no informado», por lo que no hay dato falso, pero la ficha está incompleta.
- **Requisito:** R-FIC-01, R-PAR-01.
- **Reproducción:** comparar campos de `/juegos/game-002/`, `/participantes/part-003/` y `/actividades/act-007/`.
- **Esperado:** campos completos con datos verificados o estado explícito de pendiente.
- **Obtenido:** campos omitidos con nota editorial.
- **Evidencia:** `content/juegos/*.md`, `content/participantes/*.md`, `content/actividades/*.md`.
- **Recomendación:** completar con fuentes verificables antes de la entrega; si no existen, mantener el estado «pendiente» y documentarlo en la matriz de aceptación.

### AUD-006 — MEDIO — Fichas demo en pantallas estrechas
- **Descripción:** `scrollWidth=530` en `/juegos/game-001/` con `clientW=375` (y 305 a 320 px). El texto en negrita de los avisos dentro de contenedores flex no ajusta línea y queda recortado por `overflow-x:hidden`.
- **Requisito:** R-IN-05.
- **Reproducción:** abrir `game-001` a 390×844 o 320×582 y observar «no corresponde a información real».
- **Esperado:** texto legible y sin desbordamiento horizontal.
- **Obtenido:** contenido cortado fuera del viewport.
- **Evidencia:** `logs/metricas-responsive.txt`; `screenshots/inicio-360x800.png` (contexto de resolución).
- **Recomendación:** `min-width: 0` en los hijos flex y `overflow-wrap: anywhere` en `.ludatam-notice em`.

### AUD-007 — BAJO — `/index.html`
- **Descripción:** la página de Inicio no incluye el enlace de salto «Saltar a contenido» (`.md-skip`), presente en las otras 39 páginas.
- **Requisito:** R-ACC-01.
- **Reproducción:** buscar `.md-skip` en `site/index.html` frente a cualquier otra página.
- **Esperado:** mismo mecanismo de salto en todas las páginas.
- **Obtenido:** primer Tab lleva directamente al logotipo.
- **Recomendación:** añadir el enlace de salto a la plantilla de Inicio.

### AUD-008 — BAJO — CMS
- **Descripción:** la ruta directa `/admin/#/media` responde «No encontrado»; la biblioteca sólo se abre mediante el botón «Medios».
- **Requisito:** usabilidad del CMS.
- **Reproducción:** navegar directamente a esa URL.
- **Esperado:** abrir la biblioteca de medios.
- **Recomendación:** añadir redirección/enrutado para `#/media`.

### AUD-009 — MEJORA — `/programacion/`
- **Descripción:** no hay opción de agenda ni exportación `.ics` de las sesiones.
- **Requisito:** funcionalidades interactivas previstas en el plan de auditoría.
- **Recomendación:** generar un `.ics` con las sesiones verificadas de 2025, con fuente y estado.

---

## 12. Evidencias

Todas las evidencias están en `F:\LUDATAM\EVIDENCIAS-AUDITORIA\`.

- `screenshots/inicio-1920x1080.png`, `inicio-1440x900.png`, `inicio-1280x720.png`, `inicio-1024x768.png`, `inicio-768x1024.png`, `inicio-390x844.png`, `inicio-360x800.png`.
- `screenshots/catalogo-390x844.png`, `catalogo-1920x1080.png`, `programacion-390x844.png`.
- `screenshots/menu-movil-320x582.png`, `menu-abierto-320.png`, `agente-panel-320.png`, `cms-login-320.png`.
- `logs/*.log`: salida íntegra de las 9 suites/procedimientos.
- `logs/enlaces-internos.txt`, `rutas-publicas.txt`, `metricas-responsive.txt`, `filtros-y-cms.txt`, `agente-ia.txt`.
- Línea base de integridad: `C:\Users\Juan\AppData\Local\Temp\opencode\audit-baseline.txt` (448 hashes SHA256).

**Integridad del proyecto:** cotejo SHA256 final de los **448 archivos** de la línea base: **0 modificados, 0 ausentes**. Los tests ejecutan builds, pero no alteraron ningún archivo. Los únicos elementos nuevos son este informe y `EVIDENCIAS-AUDITORIA/`. Detalle en `../EVIDENCIAS-AUDITORIA/logs/integridad-sha256.txt`.

---

## 13. Limitaciones

1. El agente IA no pudo evaluarse en modo operativo porque no hay clave OpenAI y estaba prohibido configurarla o realizar llamadas pagas.
2. No se realizó una nueva consulta a fuentes externas; la discrepancia de junio de 2027 se documenta según el propio contenido del sitio y sus fuentes citadas.
3. No se escribieron registros reales en el CMS; las pruebas de escritura corresponden sólo a `test-fase7` y fueron limpiadas por la suite.
4. `browser.network.list` falló en un intento con un error de serialización; se sustituyó por inspección de DOM, consola y endpoints HTTP.
5. Chrome headless en modo directo se colgó; las capturas a resolución exacta se obtuvieron con el iframe del navegador integrado y se validaron por cabecera PNG.
6. `audit_phase5.py` falla por un `PermissionError` preexistente al intentar abrir `docs\admin` como archivo; se conserva el fallo sin corregirlo, conforme a la restricción de auditoría.

---

## 14. Veredicto

**NO ACEPTAR en el estado actual.**

- **Aceptable:** arquitectura, build, navegación, enlaces, filtros, búsqueda, CMS local y degradación del asistente; suites en verde.
- **No aceptable:** incumplimiento del requisito de «Junio de 2027» como próxima edición (AUD-001), publicación de contenido ficticio (AUD-002) y cronograma interactivo formado sólo por sesiones ficticias (AUD-003).

La aprobación debe condicionarse a la resolución de los hallazgos CRÍTICO y ALTO y a la validación de los MEDIO, con una nueva pasada funcional sobre las mismas 40 rutas y resoluciones.

---

## 15. Próxima fase recomendada

1. **Decisión editorial formal (bloqueante):** confirmar o corregir el requisito de junio de 2027 con una fuente verificable; actualizar `ed-2027.md`, Inicio, pie y avisos en consecuencia.
2. **Saneamiento de demos:** retirar o aislar los 10 registros demostrativos del sitio público; dejar las demos sólo en fixtures de tests.
3. **Cronograma real:** generar tarjetas de las actividades verificadas de 2025 con día, hora, lugar, descripción, participantes y enlaces; separar la demo.
4. **Correcciones menores:** títulos de participantes, campos incompletos, `overflow-wrap`, `.md-skip` en Inicio y ruta `#/media`.
5. **Reauditoría:** repetir recorrido de 40 rutas, 8 resoluciones, CMS, IA y 9 suites; comparar con esta línea base.
6. **Habilitación IA (fuera de esta auditoría):** configurar backend con clave bajo responsabilidad del propietario y validar respuestas con fuentes, sin datos personales.

> Nota de integridad: el cotejo SHA256 final confirmó 448/448 archivos idénticos a la línea base (0 modificados, 0 ausentes). El único cambio intencional en el árbol del proyecto es la incorporación de este informe y de `EVIDENCIAS-AUDITORIA/`.
