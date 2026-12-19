"""Remote, isolated Python execution for the owner command.

The bot process never evaluates submitted code. It forwards source to a separately
hosted Piston-compatible sandbox configured through EXEC_SANDBOX_URL.
"""
import os
from urllib.parse import urlparse

import aiohttp


MAX_SOURCE_LENGTH = 6_000
REQUEST_TIMEOUT_SECONDS = 10
RUN_TIMEOUT_MS = 3_000
RUN_MEMORY_LIMIT = 128 * 1024 * 1024


class SandboxError(RuntimeError):
    """Raised when the isolated execution service is unavailable or rejects a job."""


def validate_source(source: str) -> str:
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Reply to a code message or provide Python code after /exec.")
    if len(source) > MAX_SOURCE_LENGTH:
        raise ValueError(f"Code is too long (maximum {MAX_SOURCE_LENGTH} characters).")
    return source


def get_sandbox_url() -> str:
    base_url = os.getenv("EXEC_SANDBOX_URL", "").strip().rstrip("/")
    if not base_url:
        raise SandboxError(
            "The isolated execution service is not configured. "
            "Set EXEC_SANDBOX_URL to the private sandbox API URL."
        )

    parsed = urlparse(base_url)
    private_railway_host = bool(parsed.hostname and parsed.hostname.endswith(".railway.internal"))
    if parsed.scheme != "https" and not (parsed.scheme == "http" and private_railway_host):
        raise SandboxError(
            "EXEC_SANDBOX_URL must use HTTPS or a private Railway internal hostname."
        )
    if not parsed.netloc:
        raise SandboxError("EXEC_SANDBOX_URL is invalid.")
    return base_url if base_url.endswith("/api/v2") else f"{base_url}/api/v2"


async def execute_python(source: str) -> str:
    """Execute Python remotely with the sandbox's OS-level isolation and hard limits."""
    source = validate_source(source)
    base_url = get_sandbox_url()
    token = os.getenv("EXEC_SANDBOX_TOKEN", "").strip()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)

    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            async with session.get(f"{base_url}/runtimes") as response:
                if response.status != 200:
                    raise SandboxError(f"Sandbox runtime lookup failed (HTTP {response.status}).")
                runtimes = await response.json(content_type=None)

            python_runtime = next(
                (
                    runtime for runtime in runtimes
                    if str(runtime.get("language", "")).lower() == "python"
                ),
                None,
            )
            if not python_runtime:
                raise SandboxError("The sandbox does not have a Python runtime installed.")

            payload = {
                "language": python_runtime["language"],
                "version": python_runtime["version"],
                "files": [{"name": "main.py", "content": source}],
                "stdin": "",
                "args": [],
                "run_timeout": RUN_TIMEOUT_MS,
                "compile_timeout": RUN_TIMEOUT_MS,
                "run_memory_limit": RUN_MEMORY_LIMIT,
                "compile_memory_limit": RUN_MEMORY_LIMIT,
            }
            async with session.post(f"{base_url}/execute", json=payload) as response:
                if response.status != 200:
                    raise SandboxError(f"Sandbox execution failed (HTTP {response.status}).")
                result = await response.json(content_type=None)
    except asyncio.TimeoutError as exc:
        raise SandboxError("Execution service timed out. Try again later.") from exc
    except aiohttp.ClientError as exc:
        raise SandboxError("Could not connect to the isolated execution service.") from exc

    run = result.get("run") or {}
    compile_result = result.get("compile") or {}
    output = str(run.get("output") or compile_result.get("output") or "").strip()
    if not output:
        output = "Program finished with no output."
    exit_code = run.get("code")
    signal = run.get("signal")
    status = "Completed" if exit_code == 0 and not signal else "Finished with an error"
    return f"{status} (exit code: {exit_code if exit_code is not None else 'n/a'})\\n{output}"


import asyncio
