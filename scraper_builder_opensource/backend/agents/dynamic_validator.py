"""Static analysis validator for generated scraper scripts."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field


@dataclass
class ValidationResult:
    """Outcome of static script validation."""

    valid: bool
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# Imports / calls that must never appear in generated scrapers.
_DANGEROUS_PATTERNS: list[tuple[str, str]] = [
    (r"\bos\.system\s*\(", "os.system() call detected - use subprocess.run() with shell=False"),
    (r"\bsubprocess\.[a-z]+\(.*shell\s*=\s*True", "subprocess with shell=True detected"),
    (r"\beval\s*\(", "eval() call detected"),
    (r"\bexec\s*\(", "exec() call detected"),
    (r"\b__import__\s*\(", "dynamic __import__() detected"),
    (r"\bcompile\s*\(", "compile() call detected - potential code execution"),
]


class DynamicValidatorAgent:
    """Perform static analysis on a generated scraper script.

    This agent does **not** execute the script. It parses the source
    with the `ast` module and applies pattern-based checks.
    """

    def validate_script(self, script_code: str) -> ValidationResult:
        """Validate *script_code* and return a :class:`ValidationResult`."""
        issues: list[str] = []
        warnings: list[str] = []

        # ---- Syntax check ---------------------------------------------------
        try:
            tree = ast.parse(script_code)
        except SyntaxError as exc:
            issues.append(f"Syntax error: {exc}")
            return ValidationResult(valid=False, issues=issues, warnings=warnings)

        # ---- Structural checks ----------------------------------------------
        if not self._has_imports(tree):
            issues.append("Script has no import statements")

        if not self._has_main_function(tree, script_code):
            warnings.append("Script does not define a main() function or if __name__ guard")

        if not self._has_error_handling(tree):
            warnings.append("Script has no try/except error handling")

        if not self._has_output_logic(script_code):
            warnings.append("Script does not appear to produce output (print/write/json.dump)")

        # ---- Safety checks --------------------------------------------------
        danger_issues = self._check_dangerous_patterns(script_code)
        issues.extend(danger_issues)

        # ---- Best-practice checks -------------------------------------------
        if not self._has_rate_limiting(script_code):
           warnings.append("No rate limiting detected (time.sleep / asyncio.sleep)")
           
        if not self._has_retry_logic(script_code):
              warnings.append("No retry logic detected")

        valid = len(issues) == 0
        return ValidationResult(valid=valid, issues=issues, warnings=warnings)

    # -----------------------------------------------------------------------------
    # Check helpers
    # -----------------------------------------------------------------------------

    @staticmethod
    def _has_imports(tree: ast.Module) -> bool:
        return any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in ast.walk(tree))

    @staticmethod
    def _has_main_function(tree: ast.Module, code: str) -> bool:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name == "main":
                    return True
        return 'if __name__' in code

    @staticmethod
    def _has_error_handling(tree: ast.Module) -> bool:
        return any(isinstance(node, ast.Try) for node in ast.walk(tree))

    @staticmethod
    def _has_output_logic(code: str) -> bool:
        patterns = [
            r"\bprint\s*\(",
            r"\bjson\.dump\s*\(",
            r"\bjson\.dumps\s*\(",
            r"\.write\s*\(",
            r"\bcsv\.writer\b",
            r"\bto_csv\s*\(",
            r"\bto_json\s*\(",
        ]
        return any(re.search(p, code) for p in patterns)

    @staticmethod
    def _check_dangerous_patterns(code: str) -> list[str]:
        found: list[str] = []
        for pattern, message in _DANGEROUS_PATTERNS:
            if re.search(pattern, code):
                found.append(message)
        return found

    @staticmethod
    def _has_rate_limiting(code: str) -> bool:
        return bool(
            re.search(r"\btime\.sleep\s*\(", code)
            or re.search(r"\basyncio\.sleep\s*\(", code)
            or re.search(r"\bsleep\s*\(", code)
        )

    @staticmethod
    def _has_retry_logic(code: str) -> bool:
        return bool(
            re.search(r"\bretry\b", code, re.IGNORECASE)
            or re.search(r"\btenacity\b", code)
            or re.search(r"\bbackoff\b", code)
            or re.search(r"\bfor\s+.*attempt\b", code)
            or re.search(r"\bmax_retries\b", code)
        )