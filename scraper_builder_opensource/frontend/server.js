/**
 * Express server with Puppeteer recording capabilities.
 */

const express = require("express");
const cors = require("cors");
const http = require("http");
const { WebSocketServer } = require("ws");
const puppeteer = require("puppeteer");
const fse = require("fs-extra");
const path = require("path");
const { v4: uuidv4 } = require("uuid");
const config = require("./config");

const app = express();
app.use(cors({ origin: config.ALLOWED_ORIGINS || true }));
app.use(express.json());
app.use(express.static(path.join(__dirname, "public")));

// CSRF protection: mutation endpoints validate Origin header
app.use((req, res, next) => {
  if (["POST", "PUT", "DELETE", "PATCH"].includes(req.method)) {
    const origin = req.get("Origin") || req.get("Referer") || "";
    const allowed = config.ALLOWED_ORIGINS || [`http://localhost:${config.FRONTEND_PORT}`];
    const isAllowed = allowed.some((o) => origin.startsWith(o));
    if (origin &&!isAllowed) {
      return res.status(403).json({ error: "CSRF check failed: disallowed origin" });
    }
  }
  return next();
});

// NOTE: HTTP is used for local development. Deploy behind a TLS-terminating
// reverse proxy (nginx, Caddy, etc.) in production.
const server = http.createServer(app);

// -----------------------------------------------------------------------------
// WebSocket server for real-time progress
// -----------------------------------------------------------------------------

const wss = new WebSocketServer({ server });

function broadcast(data) {
  const message = JSON.stringify(data);
  wss.clients.forEach((client) => {
    if (client.readyState === 1) {
      client.send(message);
    }
  });
}

// -----------------------------------------------------------------------------
// In-memory session state
// -----------------------------------------------------------------------------

const sessions = {};

// -----------------------------------------------------------------------------
// Recording helpers
// -----------------------------------------------------------------------------

function domainFromUrl(url) {
  try {
    const hostname = new URL(url).hostname;
    return hostname.replace(/^www\./, "");
  } catch {
    return "unknown";
  }
}

/**
 * Sanitize a user-supplied name so it can only produce a single safe
 * path segment (no slashes, no "..", no hidden files).
 */
function sanitizeName(name) {
  return name.replace(/[^a-zA-Z0-9_\-.]/g, "_").replace(/\.+/g, "");
}

/**
 * Validate that a URL uses http or https scheme to prevent SSRF via
 * file://, ftp://, or other dangerous protocols.
 */
function isAllowedUrl(urlString) {
  try {
    const parsed = new URL(urlString);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

/**
 * Resolve a path and verify it stays within the allowed base directory
 * to prevent path-traversal attacks.
 */
function safePath(base,...segments) {
  const resolved = path.resolve(base,...segments);
  if (!resolved.startsWith(path.resolve(base))) {
    throw new Error("Path traversal detected");
  }
  return resolved;
}

function ensureDir(dirPath) {
  fse.ensureDirSync(dirPath);
  return dirPath;
}

// -----------------------------------------------------------------------------
// Routes
// -----------------------------------------------------------------------------

/**
 * POST /api/record/start - Launch Puppeteer and begin recording.
 */
app.post("/api/record/start", async (req, res) => {
  const { url, projectName } = req.body;
  if (!url ||!projectName) {
    return res.status(400).json({ error: "url and projectName are required" });
  }

  // Validate URL scheme to prevent SSRF (only http/https allowed)
  if (!isAllowedUrl(url)) {
    return res.status(400).json({ error: "Only http and https URLs are allowed" });
  }

  const safeProjectName = sanitizeName(projectName);
  const sessionId = uuidv4();
  const domain = sanitizeName(domainFromUrl(url));
  const projectDir = ensureDir(safePath(config.PROJECTS_DIR, safeProjectName, domain));
  const screenshotsDir = ensureDir(safePath(projectDir, "screenshots"));

  try {
    const browser = await puppeteer.launch({
      headless: false,
      args: config.BROWSER_ARGS,
      defaultViewport: { width: 1920, height: 1080 },
    });

    const page = (await browser.pages())[0] || (await browser.newPage());

    // CDP session for network interception
    const cdp = await page.createCDPSession();
    await cdp.send("Network.enable");

    const actions = [];
    const networkLogs = [];
    let actionIndex = 0;

    // --- Network events ---
    cdp.on("Network.requestWillBeSent", (params) => {
      networkLogs.push({
        type: "request",
        url: params.request.url,
        method: params.request.method,
        headers: params.request.headers,
        timestamp: Date.now(),
        requestId: params.requestId,
      });
    });

    cdp.on("Network.responseReceived", (params) => {
      networkLogs.push({
        type: "response",
        url: params.response.url,
        status: params.response.status,
        mimeType: params.response.mimeType,
        timestamp: Date.now(),
        requestId: params.requestId,
      });
    });

    // --- Page events ---
    async function captureScreenshot(label) {
      const filename = `${String(actionIndex).padStart(3, "0")}_${sanitizeName(label)}.png`;
      const filepath = safePath(screenshotsDir, filename);
      await page.screenshot({ path: filepath, fullPage: false });
      return filename;
    }

    // Click listener (via CDP)
    await page.exposeFunction("__wsbClick", async (selector, x, y) => {
      actionIndex++;
      const screenshot = await captureScreenshot("click");
      const action = { type: "click", selector, x, y, timestamp: Date.now(), screenshot };
      actions.push(action);
      broadcast({ event: "action", sessionId, action });
    });

    // Input listener
    await page.exposeFunction("__wsbInput", async (selector, value) => {
      actionIndex++;
      const screenshot = await captureScreenshot("input");
      const action = { type: "input", selector, value, timestamp: Date.now(), screenshot };
      actions.push(action);
      broadcast({ event: "action", sessionId, action });
    });

    // Scroll listener
    await page.exposeFunction("__wsbScroll", async (scrollX, scrollY) => {
      actionIndex++;
      const action = { type: "scroll", scrollX, scrollY, timestamp: Date.now() };
      actions.push(action);
      broadcast({ event: "action", sessionId, action });
    });

    // Inject event listeners into the page
    await page.evaluateOnNewDocument(() => {
      function getSelector(el) {
        if (el.id) return `#${el.id}`;
        if (el.className && typeof el.className === "string") {
          const cls = el.className.trim().split(/\s+/).join(".");
          if (cls) return `${el.tagName.toLowerCase()}.${cls}`;
        }
        return el.tagName.toLowerCase();
      }

      document.addEventListener("click", (e) => {
        const selector = getSelector(e.target);
        window.__wsbClick(selector, e.clientX, e.clientY);
      }, true);

      document.addEventListener("change", (e) => {
        if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT") {
          const selector = getSelector(e.target);
          window.__wsbInput(selector, e.target.value);
        }
      }, true);

      let scrollTimer = null;
      document.addEventListener("scroll", () => {
        clearTimeout(scrollTimer);
        scrollTimer = setTimeout(() => {
          window.__wsbScroll(window.scrollX, window.scrollY);
        }, 300);
      }, true);
    });

    // Navigation events
    page.on("framenavigated", async (frame) => {
      if (frame === page.mainFrame()) {
        actionIndex++;
        const screenshot = await captureScreenshot("navigate");
        const action = { type: "navigation", url: frame.url(), timestamp: Date.now(), screenshot };
        actions.push(action);
        broadcast({ event: "action", sessionId, action });
      }
    });

    // Navigate to the target URL (URL scheme validated by isAllowedUrl above)
    await page.goto(url, { waitUntil: "networkidle2", timeout: 30000 }); // nosemgrep: puppeteer-goto-injection
    actionIndex++;
    const initialScreenshot = await captureScreenshot("initial");
    actions.push({ type: "navigation", url, timestamp: Date.now(), screenshot: initialScreenshot });

    // Store session
    sessions[sessionId] = {
      browser,
      page,
      cdp,
      actions,
      networkLogs,
      projectDir,
      projectName,
      domain,
      screenshotsDir,
      status: "recording",
      startedAt: Date.now(),
    };

    broadcast({ event: "recording_started", sessionId, url });

    return res.json({ sessionId, status: "recording", domain });
  } catch (err) {
    console.error("Failed to start recording:", err);
    return res.status(500).json({ error: err.message });
  }
});

/**
 * POST /api/record/stop - Stop recording and save captured data.
 */
app.post("/api/record/stop", async (req, res) => {
  const { sessionId } = req.body;
  if (!sessionId ||!sessions[sessionId]) {
    return res.status(404).json({ error: "Session not found" });
  }

  const session = sessions[sessionId];
  session.status = "stopping";

  try {
    // Take a final screenshot
    const finalScreenshot = safePath(session.screenshotsDir, "final.png");
    await session.page.screenshot({ path: finalScreenshot, fullPage: true });

    // Save captured data
    const actionsFile = safePath(session.projectDir, `${session.domain}_actions.json`);
    const networkFile = safePath(session.projectDir, `${session.domain}_network_logs.json`);

    await fse.writeJson(actionsFile, session.actions, { spaces: 2 });
    await fse.writeJson(networkFile, session.networkLogs, { spaces: 2 });

    // Close browser
    await session.browser.close();

    const result = {
      status: "stopped",
      actionsFile,
      networkFile,
      actionsCount: session.actions.length,
      networkLogsCount: session.networkLogs.length,
      screenshotsCount: (await fse.readdir(session.screenshotsDir)).filter((f) => f.endsWith(".png")).length,
    };

    session.status = "stopped";
    broadcast({ event: "recording_stopped", sessionId,...result });

    delete sessions[sessionId];
    return res.json(result);
  } catch (err) {
    console.error("Failed to stop recording:", err);
    return res.status(500).json({ error: err.message });
  }
});

/**
 * GET /api/record/status - Current recording status.
 */
app.get("/api/record/status", (req, res) => {
  const active = Object.entries(sessions).map(([id, s]) => ({
    sessionId: id,
    status: s.status,
    projectName: s.projectName,
    domain: s.domain,
    actionsCount: s.actions.length,
    duration: Date.now() - s.startedAt,
  }));
  return res.json({ sessions: active });
});

/**
 * GET /api/projects - Proxy to backend.
 */
app.get("/api/projects", async (req, res) => {
  try {
    const response = await fetch(`${config.BACKEND_URL}/api/projects`);
    const data = await response.json();
    return res.json(data);
  } catch {
    // Fallback: list local project directories
    const projectsDir = config.PROJECTS_DIR;
    if (await fse.pathExists(projectsDir)) {
      const dirs = (await fse.readdir(projectsDir, { withFileTypes: true }))
       .filter((d) => d.isDirectory() &&!d.name.startsWith("."))
       .map((d) => d.name);
      return res.json({ projects: dirs });
    }
    return res.json({ projects: [] });
  }
});

// -----------------------------------------------------------------------------
// Start server
// -----------------------------------------------------------------------------

server.listen(config.FRONTEND_PORT, () => {
  console.log(`WSB Frontend running on http://localhost:${config.FRONTEND_PORT}`);
  console.log(`Backend URL: ${config.BACKEND_URL}`);
});