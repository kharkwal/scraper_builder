# Coding Standards for Generated Scraper Scripts

All scraper scripts produced by the Web Scraper Builder must comply with the rules below.

## 1. HTTP Session Management

* Always use `requests.Session` for connection pooling and cookie persistence.
* Set a descriptive `User-Agent` header on the session.
* Include `Accept`, `Accept-Language`, and `Accept-Encoding` headers.

## 2. Error Handling

* Call `response.raise_for_status()` after every request.
* Wrap request logic in `try/except` blocks and log meaningful messages.
* Never silently swallow exceptions.

## 3. Retry with Exponential Backoff

* Attach `urllib3.util.retry.Retry` to the session adapter.
* Retry on status codes 429, 500, 502, 503, 504.
* Use a backoff factor of at least 1.0.

## 4. Rate Limiting

* Insert `time.sleep()` between consecutive requests.
* Default minimum delay: 1 second.
* Respect `Retry-After` headers when present.

## 5. Data Validation

* Validate that extracted records contain expected fields before saving.
* Drop rows where all fields are empty.
* Log the number of valid and dropped rows.

## 6. Output Formats

* Support CSV, JSON, and (optionally) Excel output.
* Use `csv.DictWriter` for CSV.
* Use `json.dump` with `indent=2` and `default=str` for JSON.

## 7. CLI Interface

* Use `argparse` for command-line arguments.
* Required arguments: `--output`, `--format`.
* Optional: `--max-pages`, `--verbose`.

## 8. Logging

* Use the `logging` module (not `print`).
* Configure with timestamp, level, and logger name.
* Log at INFO for normal operations, WARNING for anomalies, ERROR for failures.

## 9. Security

* No `eval()` or `exec()` calls.
* No `shell=True` in `subprocess` calls.
* No hardcoded credentials — use environment variables or config files.
* Sanitize file paths to prevent path traversal.

## 10. Code Quality

* Include module-level docstrings.
* Add type hints to all function signatures.
* Keep functions focused and under 50 lines.
* Use constants for magic values (URLs, delays, limits).