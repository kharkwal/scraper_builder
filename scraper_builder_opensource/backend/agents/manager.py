"""Pipeline orchestrator that coordinates all agents end-to-end."""

from __future__ import annotations

import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import structlog

from backend.agents.dynamic_validator import DynamicValidatorAgent, ValidationResult
from backend.agents.field_discovery import FieldDiscoveryAgent
from backend.agents.requirements_summarizer import RequirementsSummarizerAgent
from backend.agents.script_generator import ScriptGeneratorAgent
from backend.agents.script_merger import ScriptMergerAgent
from backend.agents.script_tester import ScriptTesterAgent, TestResult
from backend.agents.source_validator import SourceValidatorAgent
from backend.agents.test_script_generator import TestScriptGeneratorAgent
from backend.config.paths import ensure_project_dir, get_project_dir
from backend.config.settings import Settings
from backend.llm.client import AnthropicClient
from backend.utils.io import write_json, write_text
from backend.utils.source_finder import find_data_sources


ProgressCallback = Callable[[str, int, str], None]


@dataclass
class PipelineResult:
    """Final result of the full agent pipeline."""

    parser_config: dict[str, Any] = field(default_factory=dict)
    script_code: str = ""
    test_result: TestResult | None = None
    summary: str = ""
    design_plan: str = ""
    errors: list[str] = field(default_factory=list)


class AgentManager:
    """Create all agents and orchestrate the scraper-building pipeline."""

    # Pipeline stage definitions: (name, weight_for_progress)
    _STAGES: list[tuple[str, int]] = [
        ("find_sources", 5),
        ("discover_fields", 15),
        ("validate_sources", 15),
        ("build_config", 5),
        ("summarize", 10),
        ("generate_script", 15),
        ("validate_script", 5),
        ("generate_test_script", 10),
        ("test_and_fix", 15),
        ("save_outputs", 5),
    ]

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.log: structlog.BoundLogger = structlog.get_logger(component="AgentManager")

        self._llm = AnthropicClient(
            api_key=settings.anthropic_api_key,
            model=settings.llm_model,
        )

        self.field_discovery = FieldDiscoveryAgent(self._llm)
        self.source_validator = SourceValidatorAgent(self._llm)
        self.script_generator = ScriptGeneratorAgent(self._llm)
        self.script_tester = ScriptTesterAgent(self._llm)
        self.script_merger = ScriptMergerAgent(self._llm)
        self.test_script_gen = TestScriptGeneratorAgent(self._llm)
        self.requirements_summarizer = RequirementsSummarizerAgent(self._llm)
        self.dynamic_validator = DynamicValidatorAgent()

    async def run_pipeline(
        self,
        project_name: str,
        domain: str,
        actions: dict[str, Any],
        network_logs: dict[str, Any],
        *,
        skip_testing: bool = False,
        progress_callback: ProgressCallback | None = None,
    ) -> PipelineResult:
        """Run the complete scraper-building pipeline.

        Stages
        ------
        1. Find data sources from network logs
        2. Discover extractable fields
        3. Validate sources / selectors
        4. Build parser configuration
        5. Generate requirements summary
        6. Generate scraper script
        7. Static validation
        8. Generate test script
        9. Test and auto-fix loop (unless *skip_testing*)
        10. Save all outputs to project directory
        """
        result = PipelineResult()
        progress = self._make_progress_emitter(progress_callback)

        project_dir = get_project_dir(project_name)
        ensure_project_dir(project_name)

        # ---- 1. Find data sources -------------------------------------------
        progress("find_sources", 0, "Analysing network logs for data sources")
        try:
            data_sources = find_data_sources(network_logs)
            html_responses: list[str] = [
                s["content"] for s in data_sources if s.get("type") == "html"
            ]
            json_responses: list[dict[str, Any]] = [
                s["content"] for s in data_sources if s.get("type") == "json"
            ]

            self.log.info(
                "sources_found",
                html=len(html_responses),
                json=len(json_responses),
            )
        except Exception as exc:
            self._record_error(result, stage="find_sources", exc=exc)
            return result

        progress("find_sources", 5, "Data sources identified")

        # ---- 2. Discover fields ---------------------------------------------
        progress("discover_fields", 5, "Discovering extractable fields")
        try:
            actions_summary = self._summarize_actions(actions)
            fields = await self.field_discovery.discover_fields(
                html_responses, json_responses, actions_summary
            )
        except Exception as exc:
            self._record_error(result, stage="discover_fields", exc=exc)
            return result

        progress("discover_fields", 20, f"Discovered {len(fields)} fields")

        # ---- 3. Validate sources --------------------------------------------
        progress("validate_sources", 20, "Validating selectors for fields")
        try:
            validated_fields = await self.source_validator.validate_sources(
                fields, html_responses, json_responses
            )
        except Exception as exc:
            self._record_error(result, stage="validate_sources", exc=exc)
            validated_fields = fields  # fall back to unvalidated
        
        progress("validate_sources", 35, "Source validation complete")

        # ---- 4. Build parser config -----------------------------------------
        progress("build_config", 35, "Building parser configuration")
        parser_config = self._build_parser_config(
            domain, validated_fields, data_sources
        )
        result.parser_config = parser_config
        progress("build_config", 40, "Parser configuration ready")

        # ---- 5. Summarise requirements --------------------------------------
        progress("summarize", 40, "Generating requirements summary")
        try:
            result.summary = await self.requirements_summarizer.summarize(
                actions, network_logs, parser_config
            )
            result.design_plan = result.summary
        except Exception as exc:
            self._record_error(result, stage="summarize", exc=exc)
            result.summary = "Summary generation failed."
        
        progress("summarize", 50, "Summary generated")

        # ---- 6. Generate script ---------------------------------------------
        progress("generate_script", 50, "Generating scraper script")
        coding_standards = (
            "Use requests + BeautifulSoup for HTML scraping. "
            "Use requests for JSON APIs. "
            "Include error handling, rate limiting (1 s between requests), "
            "and retry logic (3 attempts with exponential backoff). "
            "Output results as JSON to stdout. "
            "Use argparse for CLI arguments."
        )
        try:
            result.script_code = await self.script_generator.generate_script(
                parser_config, network_logs, coding_standards
            )
        except Exception as exc:
            self._record_error(result, stage="generate_script", exc=exc)
            return result

        progress("generate_script", 65, "Script generated")

        # ---- 7. Static validation -------------------------------------------
        progress("validate_script", 65, "Validating script (static analysis)")
        validation: ValidationResult = self.dynamic_validator.validate_script(
            result.script_code
        )

        if not validation.valid:
            for issue in validation.issues:
                result.errors.append(f"Validation: {issue}")
            self.log.warning("static_validation_failed", issues=validation.issues)
        
        if validation.warnings:
            self.log.info("static_validation_warnings", warnings=validation.warnings)
        
        progress("validate_script", 70, "Static validation complete")

        # ---- 8. Generate test script ----------------------------------------
        progress("generate_test_script", 70, "Creating safety-limited test script")
        test_limits: dict[str, Any] = {
            "max_pages": 2,
            "max_requests": 10,
            "max_execution_seconds": 120,
            "max_records": 50,
            "timeout_seconds": 120,
        }

        try:
            test_script_code = await self.test_script_gen.generate_test_script(
                result.script_code, test_limits
            )
        except Exception as exc:
            self._record_error(result, stage="generate_test_script", exc=exc)
        
        progress("generate_test_script", 80, "Test script ready")

        # ---- 9. Test & auto-fix ---------------------------------------------
        if not skip_testing:
            progress("test_and_fix", 80, "Testing scraper script")
            try:
                test_script_path = project_dir / "test_scraper.py"
                write_text(test_script_path, test_script_code)

                expected_fields = [f["name"] for f in validated_fields if f.get("name")]

                test_result = await self.script_tester.test_and_fix_loop(
                    script_path=test_script_path,
                    expected_fields=expected_fields,
                    test_limits=test_limits,
                    max_attempts=3,
                )
                result.test_result = test_result

                if test_result.success:
                    fixed_code = _read_text_safe(test_script_path)
                    if fixed_code and fixed_code != test_script_code:
                        merged = await self.script_merger.merge_fix(
                            result.script_code, fixed_code
                        )
                        result.script_code = merged
                else:
                    for issue in test_result.issues:
                        result.errors.append(f"Test: {issue}")

            except Exception as exc:
                self._record_error(result, stage="test_and_fix", exc=exc)
            
            progress("test_and_fix", 95, "Testing complete")
        else:
            progress("test_and_fix", 95, "Testing skipped")

        # ---- 10. Save outputs -----------------------------------------------
        progress("save_outputs", 95, "Saving project files")
        try:
            self._save_outputs(project_dir, result, parser_config)
        except Exception as exc:
            self._record_error(result, stage="save_outputs", exc=exc)
        
        progress("save_outputs", 100, "Pipeline complete")

        return result

   # --------------------------------------------------------------------------
   # Internal helpers
   # -------------------------------------------------------------------------- 

    @staticmethod
    def _summarize_actions(actions: dict[str, Any]) -> str:
        """Create a brief textual summary of browser actions."""
        steps: list[str] = []
        action_list = actions.get("actions", actions.get("steps", []))
        if isinstance(action_list, list):
            for idx, action in enumerate(action_list[:30]):
                if isinstance(action, dict):
                    action_type = action.get("type", "unknown")
                    target = action.get("target", action.get("url", ""))
                    value = action.get("value", "")
                    steps.append(f"{idx}. {action_type}: {target} {value}".strip())
                else:
                    steps.append(f"{idx}. {action}")
        
        return "\n".join(steps) if steps else "No actions recorded."

    @staticmethod
    def _build_parser_config(
        domain: str,
        fields: list[dict[str, Any]],
        data_sources: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Assemble the parser configuration dict."""
        urls = list({s.get("url", "") for s in data_sources if s.get("url")})
        return {
            "domain": domain,
            "urls": urls,
            "fields": fields,
            "sources": [
                {
                    "url": s.get("url"),
                    "type": s.get("type"),
                    "method": s.get("method", "GET"),
                }
                for s in data_sources
            ],
        }

    @staticmethod
    def _save_outputs(
        project_dir: Path,
        result: PipelineResult,
        parser_config: dict[str, Any],
    ) -> None:
        """Persist pipeline artefacts to the project directory."""
        write_json(project_dir / "parser_config.json", parser_config)
        if result.script_code:
            write_text(project_dir / "scraper.py", result.script_code)
        if result.summary:
            write_text(project_dir / "summary.md", result.summary)
        
        meta: dict[str, Any] = {
            "has_script": bool(result.script_code),
            "test_success": result.test_result.success if result.test_result else None,
            "error_count": len(result.errors),
        }
        if result.errors:
            meta["errors"] = result.errors
        
        write_json(project_dir / "pipeline_meta.json", meta)

    def _record_error(
        self,
        result: PipelineResult,
        stage: str,
        exc: Exception,
    ) -> None:
        msg = f"[{stage}] {type(exc).__name__}: {exc}"
        result.errors.append(msg)
        self.log.error(
            "pipeline_stage_error",
            stage=stage,
            error=str(exc),
            traceback=traceback.format_exc(),
        )

    def _make_progress_emitter(self, callback: ProgressCallback | None):
        """Return a callable that emits progress via the callback and logger."""
        def _emit(stage: str, percent: int, message: str) -> None:
            self.log.info("pipeline_progress", stage=stage, percent=percent, message=message)
            if callback is not None:
                try:
                    callback(stage, percent, message)
                except Exception: # noqa: BLE001
                    pass
        
        return _emit


def _read_text_safe(path: Path) -> str | None:
    """Read text from *path*, returning None on failure."""
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None