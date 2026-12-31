// OmniMCP Engine — dizionario bilingue IT/EN (SITE_STANDARD.md v2.1)
const DICT = {
  it: {
    "nav.label": "Navigazione principale",
    "nav.skip": "Vai al contenuto",
    "nav.openMenu": "Apri il menu",
    "nav.closeMenu": "Chiudi il menu",
    "nav.hub": "← Sito principale",
    "nav.home": "Panoramica",
    "nav.arch": "Architettura",
    "nav.ops": "Operazioni & CLI",
    "nav.config": "Configurazione",
    "nav.fork": "Fork & Test",
    "nav.studio": "OmniMCP-Studio",
    "nav.github": "GitHub",

    "lang.switchToIt": "Passa all'italiano",
    "lang.switchToEn": "Passa all'inglese",

    "theme.dark": "Scuro",
    "theme.light": "Chiaro",
    "theme.switchToDark": "Attiva il tema scuro",
    "theme.switchToLight": "Attiva il tema chiaro",

    "home.title": "OmniMCP Engine — Semantic router per ecosistemi MCP",
    "home.meta": "Router semantico Python per Model Context Protocol: un singolo meta-tool semantic_router, ricerca vettoriale Qdrant, avvio lazy dei server via ZeroMQ e content offloading.",

    "arch.title": "Architettura — OmniMCP Engine",
    "arch.meta": "Topologia a 5 livelli di OmniMCP Engine: gateway FastMCP, MCPEngine, indice vettoriale Qdrant, worker ZeroMQ inproc:// e ContentManager.",

    "ops.title": "Operazioni & CLI — OmniMCP Engine",
    "ops.meta": "Tutte le 9 operazioni di semantic_router filtrabili per categoria e riferimento completo ai comandi CLI omnimcp index e serve.",

    "config.title": "Configurazione — OmniMCP Engine",
    "config.meta": "Guida alle variabili d'ambiente, endpoint OpenAI-compatible (OpenAI, NVIDIA NIM, vLLM, Ollama), Qdrant, segreti {env:VAR} e mcp-servers.json.",

    "fork.title": "Fork & Validazione — OmniMCP Engine",
    "fork.meta": "Origine upstream milkymap/omnimcp, miglioramenti locali di marcoand75/omnimcp-engine, integrazione OmniMCP-Studio e suite pytest.",

    "notfound.title": "Pagina non trovata — OmniMCP Engine",
    "notfound.meta": "La pagina richiesta non esiste su OmniMCP Engine.",

    "footer.built": "Manutentore: Marco Andreacchio (marcoand75) · Upstream © 2025 Ibrahima BA",
    "footer.hub": "← marcoand75.github.io",
    "footer.studio": "OmniMCP-Studio",
    "footer.source": "Repository GitHub",
    "footer.license": "MIT · Notice",

    "zoom.open": "Ingrandisci l'immagine",
    "zoom.close": "Chiudi",
    "zoom.prev": "Immagine precedente",
    "zoom.next": "Immagine successiva",
    "zoom.dialog": "Immagine ingrandita",
    "zoom.actual": "Click per la dimensione reale",

    "nf.home": "Torna alla panoramica",
    "nav.top": "Torna su",
    "filter.showing": "Visibili:",
    "copy.idle": "Copia",
    "copy.done": "Copiato!",
  },
  en: {
    "nav.label": "Primary navigation",
    "nav.skip": "Skip to content",
    "nav.openMenu": "Open menu",
    "nav.closeMenu": "Close menu",
    "nav.hub": "← Main site",
    "nav.home": "Overview",
    "nav.arch": "Architecture",
    "nav.ops": "Operations & CLI",
    "nav.config": "Configuration",
    "nav.fork": "Fork & Tests",
    "nav.studio": "OmniMCP-Studio",
    "nav.github": "GitHub",

    "lang.switchToIt": "Switch to Italian",
    "lang.switchToEn": "Switch to English",

    "theme.dark": "Dark",
    "theme.light": "Light",
    "theme.switchToDark": "Enable dark theme",
    "theme.switchToLight": "Enable light theme",

    "home.title": "OmniMCP Engine — Semantic router for MCP ecosystems",
    "home.meta": "Python semantic router for Model Context Protocol: single semantic_router meta-tool, Qdrant vector search, lazy ZeroMQ server lifecycle, and content offloading.",

    "arch.title": "Architecture — OmniMCP Engine",
    "arch.meta": "5-layer topology of OmniMCP Engine: FastMCP gateway, MCPEngine, Qdrant vector index, ZeroMQ inproc:// workers, and ContentManager.",

    "ops.title": "Operations & CLI — OmniMCP Engine",
    "ops.meta": "All 9 semantic_router operations filterable by category and complete reference for omnimcp index and serve CLI commands.",

    "config.title": "Configuration — OmniMCP Engine",
    "config.meta": "Environment variables guide, OpenAI-compatible endpoints (OpenAI, NVIDIA NIM, vLLM, Ollama), Qdrant modes, {env:VAR} secrets, and mcp-servers.json.",

    "fork.title": "Fork & Validation — OmniMCP Engine",
    "fork.meta": "Upstream lineage from milkymap/omnimcp, local engineering improvements in marcoand75/omnimcp-engine, OmniMCP-Studio integration, and pytest suite.",

    "notfound.title": "Page not found — OmniMCP Engine",
    "notfound.meta": "The requested page does not exist on OmniMCP Engine.",

    "footer.built": "Maintained by Marco Andreacchio (marcoand75) · Upstream © 2025 Ibrahima BA",
    "footer.hub": "← marcoand75.github.io",
    "footer.studio": "OmniMCP-Studio",
    "footer.source": "GitHub Repository",
    "footer.license": "MIT · Notice",

    "zoom.open": "Enlarge image",
    "zoom.close": "Close",
    "zoom.prev": "Previous image",
    "zoom.next": "Next image",
    "zoom.dialog": "Enlarged image",
    "zoom.actual": "Click for actual size",

    "nf.home": "Back to overview",
    "nav.top": "Back to top",
    "filter.showing": "Showing:",
    "copy.idle": "Copy",
    "copy.done": "Copied!",
  },
};

export { DICT };
