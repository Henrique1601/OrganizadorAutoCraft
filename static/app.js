let currentConfig = null;

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 3200);
}

async function api(url, options = {}) {
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.detail || "Erro na requisição");
  return data;
}

function setupTabs() {
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });
}

async function loadStatus() {
  const s = await api("/api/status");
  document.getElementById("statMoved").textContent = s.stats.moved;
  document.getElementById("statDryRun").textContent = s.stats.dry_run;
  document.getElementById("statUndone").textContent = s.stats.undone;
  document.getElementById("statFolders").textContent = s.active_folders.length;

  const badge = document.getElementById("watcherBadge");
  if (s.watcher_running) {
    badge.textContent = s.dry_run ? "Ativo (Simulação)" : "Monitorando";
    badge.className = "badge badge-active";
  } else {
    badge.textContent = "Pausado";
    badge.className = "badge badge-idle";
  }
}

async function loadHistory() {
  const data = await api("/api/history?limit=100");
  const tbody = document.getElementById("historyBody");
  if (!data.items.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="empty">Nenhuma movimentação registrada ainda.</td></tr>';
    return;
  }
  tbody.innerHTML = data.items
    .map((item) => {
      const canUndo = item.status === "moved";
      const statusLabel =
        item.status === "moved" ? "Movido" : item.status === "dry_run" ? "Simulado" : "Desfeito";
      return `
        <tr>
          <td title="${escapeHtml(item.source_path)} → ${escapeHtml(item.dest_path)}">
            <strong>${escapeHtml(item.filename)}</strong>
          </td>
          <td><span class="pill">${escapeHtml(item.category)}</span></td>
          <td>${escapeHtml(item.reason)}</td>
          <td>${item.method === "ai" ? "Gemini IA" : "Regra"} (${Math.round(item.confidence * 100)}%)</td>
          <td><span class="pill pill-${item.status}">${statusLabel}</span></td>
          <td>
            ${
              canUndo
                ? `<button class="btn btn-undo" onclick="undoMove(${item.id})">Desfazer</button>`
                : "—"
            }
          </td>
        </tr>
      `;
    })
    .join("");
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

window.undoMove = async (id) => {
  try {
    await api(`/api/undo/${id}`, { method: "POST" });
    showToast("Arquivo devolvido ao local original.");
    await refreshAll();
  } catch (err) {
    showToast(`Erro: ${err.message}`);
  }
};

async function loadConfig() {
  currentConfig = await api("/api/config");
  document.getElementById("cfgFolders").value = currentConfig.watched_folders.join("\n");
  document.getElementById("cfgAutoWatch").checked = currentConfig.auto_watch;
  document.getElementById("cfgDryRun").checked = currentConfig.dry_run;
  document.getElementById("cfgAiEnabled").checked = currentConfig.ai_enabled;
  document.getElementById("cfgGeminiModel").value = currentConfig.gemini_model || "gemini-2.5-flash";
  document.getElementById("cfgGeminiKey").value = currentConfig.gemini_api_key || "";
  renderRules();
}

function renderRules() {
  const container = document.getElementById("rulesList");
  container.innerHTML = currentConfig.rules
    .map(
      (r, idx) => `
      <div class="rule-card" data-idx="${idx}">
        <input type="text" class="r-cat" value="${escapeHtml(r.category)}" placeholder="Categoria (pasta)" />
        <input type="text" class="r-ext" value="${escapeHtml(r.extensions.join(", "))}" placeholder=".pdf, .docx" />
        <input type="text" class="r-kw" value="${escapeHtml(r.keywords.join(", "))}" placeholder="palavras-chave separadas por vírgula" />
        <input type="number" class="r-prio" value="${r.priority}" title="Prioridade" />
        <button type="button" class="btn btn-danger" onclick="removeRule(${idx})">Remover</button>
      </div>
    `
    )
    .join("");
}

function collectRulesFromDOM() {
  const cards = document.querySelectorAll(".rule-card");
  return Array.from(cards).map((card, i) => {
    const category = card.querySelector(".r-cat").value.trim() || "Outros";
    const extensions = card
      .querySelector(".r-ext")
      .value.split(",")
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean)
      .map((e) => (e.startsWith(".") ? e : `.${e}`));
    const keywords = card
      .querySelector(".r-kw")
      .value.split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const priority = parseInt(card.querySelector(".r-prio").value, 10) || 50;
    const prev = currentConfig.rules[i];
    return {
      id: prev ? prev.id : `rule-${Date.now()}-${i}`,
      category,
      extensions,
      keywords,
      priority,
      enabled: true,
    };
  });
}

window.removeRule = (idx) => {
  currentConfig.rules = collectRulesFromDOM();
  currentConfig.rules.splice(idx, 1);
  renderRules();
};

async function saveCurrentConfig(overrideRules = null) {
  const rules = overrideRules || currentConfig.rules;
  const folders = document
    .getElementById("cfgFolders")
    .value.split("\n")
    .map((s) => s.trim())
    .filter(Boolean);

  await api("/api/config", {
    method: "PUT",
    body: JSON.stringify({
      watched_folders: folders,
      rules,
      dry_run: document.getElementById("cfgDryRun").checked,
      auto_watch: document.getElementById("cfgAutoWatch").checked,
      ai_enabled: document.getElementById("cfgAiEnabled").checked,
      gemini_model: document.getElementById("cfgGeminiModel").value,
      gemini_api_key: document.getElementById("cfgGeminiKey").value,
    }),
  });
  showToast("Configurações salvas!");
  await refreshAll();
}

async function runScan(dryRun) {
  try {
    const res = await api("/api/scan", {
      method: "POST",
      body: JSON.stringify({ dry_run: dryRun }),
    });
    showToast(
      dryRun
        ? `Simulação concluída: ${res.processed} arquivo(s) analisado(s).`
        : `Organização concluída: ${res.processed} arquivo(s) movido(s).`
    );
    await refreshAll();
  } catch (err) {
    showToast(`Erro: ${err.message}`);
  }
}

async function refreshAll() {
  await Promise.all([loadStatus(), loadHistory()]);
}

document.addEventListener("DOMContentLoaded", async () => {
  setupTabs();
  document.getElementById("btnRefreshHistory").addEventListener("click", refreshAll);
  document.getElementById("btnScanNow").addEventListener("click", () => runScan(false));
  document.getElementById("btnDryRunScan").addEventListener("click", () => runScan(true));
  document.getElementById("btnAddRule").addEventListener("click", () => {
    currentConfig.rules = collectRulesFromDOM();
    currentConfig.rules.unshift({
      id: `rule-${Date.now()}`,
      category: "Nova Categoria",
      extensions: [".pdf"],
      keywords: [],
      priority: 60,
      enabled: true,
    });
    renderRules();
  });
  document.getElementById("btnSaveRules").addEventListener("click", async () => {
    const rules = collectRulesFromDOM();
    await saveCurrentConfig(rules);
  });
  document.getElementById("settingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await saveCurrentConfig();
  });

  await loadConfig();
  await refreshAll();
  setInterval(refreshAll, 5000);
});
