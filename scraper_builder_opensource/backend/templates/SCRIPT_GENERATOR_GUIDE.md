## 1. Analysing Network Patterns

### 1.1 Identify Data-Bearing Requests

1. Filter network logs to `GET` and `POST` requests returning status 200.
2. Separate HTML document responses (`content-type: text/html`) from API responses (`content-type: application/json`).
3. Rank requests by relevance — prefer those whose response body contains field values discovered during the field-discovery step.

### 1.2 Detect Pagination Signals

Look for these indicators in the network log sequence:

| Signal | Pagination Type |
| :--- | :--- |
| Query param increments (`page=1`, `page=2`) | Offset |
| Query param `offset` or `start` changes | Offset |
| JSON field `next_cursor` / `cursor` in response | Cursor |
| JSON field `next` or `next_page` containing a URL | Next-URL |
| `Link` header with `rel="next"` | Next-URL |
| No change across requests | None |

### 1.3 Detect Authentication

| Signal | Auth Type |
| :--- | :--- |
| `Authorization: Bearer <token>` header | Bearer |
| `Authorization: Basic <b64>` header | Basic |
| `Cookie` header with session values | Cookie |
| `x-api-key` or `apikey` query parameter | API Key |
| Login POST followed by session cookies | Form Login |

---

## 2. Generating Authentication Code

### Bearer Token
```python
session.headers["Authorization"] = f"Bearer {os.environ['API_TOKEN']}"
```

### Cookie-Based
```python
session.cookies.update({"session_id": os.environ["SESSION_COOKIE"]})
```

### API Key
```python
session.params["api_key"] = os.environ["API_KEY"]
```

> Credentials must **never** be hardcoded. Always read from environment variables or a configuration file.

---

## 3. Handling Pagination

### 3.1 Offset Pagination
```python
for page in range(1, max_pages + 1):
    url = f"{base_url}?page={page}"
    data = extract_data(session, url)
    if not data:
        break
    all_data.extend(data)
    time.sleep(rate_limit)
```

### 3.2 Cursor Pagination
```python
cursor: str | None = None
while True:
    params = {"cursor": cursor} if cursor else {}
    response = session.get(base_url, params=params, timeout=30)
    response.raise_for_status()
    body = response.json()
    all_data.extend(body["results"])
    cursor = body.get("next_cursor")
    if not cursor:
        break
    time.sleep(rate_limit)
```

### 3.3 Next-URL Pagination
```python
url: str | None = base_url
while url:
    data = extract_data(session, url)
    all_data.extend(data)
    url = get_next_url(response) # parse from JSON or Link header
    time.sleep(rate_limit)
```

---

## 4. Structuring the Output Script

The generated script must follow the template defined in `backend/templates/downloader_template.py` and comply with the coding standards in `CODING_STANDARDS.md`.

### Required Sections
1. **Imports** — only standard library and `requests` / `lxml` / `beautifulsoup4`.
2. **Session setup** — with retry adapter and proper headers.
3. **Authentication** — environment-variable driven, matching the detected auth type.
4. **Extraction function** — uses the validated selectors (XPath, CSS, or JSONPath).
5. **Pagination function** — implements the detected pagination strategy.
6. **Output writers** — CSV and JSON at minimum.
7. **Validation** — drop empty rows, log statistics.
8. **CLI** — `argparse` with `--output`, `--format`, `--max-pages`, `--verbose`.
9. **Main** — orchestrates session creation, scraping, validation, and output.

### Placeholder Substitution
The template uses `${placeholder}` syntax. The generator must supply values for every placeholder listed in the template module's docstring.

---

## 5. Quality Checks

Before returning the script the agent should verify:
* [ ] All placeholders have been substituted.
* [ ] No credentials are hardcoded.
* [ ] `response.raise_for_status()` is called after every request.
* [ ] Rate limiting (`time.sleep`) is present between requests.
* [ ] The script is syntactically valid Python.