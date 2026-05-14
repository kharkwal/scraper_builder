/**
 * Frontend JavaScript for Web Scraper Builder.
 */

(function () {
  "use strict";

  // ---------------------------------------------------------------------------
  // Configuration
  // ---------------------------------------------------------------------------

  const BACKEND_URL = window.location.origin; // proxied through Express
  const wsProtocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const WS_URL = `${wsProtocol}//${window.location.host}`;

  // ---------------------------------------------------------------------------
  // DOM references
  // ---------------------------------------------------------------------------

  const urlInput = document.getElementById("url-input");
  const projectInput = document.getElementById("project-input");
  const btnRecord = document.getElementById("btn-record");
  const btnStop = document.getElementById("btn-stop");
  const recordStatus = document.getElementById("record-status");
  const actionLog = document.getElementById("action-log");
  const networkLog = document.getElementById("network-log");
  const screenshotsGallery = document.getElementById("screenshots-gallery");
  const reviewSummary = document.getElementById("review-summary");
  const btnGenerate = document.getElementById("btn-generate");
  const skipTesting = document.getElementById("skip-testing");
  const progressContainer = document.getElementById("progress-container");
  const progressFill = document.getElementById("progress-fill");
  const progressMessage = document.getElementById("progress-message");
  const generatedCode = document.getElementById("generated-code");
  const codeOutput = document.getElementById("code-output");
  const btnTest = document.getElementById("btn-test");
  const testResults = document.getElementById("test-results");
  const testOutput = document.getElementById("test-output");
  const btnRefreshProjects = document.getElementById("btn-refresh-projects");
  const projectsList = document.getElementById("projects-list");

  // ---------------------------------------------------------------------------
  // State
  // ---------------------------------------------------------------------------

  let currentSessionId = null;
  let currentProject = null;
  let currentDomain = null;
  let ws = null;

  // ---------------------------------------------------------------------------
  // WebSocket
  // ---------------------------------------------------------------------------

  function connectWebSocket() {
    ws = new WebSocket(WS_URL);

    ws.onopen = function () {
      console.log("WebSocket connected");
    };

    ws.onmessage = function (event) {
      try {
        const data = JSON.parse(event.data);
        handleWSMessage(data);
      } catch (err) {
        console.error("WebSocket message parse error:", err);
      }
    };

    ws.onclose = function () {
      console.log("WebSocket closed, reconnecting in 3s...");
      setTimeout(connectWebSocket, 3000);
    };

    ws.onerror = function (err) {
      console.error("WebSocket error:", err);
    };
  }

  function handleWSMessage(data) {
    switch (data.event) {
      case "recording_started":
        setStatus("recording", "Recording...");
        break;
      case "recording_stopped":
        setStatus("stopped", "Recording stopped");
        updateReviewSummary(data);
        break;
      case "action":
        appendAction(data.action);
        break;
      default:
        console.log("Unknown WS event:", data);
    }
  }

  // ---------------------------------------------------------------------------
  // UI helpers
  // ---------------------------------------------------------------------------

  function setStatus(type, text) {
    recordStatus.textContent = text;
    recordStatus.className = `status-badge status-badge--${type}`;
    recordStatus.classList.remove("hidden");
  }

  function appendAction(action) {
    const li = document.createElement("li");
    li.className = "log-item";
    li.textContent = `[${action.type}] ${action.selector || action.url || ""} ${action.value || ""}`.trim();
    actionLog.appendChild(li);
    actionLog.scrollTop = actionLog.scrollHeight;
  }

  function appendNetworkEntry(entry) {
    const li = document.createElement("li");
    li.className = `log-item log-item--${entry.type}`;
    const label = entry.type === "request" ? `>> ${entry.method} ${entry.url}` : `<< ${entry.status} ${entry.url}`;
    li.textContent = label;
    networkLog.appendChild(li);
  }

  function updateReviewSummary(data) {
    reviewSummary.innerHTML = `
      <p><strong>Actions recorded:</strong> ${data.actionsCount || 0}</p>
      <p><strong>Network logs:</strong> ${data.networkLogsCount || 0}</p>
      <p><strong>Screenshots:</strong> ${data.screenshotsCount || 0}</p>
    `;
    btnGenerate.disabled = false;
    btnTest.disabled = false;
  }

  function showError(message) {
    const el = document.createElement("div");
    el.className = "toast toast--error";
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 5000);
  }

  // ---------------------------------------------------------------------------
  // API helpers
  // ---------------------------------------------------------------------------

  async function apiFetch(path, options) {
    try {
      const resp = await fetch(`${BACKEND_URL}${path}`, {
        headers: { "Content-Type": "application/json" },
        ...options,
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({ error: resp.statusText }));
        throw new Error(err.error || err.detail || resp.statusText);
      }
      return resp.json();
    } catch (err) {
      showError(err.message);
      throw err;
    }
  }

  // ---------------------------------------------------------------------------
  // Record handlers
  // ---------------------------------------------------------------------------

  btnRecord.addEventListener("click", async function () {
    const url = urlInput.value.trim();
    const project = projectInput.value.trim();
    if (!url || !project) {
      showError("Please enter a URL and project name.");
      return;
    }

    btnRecord.disabled = true;
    btnStop.disabled = false;
    actionLog.innerHTML = "";
    networkLog.innerHTML = "";
    screenshotsGallery.innerHTML = "";

    try {
      const data = await apiFetch("/api/record/start", {
        method: "POST",
        body: JSON.stringify({ url, projectName: project }),
      });
      currentSessionId = data.sessionId;
      currentProject = project;
      currentDomain = data.domain;
      setStatus("recording", "Recording...");
    } catch {
      btnRecord.disabled = false;
      btnStop.disabled = true;
    }
  });

  btnStop.addEventListener("click", async function () {
    if (!currentSessionId) return;
    btnStop.disabled = true;

    try {
      const data = await apiFetch("/api/record/stop", {
        method: "POST",
        body: JSON.stringify({ sessionId: currentSessionId }),
      });
      setStatus("stopped", "Stopped");
      updateReviewSummary(data);
      currentSessionId = null;
    } catch {
      btnStop.disabled = false;
    }
    btnRecord.disabled = false;
  });

  // ---------------------------------------------------------------------------
  // Generate handlers
  // ---------------------------------------------------------------------------

  btnGenerate.addEventListener("click", async function () {
    if (!currentProject || !currentDomain) {
      showError("Record a session first.");
      return;
    }

    btnGenerate.disabled = true;
    progressContainer.classList.remove("hidden");
    progressFill.style.width = "0%";
    progressMessage.textContent = "Queuing generation...";

    try {
      const data = await apiFetch("/api/generate", {
        method: "POST",
        body: JSON.stringify({
          project_name: currentProject,
          domain: currentDomain,
          skip_testing: skipTesting.checked,
        }),
      });
      pollProgress(data.task_id, "generate");
    } catch {
      btnGenerate.disabled = false;
      progressContainer.classList.add("hidden");
    }
  });

  function pollProgress(taskId, type) {
    const endpoint = type === "generate" ? `/api/generate/progress/${taskId}` : `/api/test/result/${taskId}`;
    const interval = setInterval(async () => {
      try {
        const data = await apiFetch(endpoint);
        if (data.progress_percent != null) {
          progressFill.style.width = `${data.progress_percent}%`;
        }
        progressMessage.textContent = data.message || data.stage || data.status;

        if (data.status === "completed") {
          clearInterval(interval);
          onTaskComplete(type, data);
        } else if (data.status === "failed") {
          clearInterval(interval);
          onTaskFailed(type, data);
        }
      } catch {
        clearInterval(interval);
      }
    }, 2000);
  }

  function onTaskComplete(type, data) {
    if (type === "generate") {
      progressFill.style.width = "100%";
      progressMessage.textContent = "Generation complete!";
      btnGenerate.disabled = false;

      if (data.result && data.result.script) {
        codeOutput.textContent = data.result.script;
        generatedCode.classList.remove("hidden");
      }
    } else {
      displayTestResults(data);
    }
  }

  function onTaskFailed(type, data) {
    progressMessage.textContent = `Failed: ${data.message || "Unknown error"}`;
    progressFill.style.width = "100%";
    progressFill.classList.add("progress-bar__fill--error");
    btnGenerate.disabled = false;
    btnTest.disabled = false;
  }

  // ---------------------------------------------------------------------------
  // Test handlers
  // ---------------------------------------------------------------------------

  btnTest.addEventListener("click", async function () {
    if (!currentProject || !currentDomain) {
      showError("Record a session first.");
      return;
    }

    btnTest.disabled = true;
    progressContainer.classList.remove("hidden");
    progressFill.style.width = "0%";
    progressMessage.textContent = "Queuing test...";

    try {
      const data = await apiFetch("/api/test", {
        method: "POST",
        body: JSON.stringify({
          project_name: currentProject,
          domain: currentDomain,
        }),
      });
      pollProgress(data.task_id, "test");
    } catch {
      btnTest.disabled = false;
    }
  });

  function displayTestResults(data) {
    testResults.classList.remove("hidden");
    const success = data.success;
    testOutput.innerHTML = `
      <div class="test-result test-result--${success ? "pass" : "fail"}">
        <p><strong>Status:</strong> ${success ? "PASSED" : "FAILED"}</p>
        ${data.rows_extracted != null ? `<p><strong>Rows extracted:</strong> ${data.rows_extracted}</p>` : ""}
        ${data.output_sample ? `<pre class="code-inline">${escapeHtml(data.output_sample)}</pre>` : ""}
        ${data.issues && data.issues.length ? `<p><strong>Issues:</strong></p><ul>${data.issues.map((i) => `<li>${escapeHtml(i)}</li>`).join("")}</ul>` : ""}
        ${data.fix_attempts != null ? `<p><strong>Fix attempts:</strong> ${data.fix_attempts}</p>` : ""}
      </div>
    `;
    btnTest.disabled = false;
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  // ---------------------------------------------------------------------------
  // Projects list
  // ---------------------------------------------------------------------------

  async function loadProjects() {
    try {
      const data = await apiFetch("/api/projects");
      projectsList.innerHTML = "";
      (data.projects || []).forEach((name) => {
        const li = document.createElement("li");
        li.className = "project-item";
        li.textContent = name;
        li.addEventListener("click", () => {
          projectInput.value = name;
          currentProject = name;
        });
        projectsList.appendChild(li);
      });
    } catch {
      // silently ignore
    }
  }

  btnRefreshProjects.addEventListener("click", loadProjects);

  // ---------------------------------------------------------------------------
  // Init
  // ---------------------------------------------------------------------------

  connectWebSocket();
  loadProjects();
})();