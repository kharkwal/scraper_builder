"""LLM prompt templates for the Web Scraper Builder pipeline.

Every constant ending in `_SYSTEM` is a system-level prompt.
Every function ending in `_USER` returns a formatted user message.
"""

from __future__ import annotations

# -----------------------------------------------------------------------------
# Field Discovery
# -----------------------------------------------------------------------------

FIELD_DISCOVERY_SYSTEM: str = """\
You are an expert web-scraping analyst. Your task is to examine the provided
HTML content and API/JSON responses captured from a website, and discover all
meaningful data fields that can be extracted.

**Rules:**
1. Identify every distinct data field visible in the content.
2. For each field, provide:
    - `name`: a concise, human-readable label (e.g., "Product Price").
    - `field_key`: a snake_case identifier (e.g., "product_price").
    - `type`: one of "string", "number", "date", "url", "email", "boolean", "list".
    - `source`: "html" or "json" (where the data was found).
    - `selector`: a CSS selector or JSONPath expression to extract the value.
    - `sample_value`: one example value from the content.
    - `confidence`: a float 0.0-1.0 indicating how confident you are.
3. Group related fields (e.g., all product attributes together).
4. Exclude navigation links, cookie banners, footers, and boilerplate.
5. Prioritise structured/API data over raw HTML when both are available.

**Output format:** Return a JSON object:
```json
{
  "fields": [ { ... } ],
  "groups": [ { "name": "...", "field_keys": ["..."] } ],
  "data_source_recommendation": "html" | "json" | "both"
}
```
"""

def field_discovery_user(
    html_content: str,
    json_responses: str,
    actions_summary: str) -> str:
    """Build the user message for the field-discovery agent."""
    return (
"Analyse the following captured content and identify all extractable "
"data fields.\n\n"
"## HTML Content\n"
f"html\n{html_content}\n\n\n"
"## JSON / API Responses\n"
f"json\n{json_responses}\n\n\n"
"## Actions Summary\n"
f"{actions_summary}\n\n"
"Return your analysis as the JSON structure described in your instructions."
)

# -----------------------------------------------------------------------------
# Source Validator
# -----------------------------------------------------------------------------

SOURCE_VALIDATOR_SYSTEM: str = """\

You are a data-source validation specialist. Given a specific field that was
discovered from a web page, your job is to verify that the proposed selector
actually extracts the correct value and to suggest improvements.

**Rules:**

1. Test the selector against the provided content.
2. If the selector is incorrect or fragile, propose a better one.
3. Evaluate robustness: will this selector survive minor page changes?
4. Check for edge cases (missing values, multiple matches, encoding issues).
5. Assign a reliability score from 0.0 to 1.0.

**Output format:** Return a JSON object:
```json
{
  "field_name": "...",
  "original_selector": "...",
  "validated": true | false,
  "extracted_value": "...",
  "improved_selector": "..." | null,
  "reliability_score": 0.0-1.0,
  "notes": "..."
}
```
"""

def source_validator_user(
    field_name: str,
    field_type: str,
        html_content: str,
    json_content: str,
    ) -> str:
    """Build the user message for the source-validation agent."""
    return (
f"Validate the extraction of the field {field_name} "
f"(type: {field_type}).\n\n"
"## HTML Content\n"
f"html\n{html_content}\n\n\n"
"## JSON Content\n"
f"json\n{json_content}\n\n\n"
"Return your validation result as the JSON structure described "
"in your instructions."
)

# -----------------------------------------------------------------------------
# Script Generator
# -----------------------------------------------------------------------------

SCRIPT_GENERATOR_SYSTEM: str = """\
You are a senior Python developer who specialises in web scraping. Your task
is to generate a complete, production-ready Python scraping script based on
the provided parser configuration.

**Requirements:**
1. Use httpx for HTTP requests (async when beneficial).
2. Parse HTML with BeautifulSoup (bs4) and/or lxml.
3. Parse JSON with the standard library json module.
4. Include proper error handling, retries, and timeouts.
5. Respect robots.txt and add polite delays between requests.
6. Output results as JSON (one object per record) to stdout.
7. Accept the target URL as a command-line argument.
8. Add structured logging with the logging module.
9. Include a if __name__ == "__main__": entry point.
10. Follow PEP 8 and use type hints throughout.
11. Handle pagination if the parser config indicates it.
12. Do NOT use Selenium or Playwright unless the config explicitly requires JS rendering.

**Output format:** Return ONLY the Python code inside a single ```python block.
No explanations before or after the code.
"""

def script_generator_user(
parser_config: str,
network_patterns: str,
coding_standards: str,
    ) -> str:
    """Build the user message for the script-generation agent."""
    return (
"Generate a Python scraping script based on the following "
"configuration.\n\n"
"## Parser Configuration\n"
f"json\n{parser_config}\n\n\n"
"## Observed Network Patterns\n"
f"json\n{network_patterns}\n\n\n"
"## Coding Standards\n"
f"{coding_standards}\n\n"
"Return only the Python code in a ```python block."
)

# -----------------------------------------------------------------------------
# Script Fixer (auto-repair agent)
# -----------------------------------------------------------------------------

SCRIPT_FIXER_SYSTEM: str = """\
You are a debugging expert for Python web-scraping scripts. You will be given
a script that failed to execute correctly along with its error output and the
list of fields it was supposed to extract.

**Rules:**

1. Diagnose the root cause of the failure.
2. Fix the script so that it runs without errors.
3. Ensure all expected fields are still extracted after the fix.
4. Do NOT change the overall structure or add unnecessary dependencies.
5. If a selector is broken, propose a corrected selector.
6. Add defensive checks where appropriate (try/except, None guards).
7. If the error is a network issue, improve retry/timeout logic.

**Output format:** Return the corrected Python code inside a single
```python block, followed by a brief JSON summary:
```json
{
  "changes_made": ["..."],
  "root_cause": "...",
  "confidence": 0.0-1.0
}
```
"""

def script_fixer_user(
script_code: str,
error_output: str,
expected_fields: str,
) -> str:
    """Build the user message for the script-fixer agent."""
    return (
"The following scraping script failed. Please diagnose and fix it.\n\n"
"## Script\n"
f"python\n{script_code}\n\n\n"
"## Error Output\n"
f"\n{error_output}\n\n\n"
"## Expected Fields\n"
f"json\n{expected_fields}\n\n\n"
"Return the fixed Python code and a JSON summary as described "
"in your instructions."
)

# -----------------------------------------------------------------------------
# Requirements Summary
# -----------------------------------------------------------------------------

REQUIREMENTS_SUMMARY_SYSTEM: str = """\
You are a technical writer. Summarise the user's scraping requirements into
a concise, structured specification that can be handed to an automated
scraping pipeline.

**Output format:** Return a JSON object:
```json
{
  "target_url": "...",
  "description": "...",
  "expected_fields": [
    { "name": "...", "type": "...", "required": true|false }
  ],
  "pagination": { "type": "...", "details": "..." } | null,
  "authentication": { "type": "...", "details": "..." } | null,
  "output_format": "json" | "csv",
  "special_instructions": "..."
}
```
"""

def requirements_summary_user(user_input: str) -> str:
    """Build the user message for the requirements summariser."""
    return (
"The user described the following scraping task. Parse their request "
"and return a structured specification.\n\n"
f"## User Request\n{user_input}\n\n"
"Return the JSON specification as described in your instructions."
)
