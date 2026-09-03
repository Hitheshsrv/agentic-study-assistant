"""
Runs LLM- or user-authored Python snippets in an isolated subprocess with
hard resource limits, for things like quick simulations, unit conversions,
or demonstrating an algorithm.

Isolation layers (read this before trusting it with anything sensitive):

  1. Separate OS process, not `exec()`/`eval()` in-process — a crash or
     runaway loop in the snippet cannot touch this server's memory space.
  2. `resource.setrlimit` caps CPU time (RLIMIT_CPU), memory (RLIMIT_AS),
     max file size (RLIMIT_FSIZE) and process count (RLIMIT_NPROC) —
     applied inside the child via `preexec_fn` before the user code runs.
  3. A wall-clock timeout via `subprocess.run(timeout=...)` as a backstop
     in case CPU-limit signal handling doesn't fire fast enough (e.g. a
     tight sleep loop).
  4. The child's environment is stripped to a minimal PATH — no API keys
     or other secrets are inherited from this process's environment.

Honest limitation: this is process-level sandboxing (rlimits + timeout),
NOT a full security sandbox. It does not use seccomp, namespaces, or a
container, so it does not reliably block network access or filesystem
reads/writes within the user's own permissions. Do not expose this tool
on a multi-tenant or public-internet deployment without wrapping it in a
real container/VM sandbox (gVisor, Firecracker, Docker with a locked-down
seccomp profile, etc.) — that hardening is explicitly out of scope for
Phase 2 and flagged here so nobody mistakes this for production-safe
multi-tenant isolation.
"""

import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import Any

from app.config import settings

_MAX_OUTPUT_CHARS = 4000


def _preexec_fn(memory_limit_bytes: int, cpu_limit_seconds: int):
    """
    Returns a function to run in the child process after fork(), before
    exec() — this is where rlimits must be applied so they bind to the
    process that will actually run the user's code.
    """

    def _apply_limits():
        import resource

        # CPU time: (soft, hard) in seconds. Hard cap kills with SIGKILL
        # even if the process traps SIGXCPU.
        resource.setrlimit(
            resource.RLIMIT_CPU, (cpu_limit_seconds, cpu_limit_seconds + 1)
        )
        # Address space (approximates total memory usage).
        resource.setrlimit(
            resource.RLIMIT_AS, (memory_limit_bytes, memory_limit_bytes)
        )
        # Cap any file the script tries to write, to stop disk-fill attempts.
        max_file_bytes = 10 * 1024 * 1024  # 10MB
        resource.setrlimit(
            resource.RLIMIT_FSIZE, (max_file_bytes, max_file_bytes)
        )
        # Prevent fork bombs / subprocess spawning from the child.
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
        except (ValueError, OSError):
            # Some platforms (notably macOS) don't support RLIMIT_NPROC
            # the same way; degrade gracefully rather than failing setup.
            pass

    return _apply_limits


def run_python_code(code: str) -> dict[str, Any]:
    """
    Execute `code` in an isolated subprocess and capture stdout/stderr.

    Returns a dict with keys: stdout, stderr, exit_code, timed_out.
    Never raises — all failure modes (timeout, OOM kill, syntax error,
    runtime exception) are captured and returned as structured data so
    the calling LLM can see exactly what happened and, ideally, fix its
    own code on a follow-up turn.
    """
    cpu_limit = settings.CODE_EXEC_TIMEOUT_SECONDS
    memory_limit_bytes = settings.CODE_EXEC_MEMORY_LIMIT_MB * 1024 * 1024
    # Give the wall-clock watchdog a little headroom over the CPU limit,
    # so CPU-bound scripts get killed by RLIMIT_CPU (cleaner SIGKILL path)
    # before the blunter subprocess timeout fires.
    wall_clock_timeout = cpu_limit + 3

    with tempfile.TemporaryDirectory(prefix="study-assistant-exec-") as tmpdir:
        script_path = Path(tmpdir) / "snippet.py"
        script_path.write_text(textwrap.dedent(code))

        try:
            supports_preexec = sys.platform != "win32"
            result = subprocess.run(
                [sys.executable, "-I", str(script_path)],  # -I: isolated mode
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=wall_clock_timeout,
                env={"PATH": "/usr/bin:/bin"},
                preexec_fn=(
                    _preexec_fn(memory_limit_bytes, cpu_limit)
                    if supports_preexec
                    else None
                ),
            )
            return {
                "stdout": result.stdout[-_MAX_OUTPUT_CHARS:],
                "stderr": result.stderr[-_MAX_OUTPUT_CHARS:],
                "exit_code": result.returncode,
                "timed_out": False,
            }

        except subprocess.TimeoutExpired as e:
            return {
                "stdout": (e.stdout or "")[-_MAX_OUTPUT_CHARS:],
                "stderr": (
                    (e.stderr or "")[-_MAX_OUTPUT_CHARS:]
                    + f"\n[Execution killed: exceeded {wall_clock_timeout}s wall-clock limit]"
                ),
                "exit_code": None,
                "timed_out": True,
            }

        except Exception as e:
            return {
                "stdout": "",
                "stderr": f"Sandbox failed to launch subprocess: {e}",
                "exit_code": None,
                "timed_out": False,
            }
