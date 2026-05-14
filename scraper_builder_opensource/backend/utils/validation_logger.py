"""Track and persist selector-validation results."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import structlog

logger: structlog.stdlib.BoundLogger = structlog.get_logger(__name__)


class ValidationLogger:
    """Accumulate validation outcomes and export them as a report."""

    def __init__(self) -> None:
        self._entries: list[dict[str, Any]] = []

    def log_validation(
        self,
        field: str,
        selector: str,
        result: bool,
        details: str,
    ) -> None:
        """Record the outcome of a single field validation."""
        entry: dict[str, Any] = {
            "field": field,
            "selector": selector,
            "result": result,
            "details": details,
            "timestamp": time.time(),
        }
        self._entries.append(entry)
        logger.info(
            event="validation_result",
            field=field,
            selector=selector,
            result=result,
            details=details,
        )

    def get_report(self) -> dict[str, Any]:
        """Return the full validation report as a dictionary."""
        total = len(self._entries)
        passed = sum(1 for e in self._entries if e["result"])
        failed = total - passed
        return {
            "total": total,
            "passed": passed,
            "failed": failed,
            "pass_rate": round(passed / total, 4) if total else 0.0,
            "entries": list(self._entries),
        }

    def save_report(self, path: Path) -> None:
        """Serialise the report to a JSON file at *path*."""
        path.parent.mkdir(parents=True, exist_ok=True)
        report = self.get_report()
        path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        logger.info(event="validation_report_saved", path=str(path), total=report["total"])