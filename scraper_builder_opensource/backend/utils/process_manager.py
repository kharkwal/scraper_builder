"""Safe subprocess execution with timeout and memory limits."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from pathlib import Path

import psutil
import structlog

logger: structlog.stdlib.BoundLogger = structlog.get_logger(__name__)


@dataclass
class ProcessResult:
    """Outcome of a subprocess execution."""

    stdout: str = ""
    stderr: str = ""
    return_code: int = -1
    timed_out: bool = False
    duration_seconds: float = 0.0


class ProcessManager:
    """Execute scripts in isolated sub-processes with enforced limits."""

    async def run_script(
        self,
        script_path: Path,
        timeout: int = 120,
        max_memory_mb: int = 512,
    ) -> ProcessResult:
        """Run a Python script and capture its output.

        Parameters
        ----------
        script_path:
            Absolute path to the ``.py`` file.
        timeout:
            Maximum wall-clock seconds before the process is killed.
        max_memory_mb:
            Soft memory limit in MiB (best-effort enforcement via
            ``ulimit`` on Linux).
        """
        result = ProcessResult()
        start = time.monotonic()

        # Build the command. Use ulimit to set a virtual-memory cap on
        # platforms that support it (Linux). The limit is advisory --
        # the OS may or may not enforce it.
        memory_bytes = max_memory_mb * 1024 * 1024
        cmd = [
            "bash",
            "-c",
            f"ulimit -v {memory_bytes // 1024} 2>/dev/null; "
            f"exec python3 {str(script_path)}",
        ]

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout,
                )
                result.stdout = stdout_bytes.decode(encoding="utf-8", errors="replace")
                result.stderr = stderr_bytes.decode(encoding="utf-8", errors="replace")
                result.return_code = process.returncode or 0

            except asyncio.TimeoutError:
                logger.warning(
                    event="process_timeout",
                    script=str(script_path),
                    timeout=timeout,
                )
                process.kill()
                await process.wait()
                result.timed_out = True
                result.return_code = -9

        except OSError as exc:
            logger.error(event="process_start_failed", error=str(exc))
            result.stderr = str(exc)
            result.return_code = -1

        result.duration_seconds = round(time.monotonic() - start, 3)
        logger.info(
            event="script_executed",
            script=str(script_path),
            return_code=result.return_code,
            duration=result.duration_seconds,
            timed_out=result.timed_out,
        )

        return result

    def kill_stuck_processes(self, script_path: Path) -> int:
        """Kill any running processes whose command line contains *script_path*.

        Returns the number of processes killed.
        """
        killed = 0
        target = str(script_path)

        for proc in psutil.process_iter(["pid", "cmdline"]):
            try:
                cmdline = proc.info.get("cmdline") or []
                if any(target in arg for arg in cmdline):
                    proc.kill()
                    killed += 1
                    logger.info(event="killed_stuck_process", pid=proc.pid, script=target)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        return killed