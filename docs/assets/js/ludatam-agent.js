/* ==========================================================================
   LUDATAM · Asistente (FASE 3) — chat unificado con IA (OpenAI Responses API)

   · Botón flotante inferior derecho, presente en todas las páginas públicas
     (se omite en /admin, el panel de Decap CMS).
   · Conversación libre: sin menús, sin sugerencias, sin agenda ni calendario.
   · El historial vive en sessionStorage (solo esta pestaña, solo esta sesión).
   · La respuesta llega en streaming (SSE) desde el backend FastAPI; el
     backend es el único poseedor de la clave OpenAI.
   · Todo texto dinámico se inserta con textContent (sin innerHTML vivo).
   ========================================================================== */

(function () {
  "use strict";

  /* ------------------------------------------------------------------
   * Configuración centralizada (única fuente de verdad de la URL de API)
   * ------------------------------------------------------------------ */
  const API_BASE = "http://127.0.0.1:8500";
  const SESSION_KEY = "ludatam.chat.session";
  const HISTORY_KEY = "ludatam.chat.history";
  const MAX_HISTORY_ITEMS = 20;   // ~10 intercambios; el backend recorta aún más
  const MAX_MESSAGE_LENGTH = 500;
  const REQUEST_TIMEOUT_MS = 45000;

  const GREETING = "¡Hola! Soy el asistente de LUDATAM. Puedo contarte sobre las ediciones, los juegos, la programación, los participantes, las conferencias y las novedades del sitio. ¿Qué te gustaría saber?";

  /* No intervenir en el panel de administración (Decap CMS) */
  if (window.location.pathname.replace(/\/+$/, "").startsWith("/admin")) {
    return;
  }

  /* El asistente solo está disponible en entorno local; en producción (Vercel)
     no hay backend FastAPI y se desactiva sin afectar el sitio público. */
  const __ludatamHost = window.location.hostname;
  if (__ludatamHost !== "localhost" && __ludatamHost !== "127.0.0.1") {
    return;
  }

  /* ------------------------------------------------------------------
   * Sesión námon (sessionStorage)
   * ------------------------------------------------------------------ */
  const makeSessionId = () => {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "sess-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
  };

  const readSessionId = () => {
    try {
      const stored = window.sessionStorage.getItem(SESSION_KEY);
      if (stored && /^[A-Za-z0-9_-]{8,64}$/.test(stored)) return stored;
      const fresh = makeSessionId();
      window.sessionStorage.setItem(SESSION_KEY, fresh);
      return fresh;
    } catch (error) {
      return makeSessionId();
    }
  };

  const readHistory = () => {
    try {
      const raw = window.sessionStorage.getItem(HISTORY_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed.slice(-MAX_HISTORY_ITEMS) : [];
    } catch (error) {
      return [];
    }
  };

  const writeHistory = (list) => {
    try {
      window.sessionStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(-MAX_HISTORY_ITEMS)));
    } catch (error) {
      // sessionStorage lleno o deshabilitado: la conversación sigue en memoria.
    }
  };

  const resetConversation = () => {
    window.sessionStorage.setItem(SESSION_KEY, makeSessionId());
    window.sessionStorage.setItem(HISTORY_KEY, "[]");
  };

  /* ------------------------------------------------------------------
   * DOM
   * ------------------------------------------------------------------ */
  const template = document.createElement("template");
  template.innerHTML = `
    <div class="ludatam-agent" id="ludatam-agent">
      <button type="button" class="ludatam-agent__fab" id="ludatam-agent-fab"
              aria-label="Abrir asistente de LUDATAM" aria-expanded="false"
              aria-controls="ludatam-agent-panel">
        <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
          <path d="M12 3l1.9 4.6a1 1 0 0 0 .64.64L19 10.1l-4.46 1.9a1 1 0 0 0-.64.64L12 17.2l-1.9-4.46a1 1 0 0 0-.64-.64L5 10.1l4.46-1.86a1 1 0 0 0 .64-.64L12 3z"/>
          <path d="M5 15l.7 1.7a.7.7 0 0 0 .44.44L8 18l-1.86.86a.7.7 0 0 0-.44.44L5 21l-.7-1.7a.7.7 0 0 0-.44-.44L2 18l1.86-1.86a.7.7 0 0 0 .44-.44L5 15z"/>
        </svg>
      </button>
      <section class="ludatam-agent__panel" id="ludatam-agent-panel"
               role="dialog" aria-label="Asistente LUDATAM" hidden>
        <header class="ludatam-agent__header">
          <span class="ludatam-agent__brandmark" aria-hidden="true">
            <svg viewBox="0 0 24 24" focusable="false">
              <path d="M12 3l1.9 4.6a1 1 0 0 0 .64.64L19 10.1l-4.46 1.9a1 1 0 0 0-.64.64L12 17.2l-1.9-4.46a1 1 0 0 0-.64-.64L5 10.1l4.46-1.86a1 1 0 0 0 .64-.64L12 3z"/>
            </svg>
          </span>
          <div class="ludatam-agent__brandtext">
            <p class="ludatam-agent__name">LUDATAM · Asistente</p>
            <p class="ludatam-agent__mode" data-mode="cargando">
              <span class="ludatam-agent__status-dot" aria-hidden="true"></span>
              <span class="ludatam-agent__status-text">Conectando…</span>
            </p>
          </div>
          <button type="button" class="ludatam-agent__iconbtn ludatam-agent__reset"
                  aria-label="Iniciar conversación nueva" title="Conversación nueva">
            <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
              <path d="M3 12a9 9 0 1 0 3-6.7L3.5 8"/><path d="M3.5 3.5V8H8"/>
            </svg>
          </button>
          <button type="button" class="ludatam-agent__iconbtn ludatam-agent__close"
                  aria-label="Cerrar asistente">
            <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 6l12 12M18 6L6 18"/></svg>
          </button>
        </header>
        <div class="ludatam-agent__messages" aria-live="polite"></div>
        <form class="ludatam-agent__composer" novalidate>
          <textarea class="ludatam-agent__input" rows="1" maxlength="500" autocomplete="off"
                    placeholder="Escribe tu pregunta…" aria-label="Escribe tu pregunta"></textarea>
          <button type="submit" class="ludatam-agent__send" aria-label="Enviar mensaje">
            <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 12l16-7-4 8 4 8z"/></svg>
          </button>
        </form>
        <footer class="ludatam-agent__footer">El asistente responde con fuentes del sitio · Sin datos personales</footer>
      </section>
    </div>`;

  const mount = document.createElement("div");
  mount.appendChild(template.content.cloneNode(true));
  document.body.appendChild(mount);

  const root = document.getElementById("ludatam-agent");
  const fab = root.querySelector("#ludatam-agent-fab");
  const panel = root.querySelector("#ludatam-agent-panel");
  const closeButton = root.querySelector(".ludatam-agent__close");
  const resetButton = root.querySelector(".ludatam-agent__reset");
  const messagesArea = root.querySelector(".ludatam-agent__messages");
  const form = root.querySelector(".ludatam-agent__composer");
  const input = root.querySelector(".ludatam-agent__input");
  const sendButton = root.querySelector(".ludatam-agent__send");
  const statusBadge = root.querySelector(".ludatam-agent__mode");
  const statusText = root.querySelector(".ludatam-agent__status-text");

  let sending = false;

  /* ------------------------------------------------------------------
   * Mensajes (todo vía textContent)
   * ------------------------------------------------------------------ */
  const scrollToEnd = () => {
    messagesArea.scrollTop = messagesArea.scrollHeight;
  };

  const addMessage = (text, kind) => {
    const bubble = document.createElement("div");
    bubble.className = "ludatam-agent__bubble ludatam-agent__bubble--" + (kind || "assistant");
    bubble.textContent = text;
    messagesArea.appendChild(bubble);
    scrollToEnd();
    return bubble;
  };

  const addSources = (bubble, sources) => {
    if (!Array.isArray(sources) || !sources.length) return;
    const container = document.createElement("span");
    container.className = "ludatam-agent__sources";
    const label = document.createElement("span");
    label.className = "ludatam-agent__source-label";
    label.textContent = "Fuentes:";
    container.appendChild(label);
    for (const source of sources) {
      if (typeof source !== "string") continue;
      const link = document.createElement("a");
      link.className = "ludatam-agent__source-link";
      link.href = source; // URLs ya absolutas desde el backend (SITE_URL)
      link.textContent = source.replace(/^https?:\/\/[^/]+/, "").replace(/^\/([^\/]+\/)/, "$1").replace(/\/$/, "") || source;
      link.setAttribute("rel", "noopener");
      container.appendChild(link);
    }
    bubble.appendChild(container);
    scrollToEnd();
  };

  const addTyping = () => {
    const typing = document.createElement("div");
    typing.className = "ludatam-agent__typing";
    typing.setAttribute("aria-label", "El asistente está respondiendo");
    for (let i = 0; i < 3; i += 1) typing.appendChild(document.createElement("span"));
    messagesArea.appendChild(typing);
    scrollToEnd();
    return typing;
  };

  const clearConversation = () => {
    messagesArea.textContent = "";
    resetConversation();
    addMessage(GREETING, "assistant");
  };

  /* ------------------------------------------------------------------
   * Estado del agente (honestidad sobre el servicio)
   * ------------------------------------------------------------------ */
  const updateBadge = (state, text) => {
    statusBadge.setAttribute("data-mode", state);
    statusText.textContent = text;
  };

  const refreshBadge = async () => {
    try {
      const response = await fetch(API_BASE + "/agent/status", { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error("status " + response.status);
      const data = await response.json();
      if (data.modo === "openai") {
        updateBadge("ok", "IA habilitada");
      } else if (data.modo === "mock") {
        updateBadge("off", "IA en prueba local");
      } else {
        updateBadge("off", "IA en preparación");
      }
    } catch (error) {
      updateBadge("error", "IA no disponible");
    }
  };

  /* ------------------------------------------------------------------
   * Envío de mensajes con streaming (SSE)
   * ------------------------------------------------------------------ */
  const setSending = (value) => {
    sending = value;
    sendButton.disabled = value;
    input.disabled = value;
  };

  const sendQuery = async (rawMessage) => {
    if (sending) return; // sin envíos duplicados
    const message = String(rawMessage || "").trim().slice(0, MAX_MESSAGE_LENGTH);
    if (!message) return;

    setSending(true);
    const history = readHistory();
    addMessage(message, "user");
    input.value = "";
    resizeInput();

    const bubble = addMessage("", "assistant");
    bubble.classList.add("ludatam-agent__bubble--pending");
    const typing = addTyping();
    messagesArea.insertBefore(typing, bubble);

    const fail = (text) => {
      typing.remove();
      bubble.remove();
      addMessage(text, "error");
      setSending(false);
    };

    try {
      const controller = new AbortController();
      const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
      const response = await fetch(API_BASE + "/agent/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: JSON.stringify({ message, history, session_id: readSessionId() }),
        signal: controller.signal,
      });
      window.clearTimeout(timeout);

      if (!response.ok || !response.body) {
        throw new Error("HTTP " + response.status);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      let fullText = "";
      let sources = [];

      typing.remove();
      bubble.classList.remove("ludatam-agent__bubble--pending");

      const handleEvent = (raw) => {
        let event = null;
        try { event = JSON.parse(raw); } catch (parseError) { return; }
        if (!event || typeof event !== "object") return;

        if (event.type === "delta" && typeof event.text === "string") {
          fullText += event.text;
          bubble.textContent = fullText;
          scrollToEnd();
        } else if (event.type === "sources" && Array.isArray(event.sources)) {
          sources = event.sources;
        } else if (event.type === "error") {
          bubble.textContent = fullText || String(event.message || "El asistente no pudo responder.");
        }
        // "done" cierra el flujo (no requiere acción adicional)
      };

      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() || "";
        for (const chunk of chunks) {
          const line = chunk.split("\n").find((l) => l.startsWith("data:"));
          if (line) handleEvent(line.slice(5).trim());
        }
      }
      if (buffer.trim().startsWith("data:")) {
        handleEvent(buffer.trim().slice(5).trim());
      }

      if (!fullText.trim()) {
        bubble.remove();
        addMessage("El asistente no devolvió contenido. Inténtalo de nuevo.", "error");
      } else {
        addSources(bubble, sources);
        writeHistory([...history, { role: "user", content: message }, { role: "assistant", content: fullText }]);
      }
    } catch (error) {
      const reason = error && error.name === "AbortError"
        ? "la respuesta tardó demasiado"
        : "no hay conexión con el backend";
      fail(
        "No pude hablar con el asistente (" + reason + ").\n" +
        "Verifica que el backend esté en marcha (doble clic en start-backend.cmd) y vuelve a intentarlo. El sitio sigue funcionando con normalidad."
      );
      return;
    }

    setSending(false);
    input.focus();
  };

  /* ------------------------------------------------------------------
   * Composer: Enter envía, Shift+Enter salto de línea, auto-resize
   * ------------------------------------------------------------------ */
  const resizeInput = () => {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 120) + "px";
  };

  input.addEventListener("input", resizeInput);

  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.ctrlKey && !event.metaKey) {
      event.preventDefault();
      sendQuery(input.value);
    }
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    sendQuery(input.value);
  });

  /* ------------------------------------------------------------------
   * Abrir / cerrar / conversación nueva
   * ------------------------------------------------------------------ */
  const setOpen = (open) => {
    panel.hidden = !open;
    fab.setAttribute("aria-expanded", open ? "true" : "false");
    if (open) {
      refreshBadge();
      window.setTimeout(() => input.focus(), 60);
    }
  };

  fab.addEventListener("click", () => setOpen(panel.hidden));
  closeButton.addEventListener("click", () => { setOpen(false); fab.focus(); });
  resetButton.addEventListener("click", () => { clearConversation(); input.focus(); });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !panel.hidden) {
      setOpen(false);
      fab.focus();
    }
  });

  /* ------------------------------------------------------------------
   * Arranque
   * ------------------------------------------------------------------ */
  readSessionId();
  addMessage(GREETING, "assistant");
  resizeInput();
})();
