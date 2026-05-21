/* ── Dashboard: start scrape ─────────────────────────────────── */

let _currentRunId = null;
let _candidateData = null;

function startScrape() {
  const keyword = document.getElementById("keyword").value.trim();
  const country = document.getElementById("country").value;
  if (!keyword || !country) {
    setStatus("start-status", "Please enter a keyword and select a country.", "error");
    return;
  }

  const payload = {
    keyword,
    country,
    source: document.getElementById("source")?.value || "",
    buyer_type: document.getElementById("buyer_type")?.value || "",
    size: document.getElementById("size")?.value || "",
    hs_code: document.getElementById("hs_code")?.value || "",
    max_results: parseInt(document.getElementById("max_results")?.value || "500"),
  };

  const btn = document.getElementById("start-btn");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Starting…';
  setStatus("start-status", "", "");

  fetch("/scrape/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })
    .then((r) => r.json())
    .then((data) => {
      if (data.error) {
        setStatus("start-status", data.error, "error");
        btn.disabled = false;
        btn.innerHTML = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="5 3 19 12 5 21 5 3"/></svg> Start Scrape';
        return;
      }
      _currentRunId = data.run_id;
      openLivePanel(data.run_id, keyword, country);
      listenProgress(data.run_id, parseInt(payload.max_results));
    })
    .catch((e) => {
      setStatus("start-status", "Request failed: " + e, "error");
      btn.disabled = false;
      btn.innerHTML = "Start Scrape";
    });
}

function openLivePanel(runId, keyword, country) {
  const panel = document.getElementById("live-panel");
  panel.classList.add("visible");
  panel.style.display = "block";
  document.getElementById("live-tbody").innerHTML = "";
  document.getElementById("record-count").textContent = "0";
  document.getElementById("progress-label").textContent = `Scraping "${keyword}" in ${country}…`;
  document.getElementById("run-badge").textContent = runId.slice(0, 8);
  document.getElementById("progress-bar").style.width = "0%";
  document.getElementById("export-bar").style.display = "none";
  panel.scrollIntoView({ behavior: "smooth", block: "start" });
}

function listenProgress(runId, maxResults) {
  const es = new EventSource(`/scrape/progress/${runId}`);
  let count = 0;

  es.onmessage = (e) => {
    const msg = JSON.parse(e.data);

    if (msg.event === "record") {
      count = msg.total;
      document.getElementById("record-count").textContent = count;
      const pct = Math.min((count / maxResults) * 100, 99);
      document.getElementById("progress-bar").style.width = pct + "%";
      appendLiveRow(count, msg.data);
    } else if (msg.event === "done") {
      es.close();
      document.getElementById("progress-bar").style.width = "100%";
      document.getElementById("progress-label").textContent = `Done — ${msg.total} records promoted.`;
      showExportBar(runId);
      resetStartBtn();
    } else if (msg.event === "error") {
      document.getElementById("progress-label").textContent =
        "Error: " + (msg.message || "unknown");
      es.close();
      resetStartBtn();
    } else if (msg.event === "closed") {
      es.close();
    }
  };

  es.onerror = () => {
    es.close();
    resetStartBtn();
  };
}

function appendLiveRow(n, rec) {
  const tbody = document.getElementById("live-tbody");
  const tr = tbody.insertRow();
  tr.innerHTML = `
    <td>${n}</td>
    <td title="${esc(rec.company)}"><strong>${esc(rec.company)}</strong></td>
    <td>${esc(rec.location)}</td>
    <td>${rec.email ? `<a href="mailto:${esc(rec.email)}" style="color:var(--accent);">${esc(rec.email)}</a>` : "—"}</td>
    <td>${rec.website_url ? `<a href="${esc(rec.website_url)}" target="_blank" style="color:var(--accent);">${esc(rec.website_url.slice(0, 40))}…</a>` : "—"}</td>
    <td><span class="badge badge--blue">${esc(rec.source || "")}</span></td>
  `;
}

function showExportBar(runId) {
  const bar = document.getElementById("export-bar");
  bar.style.display = "flex";
  document.getElementById("export-csv-btn").href = `/results/${runId}/export?format=csv`;
  document.getElementById("export-xlsx-btn").href = `/results/${runId}/export?format=xlsx`;
  document.getElementById("view-results-btn").href = `/results/${runId}`;
}

function resetStartBtn() {
  const btn = document.getElementById("start-btn");
  if (btn) {
    btn.disabled = false;
    btn.innerHTML = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="5 3 19 12 5 21 5 3"/></svg> Start Scrape';
  }
}

/* ── Sources page ─────────────────────────────────────────────── */

function addSource() {
  const url = document.getElementById("source-url").value.trim();
  if (!url) return;

  const btn = document.getElementById("add-btn");
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Generating…';
  setStatus("add-status", "Fetching page and generating adapter (this may take 30–60 s)…", "info");

  document.getElementById("source-preview").classList.remove("visible");

  fetch("/sources/add", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  })
    .then((r) => r.json())
    .then((data) => {
      btn.disabled = false;
      btn.textContent = "Generate Adapter";

      if (data.error) {
        setStatus("add-status", "Error: " + data.error, "error");
        return;
      }

      _candidateData = { slug: data.slug, url, candidate_path: data.candidate_path };

      setStatus("add-status", data.test_error ? "Adapter generated but test had an error." : "Adapter generated. Review sample records below.", data.test_error ? "warn" : "ok");

      document.getElementById("preview-slug").textContent = data.slug;
      const tbody = document.getElementById("preview-tbody");
      tbody.innerHTML = "";
      (data.sample_records || []).forEach((r) => {
        const tr = tbody.insertRow();
        tr.innerHTML = `<td>${esc(r.company)}</td><td>${esc(r.location)}</td><td>${esc(r.email)}</td><td>${esc(r.website_url)}</td>`;
      });

      const errEl = document.getElementById("test-error");
      if (data.test_error) {
        errEl.textContent = data.test_error;
        errEl.style.display = "block";
      } else {
        errEl.style.display = "none";
      }

      document.getElementById("source-preview").classList.add("visible");
    })
    .catch((e) => {
      btn.disabled = false;
      btn.textContent = "Generate Adapter";
      setStatus("add-status", "Request failed: " + e, "error");
    });
}

function approveAdapter() {
  if (!_candidateData) return;
  fetch("/sources/approve", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(_candidateData),
  })
    .then((r) => r.json())
    .then((data) => {
      if (data.error) { alert("Error: " + data.error); return; }
      location.reload();
    });
}

function rejectAdapter() {
  if (!_candidateData) return;
  fetch("/sources/reject", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ candidate_path: _candidateData.candidate_path }),
  }).then(() => {
    document.getElementById("source-preview").classList.remove("visible");
    _candidateData = null;
    setStatus("add-status", "Adapter rejected and deleted.", "warn");
  });
}

function testSource(name) {
  fetch(`/sources/test/${name}`)
    .then((r) => r.json())
    .then((data) => {
      const out = document.getElementById("test-output");
      document.getElementById("test-source-name").textContent = name;
      const tbody = document.getElementById("test-tbody");
      tbody.innerHTML = "";
      if (data.error) {
        tbody.innerHTML = `<tr><td colspan="4" style="color:var(--danger);">${esc(data.error)}</td></tr>`;
      } else {
        (data.records || []).forEach((r) => {
          const tr = tbody.insertRow();
          tr.innerHTML = `<td>${esc(r.company)}</td><td>${esc(r.location)}</td><td>${esc(r.email)}</td><td>${esc(r.website_url)}</td>`;
        });
      }
      out.style.display = "block";
      out.scrollIntoView({ behavior: "smooth" });
    });
}

function regenSource(name) {
  if (!confirm(`Force-regenerate adapter for "${name}"? This will call the Claude API.`)) return;
  fetch(`/sources/regen/${name}`, { method: "POST" })
    .then((r) => r.json())
    .then((data) => {
      if (data.error) alert("Error: " + data.error);
      else location.reload();
    });
}

function removeSource(name) {
  if (!confirm(`Remove source "${name}"? This will delete the adapter file.`)) return;
  fetch("/sources/remove", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  }).then(() => {
    const row = document.getElementById(`source-row-${name}`);
    if (row) row.remove();
  });
}

/* ── Utilities ────────────────────────────────────────────────── */

function esc(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function setStatus(id, msg, type) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = msg;
  el.style.color =
    type === "error" ? "var(--danger)" :
    type === "warn"  ? "var(--warning)" :
    type === "ok"    ? "var(--success)" :
    "var(--text-muted)";
}
