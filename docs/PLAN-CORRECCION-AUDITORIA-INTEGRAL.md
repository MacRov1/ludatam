# Plan de Corrección de la Auditoría Integral — LUDATAM

**Fecha del análisis:** 21 de noviembre de 2026  
**Informe de origen:** `docs/INFORME-AUDITORIA-INTEGRAL-ACEPTACION.md`  
**Naturaleza del documento:** exclusivamente análisis y planificación.  
**Estado:** **PENDIENTE DE AUTORIZACIÓN. NO SE HA COMENZADO LA IMPLEMENTACIÓN.**

> Este documento es el único archivo nuevo creado en esta fase. No se modificó código, contenido, configuración, datos del CMS, tests ni ningún otro archivo del proyecto. No se activaron servicios externos ni OpenAI.

---

## 1. Resumen de los problemas

| ID | Severidad | Problema | Causa técnica raíz encontrada |
|---|---|---|---|
| AUD-001 | CRÍTICO | El Inicio y las páginas relacionadas no presentan **Junio de 2027** como próxima edición; muestran «Fecha por confirmar» y advierten que junio de 2027 no es oficial. | Redacción editorial de `docs/index.md`, `docs/proxima-edicion.md`, `docs/ediciones.md`, `docs/novedades.md`, `docs/ediciones-anteriores.md` y `theme_overrides/partials/footer.html`, coherente con `content/ediciones/ed-2027.md` (`date` ausente, `demo: true`, `provisional: true`, `estado_editorial: pendiente`). No es un fallo de render. |
| AUD-002 | ALTO | 10 registros `provisional: true` / `demo: true` con datos ficticios están publicados y navegables. | `hooks/ludatam.py::is_public_record()` (líneas 123–139) devuelve `True` para estado `no_verificado` cuando `demo: true`. Los 10 registros tienen `demo: true`, por lo que pasan el filtro de catálogos, fichas, relaciones, búsqueda y CMS. |
| AUD-003 | ALTO | El cronograma interactivo contiene 5 sesiones ficticias de 2027; las 6 actividades reales de 2025 sólo están en una tabla estática. | `hooks/ludatam.py::_render_schedule()` (líneas 857–863) sólo incluye actividades con `schedule_date` **y** público. Las 6 actividades de 2025 no declaran `schedule_date`; las 5 de 2027 sí (`2027-10-09`) y son públicas por `demo: true`. Resultado: 5/5 tarjetas ficticias, 0/6 reales. |

**Conclusión del análisis:** los tres problemas son de **gobernanza editorial y de reglas de publicación**, no de infraestructura. La arquitectura actual (front matter + hook + CMS Decap) ya dispone de los campos necesarios (`estado_editorial`, `provisional`, `demo`, `schedule_date`) para resolverlos sin reconstruir el CMS ni el cronograma.

**Riesgo transversal:** las suites `test_phase5.py`, `test_phase6.py` y `test_phase8.py` **afirman explícitamente** que los 10 registros demo deben estar visibles y que el cronograma debe tener 5 sesiones de octubre de 2027. Cualquier corrección real hará que esos tests fallen hasta que sus expectativas se actualicen (esto debe autorizarse por separado). Hoy los tests pasan *porque validan el estado observado*, no porque validen el requisito de aceptación.

---

## 2. Inventario de los 10 registros ficticios

Inventario obtenido por lectura directa de los 26 registros de `content/` y verificación de las 40 páginas generadas en `site/`. Los 10 registros tienen simultáneamente `provisional: true` y `demo: true`.

| ID | Tipo de contenido | Nombre | Archivo | Estado actual | Información ficticia | Visible públicamente |
|---|---|---|---|---|---|---|
| `ed-2027` | Edición | LUDATAM 2027 | `content/ediciones/ed-2027.md` | `estado_editorial: pendiente`, `provisional: true`, `demo: true`, sin `date` | No hay fecha, sede, convocatoria ni programa reales. Texto aclara que junio de 2027 es tentativo. Es la «próxima edición» del sitio. | **Sí**: `/ediciones/ed-2027/`, `/ediciones/`, `/proxima-edicion/`, `/catalogo-juegos/`, `/actividades/`, `/conferencias/`, `/novedades/`, `/programacion/`. |
| `game-001` | Juego | Juego de Estrategia Lúdica | `content/juegos/game-001.md` | `provisional: true`, `demo: true` (estado derivado `no_verificado`) | Reglas, equipo «Equipo de demostración (ficticio)», institución ficticia, enlace `https://example.com/juego-estrategia-ludica`, imagen `demo-juego.svg`. | **Sí**: `/juegos/game-001/`, `/catalogo-juegos/`, `/ediciones/ed-2027/`. |
| `part-001` | Participante | María González | `content/participantes/part-001.md` | `provisional: true`, `demo: true` | Biografía, título, afiliación «Universidad Nacional de Buenos Aires» (no verificada en fuentes), foto `demo-avatar.svg`. | **Sí**: `/participantes/part-001/`, `/participantes/`, las 5 actividades demo, `/conferencias/conf-001/`, `/programacion/`. |
| `act-001` | Actividad | Taller de Juegos Cooperativos | `content/actividades/act-001.md` | `provisional: true`, `demo: true` | Fecha `2027-10-09`, 09:00–10:30, sala «de demostración (ficticia)», participante ficticio. | **Sí**: `/actividades/act-001/`, `/actividades/`, `/programacion/`, `/participantes/part-001/`, `/ediciones/ed-2027/`. |
| `act-002` | Actividad | Apertura y bienvenida | `content/actividades/act-002.md` | `provisional: true`, `demo: true` | `2027-10-09`, 08:30–09:00, «Aula magna (ficticia)», participante ficticio. | **Sí**: mismos contextos que `act-001`. |
| `act-003` | Actividad | Conferencia magistral de apertura | `content/actividades/act-003.md` | `provisional: true`, `demo: true` | `2027-10-09`, 11:00–11:45, lugar ficticio, conferencia ficticia. | **Sí**: mismos contextos que `act-001`. |
| `act-004` | Actividad | Muestra de juegos de mesa | `content/actividades/act-004.md` | `provisional: true`, `demo: true` | `2027-10-09`, 12:00–13:30, «Salón de muestras (ficticio)». | **Sí**: mismos contextos que `act-001`. |
| `act-005` | Actividad | Cierre y devolución de la jornada | `content/actividades/act-005.md` | `provisional: true`, `demo: true` | `2027-10-09`, 17:00–17:30, lugar ficticio. | **Sí**: mismos contextos que `act-001`. |
| `conf-001` | Conferencia | Conferencia Magna: El Valor del Juego en la Educación | `content/conferencias/conf-001.md` | `provisional: true`, `demo: true` | Ponente «Dra. María González» (ficticia), video `youtube.com/watch?v=aqz-KE-bpKQ` (video genérico no relacionado con LUDATAM), temas inventados. | **Sí**: `/conferencias/conf-001/`, `/conferencias/`, `/participantes/part-001/`, `/ediciones/ed-2027/`. |
| `news-001` | Novedad | Próxima edición de LUDATAM: junio de 2027 aún sin confirmar | `content/novedades/news-001.md` | `estado_editorial: no_verificado`, `provisional: true`, `demo: true`, `date: 2026-11-10` | Nota de demostración con fecha de publicación inventada que simula un comunicado. El cuerpo advierte que no es oficial. | **Sí**: `/novedades/news-001/`, `/novedades/`, `/ediciones/ed-2027/`. |

### 2.1 Análisis individual y acción recomendada

| ID | Imagen ficticia | Fecha inventada | Enlace ficticio | Descripción inventada | Asociación incorrecta | Acción recomendada |
|---|---|---|---|---|---|---|
| `ed-2027` | No | No (`date` ausente; se menciona junio como tentativo) | No | Sí, texto de estado | Es la edición «próxima»; no es incorrecta, pero está marcada como demo | **Mantener publicado** como ficha de próxima edición, pero **retirar la marca `demo`** del registro editorial si se decide que la próxima edición es información del proyecto (no una demo). Si se mantiene como demo, debe dejar de ser la tarjeta principal de «próxima edición». |
| `game-001` | Sí (`demo-juego.svg`) | No | Sí (`example.com`) | Sí | Asociado a `ed-2027` | **Ocultar del sitio público** (mantener en `content/` y CMS con `demo: true`, `estado_editorial: no_verificado`) o **convertir en demo aislada** fuera de navegación. No eliminar sin autorización. |
| `part-001` | Sí (`demo-avatar.svg`) | No | No | Sí | Referenciado por 6 registros demo | **Ocultar del sitio público**; el resto de demos perdería su participante (correcto, porque es ficticio). |
| `act-001` … `act-005` | No | Sí (`2027-10-09`) | No | Sí | Todas a `ed-2027` y a `part-001` | **Ocultar del cronograma y del catálogo público**. Conservar en CMS como demostración. Son la causa directa de AUD-003. |
| `conf-001` | No | No | Sí (video genérico de YouTube) | Sí | A `ed-2027` y `part-001` | **Ocultar del sitio público**. El video incrustado no corresponde a LUDATAM; es el riesgo más alto de confusión. |
| `news-001` | No | Sí (`2026-11-10`) | No | Sí | A `ed-2027` | **Ocultar del sitio público**; mantener como demo en CMS o sustituir por una novedad real cuando exista anuncio verificable. |

### 2.2 Dónde aparecen (verificado en `site/`)

- **Páginas públicas:** los 10 IDs se referencian en 12 de las 40 páginas HTML. Concentración principal: `/actividades/` (11 referencias a `ed-2027`), `/programacion/` (6), `/catalogo-juegos/` (3), `/ediciones/` (3), `/novedades/` (4), `/participantes/` (3).
- **Búsqueda global de MkDocs:** el índice se construye sobre el HTML publicado, por lo que los términos de los registros demo («María González», «Juego de Estrategia Lúdica», «Aula magna», etc.) hoy son encontrables. Al ocultar las fichas y tarjetas, el índice dejará de devolverlos (verificar con búsqueda real).
- **Agente IA:** no hay IDs hardcodeados en `backend/`; `backend/knowledge.py` deriva el índice de `content/` reutilizando `hooks/ludatam.py` y expone un campo de confianza. `backend/agent.py` (líneas 52–57) ya instruye: «El contenido PROVISIONAL o de DEMOSTRACIÓN nunca es oficial» y advierte de la inconsistencia entre junio y octubre de 2027. Hoy el agente está desactivado; cuando se active, **debe** seguir marcando estos registros como demostración o, preferiblemente, no recuperarlos como información oficial. No se activó ni modificó.
- **CMS:** los 10 registros son visibles y editables en Decap. Las 6 colecciones (`ediciones`, `juegos`, `participantes`, `actividades`, `conferencias`, `novedades`) ya incluyen los campos `provisional`, `demo` y `estado_editorial` con las opciones `confirmado`, `historico`, `pendiente`, `no_verificado`. **No hace falta reconstruir el CMS.**

### 2.3 Estrategia editorial común (recomendada)

Aprovechar el esquema existente, sin nuevos campos ni migraciones:

| Situación | `estado_editorial` | `provisional` | `demo` | Resultado en `is_public_record()` |
|---|---|---|---|---|
| Dato verificado | `confirmado` o `historico` | `false` | `false` | Público |
| Próxima edición prevista, sin anuncio oficial | `pendiente` | `true` | `false` | Público con aviso honesto; **sin datos inventados** |
| Demo académica aislada (opcional) | `no_verificado` | `true` | `true` | Público sólo dentro de una sección de demostración explícita |
| Borrador / pendiente de verificación (equivalente a «no publicado») | `no_verificado` | `true` | **`false`** | **Oculto**: la ficha muestra aviso de no publicación y no aparece en catálogos, programación, relaciones ni búsqueda |

Punto crítico: **en el código actual, `no_verificado` + `demo: true` sigue siendo público**. Por tanto, ocultar los 9 registros que deben retirarse exige poner `demo: false` (o eliminar la marca) además de `estado_editorial: no_verificado`. Cambiar sólo `estado_editorial` **no basta**. Esta es la decisión central de AUD-002.

Si se desea conservar demos visibles para fines académicos, la alternativa segura es añadir una configuración explícita en el hook (por ejemplo, una sección `/demo/` con su propio catálogo) en lugar de mezclarlas con el contenido institucional. Esa alternativa sí implica un cambio de código pequeño y debe evaluarse en la fase de implementación; **no se recomienda como primera opción** porque el requisito de aceptación pide que no se presenten datos ficticios como reales.

---

## 3. Análisis detallado de AUD-001 — Próxima edición Junio de 2027

### 3.1 Estado real

| Superficie | Texto actual | Problema |
|---|---|---|
| `docs/index.md` línea 3 (meta `description`) | «Próxima edición sin fecha confirmada» | No menciona junio de 2027. |
| `docs/index.md` línea 25 (hero facts) | `<strong>?</strong> Próxima edición · Fecha por confirmar` | Incumple presentación de junio de 2027. |
| `docs/index.md` líneas 83–89 (línea de tiempo) | «Próxima edición · sin fecha confirmada» + «Junio de 2027 es una referencia no confirmada… y no debe citarse como fecha oficial» | Menciona junio, pero lo descalifica. |
| `docs/index.md` línea 107 (tarjeta Ediciones) | «todavía sin fecha confirmada» | Contradice el requisito. |
| `docs/index.md` líneas 145–147 (CTA final) | `<h2>Fecha por confirmar</h2>` | Incumple presentación. |
| `theme_overrides/partials/footer.html` líneas 33 y 51 | «Próxima edición — por confirmar» / «Próxima edición — fecha por confirmar» | Contradicción global en las 40 páginas. |
| `docs/proxima-edicion.md` líneas 10, 13, 25, 31 | «No hay anuncio oficial…», «Fecha: Por confirmar», «no debe citarse como confirmada» | Página dedicada a la próxima edición sin la fecha del requisito. |
| `docs/ediciones.md` línea 17 | «sin fecha, sede ni programa confirmados… no confirmada» | Coherente con veracidad, incoherente con el requisito. |
| `docs/novedades.md` líneas 18–19, 54 | «Sin fecha confirmada… fecha tentativa, marcada como no confirmada» |Ídem. |
| `docs/ediciones-anteriores.md` línea 48 | «Fecha por confirmar» | Ídem. |
| `content/ediciones/ed-2027.md` líneas 5, 9, 15, 24, 35 | `description` y cuerpo con «junio de 2027 … tentativa y no confirmada»; sin `date` | El dato fuente existe, pero se presenta como no utilizable. |
| `content/novedades/news-001.md` | Título «junio de 2027 aún sin confirmar» | Refuerza la descalificación (además es demo). |
| `scripts/test_phase8.py` línea 77 | Verifica sólo que el texto «junio de 2027» **exista** en `ed-2027.md` | Los tests pasan aunque la interfaz diga «por confirmar». |
| `backend/agent.py` líneas 54–57 | «Existe una inconsistencia documentada (junio vs. octubre); no elijas una fecha» | Si se corrige el cronograma (AUD-003), esta regla queda obsoleta y debe revisarse. |
| SEO / metadatos | `site/index.html` línea 9, `proxima-edicion` meta description, `ed-2027` meta description | Todos repiten «sin fecha confirmada»; no hay datos estructurados `ld+json` (verificado: 0 bloques). No hay `og:` ni `twitter:`. |

### 3.2 Distinción requerida

| Categoría | Qué es | Estado |
|---|---|---|
| **Requisito de presentación del proyecto** | La próxima edición debe mostrarse como **Junio de 2027**. | Es lo que hay que implementar. |
| **Información confirmada por fuentes oficiales** | Sólo la Edición Cero, viernes 13 de junio de 2025, UNQ (nota del 09/06/2025). Edición 2027: no hay anuncio oficial de fecha, sede ni programa. | No debe afirmarse lo contrario. |
| **Información prevista / planificada** | «Junio de 2027» como referencia de planificación ya presente en los registros del sitio. | Debe poder mostrarse **sin** afirmar que está confirmada. |

### 3.3 Redacción propuesta (sin confirmación inventada)

Texto sugerido para el hero, la línea de tiempo y el CTA del Inicio:

> **Próxima edición · junio de 2027 (fecha prevista)**  
> La próxima edición de LUDATAM está prevista para **junio de 2027**. Es una fecha planificada: la fecha definitiva, la sede y el programa se publicarán cuando exista un anuncio oficial verificable.

For `docs/proxima-edicion.md`, tarjeta de datos:

> **Fecha prevista:** junio de 2027 · **Estado:** pendiente de confirmación oficial · **Sede y programa:** por confirmar

Formula de seguridad: **«junio de 2027» siempre acompañado de «prevista» o «planificada» y de «pendiente de confirmación oficial»**. Nunca «confirmada», «fecha oficial» ni «anunciada». Esto cumple el requisito de visibilidad sin inventar respaldo.

### 3.4 Coherencia entre sitio, CMS y agente

- Hoy **sí hay contradicción**: el CMS ofrece un campo `date` con hint «Solo completar con una fecha oficial…», pero la fecha del requisito no se muestra en la interfaz; el agente IA dice explícitamente que no elija fecha. Tras la corrección, los tres deben decir lo mismo: *junio de 2027, prevista, pendiente de confirmación oficial*.
- **No se recomienda** escribir `date: 2027-06` en `ed-2027.md` si el campo se interpreta como fecha oficial: el propio hint del CMS y `test_phase8.py` (que exige `ed-2025` sin `date`) tratan `date` como dato confirmado. Alternativas seguras: (a) añadir un campo `fecha_prevista` nuevo al esquema CMS (cambio pequeno, requiere autorización), o (b) mantener `date` vacío y poner la redacción prevista en `description`/cuerpo y en las páginas `docs/`. **La opción (b) es la menos invasiva y la recomendada para esta fase.**
- El video/las actividades de octubre de 2027 deben resolverse en AUD-003; si se ocultan, desaparece la inconsistencia junio/octubre que hoy documenta `backend/agent.py`.

---

## 4. Análisis detallado de AUD-002 — Gestión de los registros ficticios

### 4.1 Mecanismo exacto

`hooks/ludatam.py`:

- `editorial_state(meta)` → usa `estado_editorial`; si no está, deriva `no_verificado` de `demo` o `provisional`.
- `is_public_record(meta)` → `confirmado`/`historico`/`pendiente` → `True`; `no_verificado` → `return bool(meta.get("demo"))`.
- `is_public_record()` se aplica en: catálogos (línea 651), relaciones (443, 466, 475), programación (861), fichas individuales (994) y, por derivación, en el índice de búsqueda y en el conocimiento del agente.

Los 9 registros distintos de `ed-2027` no declaran `estado_editorial`, por lo que se deriva `no_verificado`, pero tienen `demo: true` → **públicos**. `news-001` declara `no_verificado` y también `demo: true` → público.

### 4.2 Riesgo específico por registro

| Riesgo | Registros afectados | Por qué |
|---|---|---|
| Identidad falsa atribuida a una persona real inexistente | `part-001`, `conf-001` | «Dra. María González» con biografía, título y foto sintéticos; el video genérico de YouTube refuerza la apariencia de conferencia real. |
| Enlaces externos engañosos | `game-001` (`example.com`), `conf-001` (YouTube) | Dominios ajenos al proyecto presentados como recursos propios. |
| Fechas falsas como oficiales | `act-001`…`act-005` (`2027-10-09`), `news-001` (`2026-11-10`) | El cronograma muestra «SÁBADO 9 · octubre 2027» con apariencia de programación real. |
| Contradicción con junio de 2027 | `act-001`…`act-005`, `ed-2027` | Octubre vs. junio; ya documentado en `backend/agent.py`. |
| Imágenes ficticias indexadas | `game-001`, `part-001` | `demo-juego.svg`, `demo-avatar.svg` en la biblioteca de medios y en el HTML público. |

### 4.3 Estrategia recomendada

**Opción recomendada (A): ocultar por estado, conservar en CMS.**

1. En los 9 registros distintos de `ed-2027`: dejar `estado_editorial: no_verificado`, `provisional: true` y poner `demo: false` (o quitar la clave). Con la lógica actual eso los oculta de catálogos, fichas, programación, relaciones y búsqueda.
2. En `ed-2027`: quitar `demo: true` y mantener `estado_editorial: pendiente`, `provisional: true`. Así la ficha de próxima edición sigue publicándose con aviso honesto y deja de ser «una demostración».
3. No borrar archivos de `content/` ni imágenes de `docs/assets/images/`. No tocar la biblioteca de medios del CMS.
4. Documentar en `observaciones_editoriales` de cada registro el motivo del ocultamiento y la fecha de la decisión.

**Opción alternativa (B): sección de demostración aislada.** Si se considera valioso conservar las demos visibles, añadir una ruta `/demo/` con catálogo propio y excluirlas de la navegación principal, del índice de búsqueda y del conocimiento oficial del agente. Requiere cambiar el hook y/o la configuración de catálogos; mayor riesgo y más trabajo. **No recomendada como primera línea de acción.**

**Decisión que NO se recomienda:** eliminar los 10 registros. Las suites y la documentación académica del proyecto los usan como fixtures; eliminarlos sin autorización rompe la trazabilidad y no es necesario para cumplir el requisito.

### 4.4 CMS

- El CMS **ya permite** gestionar los estados: los 6 *collections* incluyen `provisional`, `demo` y `estado_editorial` con las cuatro opciones. El valor `no_verificado` está rotulado «No verificado (no se publica)», con la salvedad «salvo demostración académica explícita».
- **No existe** un campo `publicado: true/false` ni un estado «borrador» explícito. Se propone usar `no_verificado` + `demo: false` como equivalente operativo de «borrador/no publicado», sin ampliar el esquema.
- Riesgo de usability: el CMS no muestra una vista previa del estado resultante; el editor debe entender que `demo: true` **fuerza publicación**. Debe documentarse en el `hint` del campo `demo` (cambio de texto en `admin/config.yml`, no de estructura). Esto se propone como mejora menor dentro de la fase 2, no como reconstrucción.

---

## 5. Análisis detallado de AUD-003 — Cronograma

### 5.1 Datos actuales

| Grupo | Registros | `schedule_date` | Horarios | Lugar | Participantes | Estado |
|---|---|---|---|---|---|---|
| Reales 2025 | `act-006`, `act-007`, `act-008`, `act-009`, `act-010`, `act-011` | **Ausente en los 6** | 09:00, 10:00, 14:00–16:00, 16:00, sin hora, 18:00 | Espacio Madres y Abuelas de Plaza de Mayo (UNQ), real | `part-002`, `part-003`, `part-006`, `part-004`, `part-005`; 3 sin participantes | `confirmado`, fuente UNQ 09/06/2025 |
| Demo 2027 | `act-001`…`act-005` | `2027-10-09` (los 5) | 08:30, 09:00, 11:00, 12:00, 17:00 | «(ficticio)» en los 5 | `part-001` (ficticio) | `demo: true`, `provisional: true` |

`docs/programacion.md` contiene, además, una tabla estática con el programa oficial de 2025 (líneas 14–20) y un texto que advierte que las sesiones interactivas son ficticias (línea 43). Esa tabla es hoy la **única** representación navegable de las actividades reales.

### 5.2 Comportamiento correcto esperado

1. El cronograma interactivo debe generarse desde las **6 actividades reales de 2025**, con `schedule_date: "2025-06-13"`.
2. Cada tarjeta debe enlazar a su ficha `/actividades/act-00X/`, mostrar día/hora, lugar, descripción, tipo y participantes enlazados cuando existan.
3. Debe conservarse el “programa oficial” como resumen con fuente, pero sin duplicar detalle: idealmente generarlo desde los mismos 6 registros o dejar la tabla como transcripción breve y las tarjetas como vista canónica.
4. Los filtros de edición y tipo y el buscador deben seguir funcionando (ya implementados en `_render_schedule`, líneas 871–896 y en el JS de catálogos).
5. Las 5 sesiones de 2027 no deben aparecer como oficiales. Si se ocultan (AUD-002), desaparecen del cronograma automáticamente.
6. Cuando exista programación 2027 real, basta crear actividades con `schedule_date` y `estado_editorial: pendiente`/`confirmado` desde el CMS; el hook las incluirá sin cambios de código.
7. No duplicar conferencias: `conf-002` ya está vinculada al bloque de 14:00–16:00 de 2025 y debe seguir apareciendo como conferencia, no como sesión duplicada del cronograma.

### 5.3 Solución técnica recomendada (reutiliza la arquitectura)

**Cambios de datos (en la fase de implementación, con autorización):**

- Añadir `schedule_date: "2025-06-13"` a `act-006`…`act-011`.
- Completar `end_time` sólo donde la fuente lo indique (`act-008`: 16:00). No inventar horarios para `act-010`; mantener el texto «a continuación de «Herencias»» que ya figura en su descripción.

**Cambio mínimo de código en `hooks/ludatam.py::_render_schedule()`:**

- Ajustar `sort_key` para que una actividad sin `start_time` se ordene **después** de las que sí lo tienen en el mismo día (por ejemplo, usando `"99:99"` como valor de fallback), de modo que `act-010` quede entre las 16:00 y las 18:00 tal como indica la fuente.
- No es necesario reescribir el render de tarjetas: ya muestra día, hora, tipo, lugar, duración, descripción, participantes enlazados, filtros, contador y estado vacío.
- Opcional: añadir un `data-demo` a las tarjetas para soportar un futuro filtro «Sólo demostración» si se adopta la opción B de AUD-002.

**Cambio editorial en `docs/programacion.md`:**

- Sustituir el texto de «Contenido de demostración» por una nota de estado: «La programación de la edición 2027 se publicará cuando exista un anuncio oficial; la fecha prevista es junio de 2027».
- Mantener la tabla de 2025 como resumen verificado con su fuente, o generarla desde los registros, según se decida en la implementación; en cualquier caso, **una sola fuente de verdad** (`content/actividades/`).

**Atención a `conf-002`:** no crear una sesión clonada en el cronograma. La tarjeta de `act-008` debe enlazar a la ficha de actividad; la conferencia sigue en `/conferencias/` con su propia ficha.

---

## 6. Impacto en el resto del sitio

| Superficie | Impacto de AUD-001 | Impacto de AUD-002 | Impacto de AUD-003 | Riesgo de inconsistencia |
|---|---|---|---|---|
| Inicio | Alto: es el incumplimiento visible | Medio: tarjetas y timeline muestran demo | Bajo | Si se muestra junio en el hero pero el footer sigue «por confirmar», contradicción. |
| Ediciones / Próxima edición | Alto | Alto: `ed-2027` es demo | Medio | Quitar `demo` a `ed-2027` cambia el distintivo visual; hay que revisar textos y tests. |
| Catálogo de juegos | Medio (filtro ed-2027) | Alto: 1 de 3 juegos es demo; al ocultarlo quedan 2 | Bajo | El contador pasa de «3 de 3» a «2 de 2»; los tests que esperan 3 fallarán. |
| Juegos (fichas) | Bajo | Alto: `game-001` desaparece | — | Enlaces desde `ed-2027` y catálogo deben desaparecer juntos. |
| Participantes | Bajo | Alto: `part-001` desaparece; 5 sesiones demo pierden enlace | Medio | Si se ocultan las actividades antes que el participante, quedarán referencias rotas temporalmente. |
| Actividades | Bajo | Alto: 5 de 11 son demo | Alto: las 6 reales pasan al cronograma | Ejecutar en orden atómico: datos + build, sin dejar estado intermedio publicado. |
| Conferencias | Bajo | Alto: `conf-001` desaparece | Medio: `conf-002` debe seguir vinculada a 2025 | No eliminar `conf-002`; su falta de `video_url` es correcta y está documentada. |
| Cronograma | Medio (octubre vs. junio) | Alto | Alto | El cambio de 5 sesiones a 6 altera contadores, orden y textos de tests. |
| Novedades | Medio | Alto: `news-001` desaparece | Bajo | Quedará `news-002` como única novedad real; actualizar texto «Últimas novedades». |
| CMS | Medio: hint de `date` | Alto: cambiar marcas en 10 registros | Medio: añadir `schedule_date` a 6 actividades | No cambiar esquema; solo valores y textos de ayuda. |
| Agente IA | Alto: regla 6 sobre junio/octubre | Alto: Índice derivado de `content/` | Alto | Tras la corrección, actualizar `backend/agent.py` para eliminar la inconsistencia y no citar demos como oficiales. Sin activar OpenAI. |
| Búsqueda | Medio | Alto: términos demo dejan de indexarse | Medio: nuevas fechas/actividades se indexan | Verificar búsqueda real tras el rebuild. |
| Navegación / enlaces | Bajo | Medio: ~30 referencias internas desaparecen | Bajo | Volver a auditar enlaces rotos (hoy 0). |
| SEO / metadatos | Alto: meta description del Inicio y de ediciones/proxima | Alto: descripciones de fichas demo | Medio: descripción de `/programacion/` | Revisar los 40 `<meta name="description">` y títulos; no hay `ld+json`. |
| Responsive | Ninguno | Medio: desaparece el overflow de las fichas demo (AUD-006) | Bajo | Revalidar a 320/390 px con el nuevo cronograma de 6 tarjetas. |

**Regla de oro:** los tres problemas están acoplados por `ed-2027` y `part-001`. Deben corregirse en una sola rama lógica y con un único rebuild+verificación, nunca de forma aislada, para no publicar estados intermedios (por ejemplo, un cronograma sin participantes o una edición 2027 sin ficha).

---

## 7. Solución técnica recomendada (síntesis)

1. **Gobernanza de estados:** usar `estado_editorial` + `demo` + `provisional` ya existentes. `no_verificado` + `demo: false` = oculto. `pendiente` = público con aviso honesto. Sin cambios de esquema.
2. **Junio 2027 como fecha prevista:** redacción uniforme en fuente (`ed-2027.md`), Inicio, pié, próxima edición, ediciones y novedades; `date` sigue vacío; metadescripción actualizada. Sin campos nuevos.
3. **Cronograma desde datos reales:** `schedule_date: 2025-06-13` en las 6 actividades reales; ajuste mínimo del ordenamiento en `_render_schedule`; ocultamiento de las 5 sesiones demo; tabla estática convertida en resumen con fuente o generada desde los mismos registros.
4. **Agente:** actualizar la regla 6 de `backend/agent.py` y cualquier texto que ainda hable de octubre de 2027; el conocimiento ya se deriva de `content/`, por lo que no hay índice manual que rehacer. **No activar OpenAI.**
5. **Tests:** actualizar expectativas de `test_phase5.py`, `test_phase6.py` y `test_phase8.py` para que validen el nuevo estado deseado (no el anterior). Esto requiere autorización explícita porque la fase actual prohíbe modificar tests.

---

## 8. Fases de implementación propuestas

### Fase 1 — Decisión editorial y base de datos (bloqueante)

- **Objetivo:** fijar la redacción de junio de 2027 y el criterio de publicación.
- **Problemas:** AUD-001, AUD-002.
- **Archivos probables:** `content/ediciones/ed-2027.md`, `docs/index.md`, `docs/proxima-edicion.md`, `docs/ediciones.md`, `docs/novedades.md`, `docs/ediciones-anteriores.md`, `theme_overrides/partials/footer.html`, `admin/config.yml` (sólo `hint`s).
- **Riesgos:** redacción que parezca confirmación; olvidar el footer o las meta descripciones.
- **Dependencias:** decisión formal del propietario del proyecto.
- **Tests:** `mkdocs build`, `test_phase8.py`, auditoría manual de textos en las 40 rutas.
- **Aceptación:** «junio de 2027» visible en Inicio, próxima edición, ediciones, novedades y footer; siempre con «prevista/planificada» y «pendiente de confirmación oficial»; 0 textos «fecha por confirmar» referidos a 2027; metadescripción corregida.

### Fase 2 — Gobernanza de los 10 registros

- **Objetivo:** retirar datos ficticios del sitio público sin borrarlos.
- **Problemas:** AUD-002.
- **Archivos probables:** los 10 archivos de `content/` listados en la sección 2; `hooks/ludatam.py` (sólo si se decide aislar demos); `scripts/test_phase5.py`, `scripts/test_phase6.py`, `scripts/test_phase8.py` (expectativas).
- **Cambios:** `demo: false` en 9 registros; `demo: false` y `estado_editorial: pendiente` en `ed-2027`; `observaciones_editoriales` actualizadas; tests ajustados.
- **Riesgos:** efectos en cascada de relaciones; filas del catálogo con contadores nuevos; tests antiguos en rojo hasta actualizarse; búsqueda que aún indexe HTML viejo si no se reconstruye.
- **Dependencias:** Fase 1 (para no dejar `ed-2027` sin texto de próxima edición).
- **Tests:** `validate_contents.py`, `test_phase5.py`, `test_phase6.py`, `test_phase8.py`, auditoría de enlaces y búsqueda real.
- **Aceptación:** 0 registros demo públicos; búsqueda no devuelve «María González», «Juego de Estrategia Lúdica» ni «Aula magna (ficticia)»; CMS sigue mostrando los 10 registros editables; ningún archivo eliminado.

### Fase 3 — Cronograma real de 2025

- **Objetivo:** 6 sesiones reales en el cronograma interactivo, filtros operativos, sin sesiones ficticias.
- **Problemas:** AUD-003.
- **Archivos probables:** `content/actividades/act-006.md` … `act-011.md`, `hooks/ludatam.py` (`_render_schedule`), `docs/programacion.md`, `backend/agent.py`, `scripts/test_phase8.py`.
- **Cambios:** `schedule_date: "2025-06-13"`; `end_time` sólo donde la fuente lo da; ordenamiento con fallback para hora ausente; texto de demostración reemplazado; tests reescritos.
- **Riesgos:** `act-010` sin hora puede ordenarse mal; duplicación con la tabla estática; `conf-002` duplicada; tests antiguos esperan 5 sesiones de octubre.
- **Dependencias:** Fase 2 (las sesiones demo deben estar ocultas antes de contar las reales).
- **Tests:** `test_phase8.py`, `test_phase5.py`, verificación en navegador de filtros y enlaces, auditoría de enlaces.
- **Aceptación:** «6 de 6 resultados» en `/programacion/`; todas `data-edition="ed-2025"`; orden 09:00 → 10:00 → 14:00 → 16:00 → (sin hora, tras Herencias) → 18:00; 6 enlaces a fichas reales; 0 cadenas «ficticio» en el cronograma; filtros y buscador funcionan.

### Fase 4 — Coherencia transversal y secundarios

- **Objetivo:** cerrar hallazgos MEDIO/BAJO/MEJORA sin mezclarlos con los bloqueantes.
- **Problemas:** AUD-004 a AUD-009.
- **Archivos probables:** `content/participantes/part-00*.md` (`title`), plantillas/hooks de título, `docs/assets/css/ludatam/responsive.css`, `theme_overrides/partials/header.html`, `admin/config.yml`, `docs/programacion.md`.
- **Tests:** suite completa + reauditoría visual.
- **Aceptación:** títulos de pestaña con nombre real, sin desbordes a 320/390 px, `.md-skip` en Inicio, `#/media` operativo, agenda `.ics` opcional.

### Fase 5 — Reauditoría

- Repetir las 40 rutas, 8 resoluciones, CMS, agente (siempre sin OpenAI) y 9 suites.
- Comparar contra el manifiesto SHA256 de línea base y contra `INFORME-AUDITORIA-INTEGRAL-ACEPTACION.md`.
- **No se da por cerrado** hasta que el veredicto pase a «APTO para aceptación final».

---

## 9. Archivos involucrados (inventario de impacto)

| Archivo | AUD-001 | AUD-002 | AUD-003 | Tipo de cambio previsto |
|---|:---:|:---:|:---:|---|
| `content/ediciones/ed-2027.md` | ✔ | ✔ | ✔ | Texto editorial, marcas `demo`/`provisional`, sin `date` |
| `content/juegos/game-001.md` | | ✔ | | `demo: false`, observaciones |
| `content/participantes/part-001.md` | | ✔ | | `demo: false`, observaciones |
| `content/actividades/act-001.md` … `act-005.md` | | ✔ | ✔ | `demo: false`; dejan de alimentar el cronograma |
| `content/actividades/act-006.md` … `act-011.md` | | | ✔ | `schedule_date: 2025-06-13`; `end_time` donde proceda |
| `content/conferencias/conf-001.md` | | ✔ | | `demo: false`, observaciones |
| `content/novedades/news-001.md` | ✔ | ✔ | | `demo: false`; redacción de junio prevista |
| `docs/index.md` | ✔ | | | Hero, timeline, CTA, meta description |
| `docs/proxima-edicion.md` | ✔ | | | Tarjeta de fecha y redacción |
| `docs/ediciones.md` | ✔ | | | Estado 2027 |
| `docs/ediciones-anteriores.md` | ✔ | | | «Fecha por confirmar» |
| `docs/novedades.md` | ✔ | | | Estado de información |
| `docs/programacion.md` | ✔ | | ✔ | Tabla/resumen y nota de cronograma |
| `theme_overrides/partials/footer.html` | ✔ | | | Enlace y texto de próxima edición |
| `hooks/ludatam.py` | | ✔ (opcional) | ✔ | Ordenamiento del cronograma; opcionalmente sección demo |
| `admin/config.yml` | ✔ (hint) | ✔ (hint) | ✔ (hint) | Sólo textos de ayuda; **sin cambio de esquema** |
| `backend/agent.py` | ✔ | ✔ | ✔ | Regla 6 (junio/octubre) y manejo de demos |
| `backend/knowledge.py` | | ✔ | | Revisar campo de confianza; no tiene IDs hardcodeados |
| `scripts/test_phase5.py`, `test_phase6.py`, `test_phase8.py` | ✔ | ✔ | ✔ | Actualizar expectativas (requiere autorización) |
| `docs/assets/css/ludatam/responsive.css` | | ✔ (indirecto) | | Sólo si persiste AUD-006 tras ocultar demos |

**No se prevén cambios en:** `mkdocs.yml`, `backend/main.py`, `backend/tools.py`, `scripts/validate_contents.py`, `scripts/test_phase7.py`, biblioteca de medios ni imágenes (`demo-juego.svg`, `demo-avatar.svg` se conservan pero dejan de publicarse).

---

## 10. Riesgos

| Riesgo | Severidad | Mitigación |
|---|---|---|
| Publicar junio de 2027 como fecha confirmada | Alto | Usar siempre «prevista/planificada» + «pendiente de confirmación oficial»; no llenar `date`. |
| Dejar `no_verificado` con `demo: true` y creer que quedó oculto | Alto | Verificar la lógica de `is_public_record()` y comprobar el HTML generado, no sólo el front matter. |
| Tests antiguos en rojo interpretados como regresión | Alto | Documentar de antemano qué expectativas cambian; actualizarlas en la misma fase y registrar el motivo. |
| Estado intermedio con enlaces rotos | Medio | Aplicar datos + build en una sola operación lógica; ejecutar auditoría de enlaces (hoy 0 rotos). |
| `act-010` sin hora ordenada antes de las 09:00 | Medio | Fallback de ordenamiento para `start_time` vacío; validar visualmente. |
| Duplicación tabla estática vs. tarjetas | Medio | Una sola fuente de verdad; la tabla pasa a resumen o se genera desde los registros. |
| Agente IA cite demos como oficiales al activarse | Medio | Actualizar reglas de `backend/agent.py`; verificar con el modo degradado actual sin activar OpenAI. |
| Metadatos y footer queden desincronizados | Medio | Checklist de 40 rutas y búsqueda de cadenas «por confirmar» tras el build. |
| Pérdida de demos necesarias para la documentación académica | Bajo | No eliminar archivos; conservar en CMS con estado `no_verificado`. |
| Cambios de estilo innecesarios | Bajo | No mezclar mejoras estéticas con los tres bloqueantes (sección 14). |

---

## 11. Tests requeridos (futuro, sin ejecutar en esta fase)

| Suite / verificación | Propósito | Resultado esperado tras la corrección |
|---|---|---|
| `python scripts/validate_contents.py` | Integridad de los 26 registros | 26/26 válidos, 0 errores, 0 advertencias |
| `python scripts/test_phase5.py` | Estructura y avisos | Ajustar expectativas de avisos demo; PASS sin regresiones reales |
| `python scripts/test_phase6.py` | Fichas y tarjetas | Ajustar expectativas de `game-001`/`part-001`; PASS |
| `python scripts/test_phase7.py` | CMS (requiere `decap-server` 8081) | 41 PASS, sin restos `test-fase7` |
| `python scripts/test_phase8.py` | Ediciones, cronograma, demos | Reescribir bloque [3] y [7]: 6 sesiones 2025, 0 demos públicas |
| `node test-ludatam.js` | Pruebas básicas JS | exit 0 |
| `python scripts/precheck_phase5.py` | Precheck | exit 0 |
| `python scripts/inspect_decap.py` | Bundles locales CMS | exit 0 |
| `python scripts/audit_phase5.py` | Auditoría heredada | Documentar si persiste el `PermissionError` preexistente sobre `docs\admin` |
| Auditoría de enlaces (`audit_links.py`) | 40 HTML | 0 enlaces rotos, 0 `href="#"`, 0 IDs duplicados |
| Búsqueda global real | Teclado en navegador | «Junio 2027» devuelve páginas correctas; términos demo devuelven 0 |
| Recorrido de 40 rutas + 8 resoluciones | Navegador real | 0 errores JS, 0 solapes, 0 imágenes rotas |
| CMS en navegador | Sin escribir datos reales | 6 colecciones; 10 registros visibles para edición; estados coherentes |
| Agente IA | Modo desactivado, sin OpenAI | Mensaje de degradación; sin uso de demos como oficiales |

---

## 12. Criterios de aceptación para la futura corrección

### Próxima edición

- [ ] «Junio de 2027» visible en el Inicio (hero, timeline y CTA), `/proxima-edicion/`, `/ediciones/`, `/novedades/` y footer.
- [ ] La fecha aparece siempre calificada como **prevista/planificada** y **pendiente de confirmación oficial**.
- [ ] No queda ningún texto que diga «fecha por confirmar» referido a 2027 en las 40 rutas ni en meta descripciones.
- [ ] `content/ediciones/ed-2027.md` mantiene `date` vacío y `estado_editorial: pendiente`.
- [ ] CMS y agente IA (en modo degradado) usan la misma redacción; sin confirmaciones inventadas.

### Contenido provisional

- [ ] Ninguno de los 10 registros aparece en catálogos, fichas, programación ni resultados de búsqueda del sitio público.
- [ ] Los 10 registros siguen existiendo en `content/` y siendo editables en Decap.
- [ ] Ningún dato ficticio se presenta como oficial; 0 cadenas «ficticio», `example.com` o el video genérico de YouTube en el HTML público.
- [ ] Las referencias desde `ed-2027` a juegos/actividades/conferencias/novedades demo desaparecen en el mismo build.
- [ ] El agente IA no use los registros ocultos como información oficial.

### Cronograma

- [ ] `/programacion/` muestra 6 sesiones reales de 2025 con `data-edition="ed-2025"`.
- [ ] Orden correcto por día y horario; `act-010` ubicada tras «Herencias» sin hora inventada.
- [ ] Cada tarjeta enlaza a su ficha y muestra lugar, descripción, tipo y participantes disponibles.
- [ ] Filtros de edición/tipo, buscador, contador y estado vacío funcionan con las 6 sesiones.
- [ ] 0 sesiones de 2027 y 0 cadenas «ficticio» en el cronograma.
- [ ] La tabla/resumen de 2025 mantiene la fuente UNQ y no duplica información contradictoria.
- [ ] El sitio está preparado para incorporar sesiones reales de 2027 desde el CMS sin cambios de código.

### Globales

- [ ] 40/40 rutas, 0 errores JS, 0 enlaces rotos, 0 IDs duplicados, `lang="es"`.
- [ ] 8 resoluciones sin solapes; sin desbordes horizontales.
- [ ] Suites ejecutadas y registradas; cualquier cambio de expectativas documentado.
- [ ] Veredicto de la reauditoría: **APTO para aceptación final**.

---

## 13. Orden recomendado de ejecución

1. **Decisión editorial formal** sobre junio de 2027 (sin fuente oficial disponible → redacción «prevista»). Bloqueante.
2. **Fase 1:** redacción uniforme en fuentes, Inicio, footer y metadatos.
3. **Fase 2:** marcas de los 10 registros (`demo: false` en 9; `ed-2027` deja de ser demo) y actualización de tests.
4. **Fase 3:** `schedule_date` en las 6 actividades reales, ordenamiento del cronograma, texto de `/programacion/` y reglas del agente.
5. **Build único** y verificación inmediata de enlaces, búsqueda y 40 rutas.
6. **Fase 4:** hallazgos secundarios (sección 14), separados de los bloqueantes.
7. **Fase 5:** reauditoría completa y cambio de veredicto.

**No ejecutar** ninguno de estos pasos sin autorización explícita.

---

## 14. Problemas secundarios a abordar posteriormente

Tomados del informe original, **después** de resolver AUD-001/002/003:

| ID | Severidad | Resumen | Relación con los bloqueantes |
|---|---|---|---|
| AUD-004 | MEDIO | `<title>` genérico `Part 00X - LUDATAM` en las 6 fichas de participantes; el H1 sí tiene el nombre real. | Independiente; se resuelve con `title` en frontmatter o ajuste del hook. |
| AUD-005 | MEDIO | 2/3 juegos sin imagen/enlaces propios, 5/6 participantes sin foto, 4/11 actividades sin participantes, `conf-002` sin video (correctamente explicado). | Parcialmente aliviado al ocultar `game-001` y `part-001`; el resto requiere fuentes reales. |
| AUD-006 | MEDIO | Desbordamiento horizontal en fichas demo a 320–390 px por avisos `em` en contenedores flex + `overflow-x:hidden`. | **Puede desaparecer solo** al ocultar las fichas demo; revalidar antes de tocar CSS. |
| AUD-007 | BAJO | Falta `.md-skip` en `/index.html` (presente en las otras 39 páginas). | Independiente; plantilla de Inicio. |
| AUD-008 | BAJO | Ruta directa `/admin/#/media` muestra «No encontrado»; el botón «Medios» sí funciona. | Independiente; enrutado del CMS. |
| AUD-009 | MEJORA | Sin exportación `.ics` ni agenda en `/programacion/`. | Se evalúa **después** de tener el cronograma real de 2025. |
| — | MEJORA | `admin/config.yml` no aclara que `demo: true` fuerza publicación aunque `estado_editorial` sea `no_verificado`. | Conviene ajustar el `hint` durante la Fase 2 (texto, no esquema). |
| — | MEJORA | `backend/agent.py` regla 6 quedaría obsoleta al resolverse octubre vs. junio. | Se actualiza en Fase 3, sin activar OpenAI. |

**Mejoras estéticas no incluidas:** cambios de paleta, tipografía, ilustraciones o reorganización visual. El informe de auditoría las desaconseja mientras no estén resueltos los bloqueantes.

---

## Cierre de la fase

- Se leyó el informe completo y las evidencias relacionadas con AUD-001, AUD-002 y AUD-003 (logs de suites, métricas responsive, capturas, inventario de rutas y texto de los 26 registros).
- Se identificaron los **10 registros exactos** y sus implicancias.
- Se determinó la causa técnica de cada problema y la solución mínima reutilizando el esquema y el hook existentes.
- **No se modificó ningún archivo del proyecto salvo este documento.** No se eliminaron registros, no se cambió el CMS, no se activaron servicios externos ni OpenAI, no se hicieron commits ni se publicó nada.
- **NO SE COMENZARON LAS CORRECCIONES.** Se espera autorización para la siguiente fase.
