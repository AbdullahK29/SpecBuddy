(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const thread = $("thread"), messages = $("messages"), chipsBox = $("chips"), form = $("composer"), input = $("input"), sendButton = $("send");
  const STATUS_CLASS = { ok: "ok", weak: "weak", low: "low", unknown: "unknown" };
  const VERDICT_STATUS = { runs_well: "ok", runs_low: "weak", below_min: "low", unknown: "unknown" };
  const BADGE_GLYPH = { runs_well: "✓", runs_low: "↓", below_min: "!", unknown: "?" };
  const UPGRADE_REQUEST = "What should I upgrade?";
  const THEME_KEY = "specbuddy_theme";
  const buddy = window.RigBuddy || { setMood() {}, showVerdict() {}, setPower() {}, glanceAt() {}, trackTextBox() {} };

  const store = {
    get(key) { try { return localStorage.getItem(key); } catch (error) { return null; } },
    set(key, value) { try { localStorage.setItem(key, value); } catch (error) { return; } },
  };

  function newSessionId() {
    const bytes = new Uint8Array(12);
    if (window.crypto && crypto.getRandomValues) crypto.getRandomValues(bytes);
    else bytes.forEach((_, i) => { bytes[i] = Math.floor(Math.random() * 256); });
    return "s" + Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  }
  const sessionId = store.get("rigbot_session") || newSessionId();
  store.set("rigbot_session", sessionId);

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value);
    }
    for (const child of children.flat()) {
      if (child !== null && child !== undefined && child !== false) node.append(child.nodeType ? child : document.createTextNode(child));
    }
    return node;
  }
  const dot = (status) => el("span", { class: `status-dot is-${STATUS_CLASS[status] || "unknown"}`, "aria-hidden": "true" });
  const formatNumber = (n) => Math.round(n).toLocaleString();
  const scrollDown = () => { thread.scrollTop = thread.scrollHeight; };

  let savedProfile = null;
  const deviceWord = () => (savedProfile && savedProfile.is_laptop ? "laptop" : "desktop");

  function addMessage(sender, text, cards) {
    const message = el("div", { class: `message from-${sender}`, title: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) },
      el("div", { class: "bubble", text }));
    (cards || []).forEach((card) => { const node = renderCard(card); if (node) message.append(node); });
    messages.append(message);
    scrollDown();
    return message;
  }

  function renderCard(card) {
    switch (card.type) {
      case "verdict": return verdictCard(card);
      case "profile": return profileCard(card);
      case "upgrade": return upgradeCard(card);
      case "recommendations": return recommendationsCard(card);
      case "handoff": return handoffCard(card);
      default: return null;
    }
  }

  function minimumNeed(part) {
    const match = /min ([\d.,]+(?: GB)?)/.exec(part.needs || "");
    if (!match) return null;
    return part.part === "RAM" ? match[1] : `score ${match[1]}`;
  }

  function partStatusText(part) {
    if (part.status === "ok") return /rec /.test(part.needs) ? "Meets recommended" : "Meets minimum";
    if (part.status === "weak") return "Meets minimum";
    if (part.status === "low") { const need = minimumNeed(part); return need ? `Needs ${need}` : "Below minimum"; }
    return "Not listed";
  }

  const shortPartName = (part) => (part.yours || "").replace(/\s*\([\d,]+\)$/, "");

  function verdictReason(card) {
    const problem = card.parts.find((p) => p.part === card.main_problem);
    if (problem && problem.status === "low") {
      const need = minimumNeed(problem);
      return `Your ${problem.part} is the problem: ${shortPartName(problem)}${need ? `, and the game needs ${need}` : ""}.`;
    }
    if (problem) return `Your ${problem.part} is the main limit for ${card.game}.`;
    if (card.verdict === "runs_well") return `Your parts keep up with ${card.game}.`;
    return card.fps_text;
  }

  function fpsLine(card) {
    if (card.method === "ml_model" && card.fps) {
      const range = (f) => `${f.fps} FPS (${f.low} to ${f.high})`;
      return el("div", { class: "fps-line" }, el("b", { text: "FPS estimate at 1080p: " }), `medium ${range(card.fps.med)}, max ${range(card.fps.max)}`);
    }
    return card.fps_text && card.verdict !== "unknown" ? el("div", { class: "fps-line", text: card.fps_text }) : null;
  }

  function verdictCard(card) {
    const status = VERDICT_STATUS[card.verdict] || "unknown";
    const rows = card.parts.map((part) => el("li", { class: "verdict-row" },
      dot(part.status),
      el("span", { class: "verdict-row-part", text: part.part }),
      el("span", { class: "verdict-row-yours", text: shortPartName(part) }),
      el("span", { class: `verdict-row-status status-text-${STATUS_CLASS[part.status] || "unknown"}`, text: partStatusText(part) })));
    const feedback = el("span", { class: "helpful" }, "Helpful?");
    const sendFeedback = (helpful) => {
      fetch("/feedback", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, game: card.game, verdict: card.verdict, helpful }) }).catch(() => {});
      feedback.replaceChildren("Thanks for the feedback");
    };
    feedback.append(
      el("button", { class: "small-button", type: "button", onclick: () => sendFeedback(true), text: "Yes" }),
      el("button", { class: "small-button", type: "button", onclick: () => sendFeedback(false), text: "No" }));
    const node = el("article", { class: "card verdict-card", "aria-label": `${card.game}: ${card.label}` },
      el("div", { class: "card-header" },
        el("span", { class: `verdict-badge is-${status}`, "aria-hidden": "true", text: BADGE_GLYPH[card.verdict] || "?" }),
        el("div", {},
          el("h3", { class: "verdict-title", text: card.label }),
          el("p", { class: "verdict-reason", text: verdictReason(card) }))),
      el("ul", { class: "verdict-rows", role: "list", "aria-label": "Your parts compared with the game" }, rows),
      fpsLine(card),
      card.notes && card.notes.length ? el("ul", { class: "card-notes" }, card.notes.map((n) => el("li", { text: n }))) : null,
      el("div", { class: "card-footer" },
        el("span", { class: "card-source" }, card.method_label,
          card.store_url ? el("a", { href: card.store_url, target: "_blank", rel: "noopener", text: "Steam page" }) : null),
        feedback));
    rememberCheck(card);
    setToolbarGame(card.game);
    return node;
  }

  function profileCard(card) {
    return el("div", { class: "card" },
      el("h3", { class: "card-title", text: card.title + (card.device ? ` (${card.device})` : "") }),
      el("ul", { class: "spec-rows", role: "list" }, card.rows.map((row) => el("li", { class: "spec-row" },
        el("span", { class: "verdict-row-part", text: row.part }),
        el("span", { class: "verdict-row-yours", text: row.value }),
        el("span", { class: "verdict-row-status", text: row.score ? `Score ${row.score}` : "" })))),
      el("div", { class: "card-footer" }, el("span", { text: card.note })));
  }

  function upgradeCard(card) {
    return el("div", { class: "card" },
      el("h3", { class: "card-title", text: card.game ? `Upgrade plan for ${card.game}` : "Upgrade plan" }),
      el("p", { class: "card-text", text: `Target: ${card.target}` }),
      card.steps.length
        ? el("ol", { class: "upgrade-steps" }, card.steps.map((step) => el("li", {},
            el("span", { class: "upgrade-swap", text: `${step.part}: ${step.from || "current"} to ${step.to}` }),
            el("span", { class: "upgrade-why", text: step.why }))))
        : el("p", { class: "card-text", text: "No upgrade needed." }),
      card.laptop_note ? el("p", { class: "laptop-note", text: card.laptop_note }) : null,
      el("div", { class: "card-footer" }, el("span", { text: card.method_label })));
  }

  function recommendationsCard(card) {
    if (!card.items.length) return null;
    return el("div", { class: "card" },
      el("h3", { class: "card-title", text: "Games for your PC" }),
      el("ul", { class: "game-list" }, card.items.map((game) => {
        const status = VERDICT_STATUS[game.verdict] || "unknown";
        return el("li", {},
          el("button", { class: "game-button", type: "button", onclick: () => send(`Can I run ${game.name}?`) },
            dot(status),
            el("span", {}, game.name, el("span", { class: "game-meta", text: [game.genres.join(", "), game.year].filter(Boolean).join(", ") })),
            el("span", { class: `game-status status-text-${status}`, text: game.verdict === "runs_well" ? "Runs well" : "Low settings" })));
      })),
      el("div", { class: "card-footer" }, el("span", { text: card.method_label })));
  }

  function handoffCard(card) {
    return el("div", { class: "card" },
      el("h3", { class: "card-title", text: "More help" }),
      el("p", { class: "card-text", text: card.text }),
      el("ul", { class: "link-list" }, card.links.map((link) => el("li", {}, el("a", { href: link.url, target: "_blank", rel: "noopener", text: link.label })))));
  }

  function setProfile(profile) {
    savedProfile = profile;
    const has = !!profile;
    $("pc-empty").hidden = has;
    $("pc-parts").hidden = !has;
    $("pc-note").hidden = !(has && profile.cpu_assumed);
    if (has) {
      $("pc-cpu").textContent = profile.cpu || "Not set";
      $("pc-cpu-detail").textContent = profile.cpu_score ? `Score ${formatNumber(profile.cpu_score)}` : "";
      $("pc-gpu").textContent = profile.gpu || "Not set";
      $("pc-gpu-detail").textContent = profile.gpu_score ? `Score ${formatNumber(profile.gpu_score)}` : "";
      $("pc-ram").textContent = profile.ram_gb ? `${profile.ram_gb} GB` : "Not set";
      $("pc-ram-detail").textContent = profile.is_laptop ? "Laptop" : "Desktop";
    }
    refreshToolbarSubtitle();
  }

  let toolbarGame = null;
  function setToolbarGame(game) {
    toolbarGame = game;
    $("toolbar-title").textContent = game || "New chat";
    refreshToolbarSubtitle();
  }
  function refreshToolbarSubtitle() {
    $("toolbar-subtitle").textContent = toolbarGame && savedProfile ? `Checked against your saved ${deviceWord()}` : "";
  }

  const recentKey = `rigbot_recent_${sessionId}`;
  let recent = [];
  try { recent = JSON.parse(store.get(recentKey) || "[]"); } catch (error) { recent = []; }
  let selectedGame = recent.length ? recent[0].game : null;

  function rememberCheck(card) {
    recent = [{ game: card.game, verdict: card.verdict, label: card.label }, ...recent.filter((r) => r.game !== card.game)].slice(0, 6);
    selectedGame = card.game;
    store.set(recentKey, JSON.stringify(recent));
    drawRecent();
  }

  function drawRecent() {
    $("recent-empty").hidden = recent.length > 0;
    $("recent").replaceChildren(...recent.map((item) => el("li", {},
      el("button", {
        class: "recent-button",
        type: "button",
        "aria-current": item.game === selectedGame ? "true" : null,
        "aria-label": `Check ${item.game} again, last result ${item.label}`,
        onclick: () => { closeSidebar(); send(`Can I run ${item.game}?`); },
      },
        dot(VERDICT_STATUS[item.verdict] || "unknown"),
        el("span", { class: "recent-text" },
          el("span", { class: "recent-game", text: item.game }),
          el("span", { class: "recent-verdict", text: item.label }))))));
  }

  function setChips(chips) {
    chipsBox.replaceChildren(...(chips || []).map((text) => el("button", { class: "chip", type: "button", onclick: () => send(text), text })));
  }

  let busy = false;
  function setPower(state, text) {
    $("status").textContent = text;
    buddy.setPower(state);
  }
  function showTyping() {
    messages.append(el("div", { class: "message from-bot typing", id: "typing" },
      el("div", { class: "bubble" }, el("span", { class: "typing-dots", "aria-hidden": "true" }, el("i"), el("i"), el("i")), "Checking your parts...")));
    scrollDown();
  }
  function handleResponse(data) {
    addMessage("bot", data.reply, data.cards);
    setChips(data.chips);
    setProfile(data.profile || null);
    const verdict = (data.cards || []).find((c) => c.type === "verdict");
    if (verdict) buddy.showVerdict(verdict.verdict);
    else buddy.setMood("idle");
    requestAnimationFrame(() => { scrollDown(); buddy.glanceAt(messages.lastElementChild); });
  }
  function updateCounter() { $("counter").textContent = `${input.value.length}/500`; }

  async function send(text) {
    text = (text || "").trim();
    if (!text || busy) return false;
    busy = true;
    addMessage("user", text);
    input.value = "";
    updateCounter();
    setChips([]);
    sendButton.disabled = true;
    setPower("busy", "Checking your parts");
    showTyping();
    try {
      const response = await fetch("/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ session_id: sessionId, message: text }) });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      handleResponse(await response.json());
      setPower("", "Ready");
    } catch (error) {
      setPower("offline", "Server not reachable");
      addMessage("bot", "SpecBuddy's server isn't responding. Check that it's running, then send your message again.");
      setChips([text.slice(0, 60)]);
    } finally {
      const typing = $("typing");
      if (typing) typing.remove();
      busy = false;
      sendButton.disabled = false;
      requestAnimationFrame(scrollDown);
      if (!document.getElementById("sidebar").classList.contains("is-open")) input.focus();
    }
    return true;
  }

  const segmentChat = $("segment-chat"), segmentUpgrades = $("segment-upgrades");
  function selectSegment(button) {
    segmentChat.setAttribute("aria-pressed", String(button === segmentChat));
    segmentUpgrades.setAttribute("aria-pressed", String(button === segmentUpgrades));
  }
  segmentChat.addEventListener("click", () => { selectSegment(segmentChat); input.focus(); });
  segmentUpgrades.addEventListener("click", async () => {
    selectSegment(segmentUpgrades);
    await send(UPGRADE_REQUEST);
    selectSegment(segmentChat);
  });

  const themeSwitch = $("theme-switch");
  const systemDark = window.matchMedia("(prefers-color-scheme: dark)");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const currentTheme = () => document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  function applyTheme(theme, animate) {
    const root = document.documentElement;
    if (animate && !reducedMotion.matches) {
      root.setAttribute("data-theme-changing", "");
      setTimeout(() => root.removeAttribute("data-theme-changing"), 300);
    }
    root.setAttribute("data-theme", theme);
    const label = theme === "dark" ? "Switch to light theme" : "Switch to dark theme";
    themeSwitch.setAttribute("aria-label", label);
    themeSwitch.setAttribute("title", label);
  }
  themeSwitch.addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    store.set(THEME_KEY, next);
    applyTheme(next, true);
  });
  systemDark.addEventListener("change", (event) => {
    const saved = store.get(THEME_KEY);
    if (saved !== "light" && saved !== "dark") applyTheme(event.matches ? "dark" : "light", true);
  });
  applyTheme(currentTheme(), false);

  const sidebar = $("sidebar"), scrim = $("sidebar-scrim"), sidebarToggle = $("sidebar-toggle");
  function openSidebar() {
    sidebar.classList.add("is-open");
    scrim.hidden = false;
    sidebarToggle.setAttribute("aria-expanded", "true");
    const first = sidebar.querySelector("button");
    if (first) first.focus();
  }
  function closeSidebar() {
    if (!sidebar.classList.contains("is-open")) return;
    sidebar.classList.remove("is-open");
    scrim.hidden = true;
    sidebarToggle.setAttribute("aria-expanded", "false");
    sidebarToggle.focus();
  }
  sidebarToggle.addEventListener("click", () => (sidebar.classList.contains("is-open") ? closeSidebar() : openSidebar()));
  scrim.addEventListener("click", closeSidebar);
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") closeSidebar(); });

  form.addEventListener("submit", (event) => { event.preventDefault(); send(input.value); });
  input.addEventListener("input", updateCounter);
  buddy.trackTextBox(input);
  document.querySelectorAll("[data-command]").forEach((button) => button.addEventListener("click", () => {
    const command = button.dataset.command;
    if (command === "restart") {
      if (savedProfile && !window.confirm("Restart clears your saved PC and the conversation. Continue?")) return;
      messages.replaceChildren();
      recent = [];
      selectedGame = null;
      store.set(recentKey, "[]");
      drawRecent();
      setToolbarGame(null);
    }
    closeSidebar();
    send({ restart: "Restart", undo: "Undo", help: "Help", exit: "Exit" }[command]);
  }));

  drawRecent();
  fetch(`/welcome/${sessionId}`)
    .then((response) => response.json())
    .then(handleResponse)
    .catch(() => { setPower("offline", "Server not reachable"); addMessage("bot", "SpecBuddy's server isn't running. Start it with: uvicorn api.main:app"); });
  input.focus();
})();
