/**
 * Frontend configuration.
 */

const path = require("path");

const config = {
  BACKEND_URL: process.env.BACKEND_URL || "http://localhost:8000",
  FRONTEND_PORT: parseInt(process.env.FRONTEND_PORT, 10) || 3000,
  PROJECTS_DIR: process.env.PROJECTS_DIR || path.resolve(__dirname, "..", "projects"),
  SCREENSHOTS_DIR: process.env.SCREENSHOTS_DIR || path.resolve(__dirname, "..", "projects"),
  ALLOWED_ORIGINS: process.env.ALLOWED_ORIGINS
    ? process.env.ALLOWED_ORIGINS.split(",")
    : null, // null = allow same-origin only (checked by CSRF middleware)
  BROWSER_ARGS: [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-gpu",
    "--disable-dev-shm-usage",
    "--disable-extensions",
    "--window-size=1920,1080",
  ],
};

module.exports = config;