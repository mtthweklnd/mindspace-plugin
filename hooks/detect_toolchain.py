"""Language-agnostic project toolchain auto-detector for Project MINDSPACE.

Inspects repository marker files and locally available executables on PATH to
discover formatters, linters, typecheckers, test runners, and fast per-file
verifiers. Can be imported by hooks or executed directly as a CLI:

    python3 hooks/detect_toolchain.py [repo_path]
"""

from __future__ import annotations

import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from mindspace_lib import find_repo_root, load_repo_config


def _has(binary: str) -> bool:
    return shutil.which(binary) is not None


def _python_bin() -> str:
    return sys.executable or ("python3" if _has("python3") else "python")


def detect_toolchain(repo_path: Path) -> dict[str, Any]:
    """Auto-detect ecosystems and available commands in `repo_path`."""
    root = find_repo_root(repo_path)
    config = load_repo_config(root)

    ecosystems: list[str] = []
    formatters: list[str] = []
    linters: list[str] = []
    typecheckers: list[str] = []
    tests: list[str] = []

    # Python
    has_python = (
        any(
            (root / marker).exists()
            for marker in ("pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "pytest.ini", "ruff.toml")
        )
        or any(root.glob("*.py"))
        or any(root.glob("*/*.py"))
    )
    if has_python:
        ecosystems.append("python")
        if _has("ruff"):
            formatters.append("ruff format --check .")
            linters.append("ruff check .")
        elif _has("flake8"):
            linters.append("flake8")
        if _has("black") and "ruff format --check ." not in formatters:
            formatters.append("black --check .")
        if _has("pyright"):
            typecheckers.append("pyright")
        elif _has("mypy"):
            typecheckers.append("mypy .")
        if _has("pytest"):
            tests.append("pytest")
        elif (root / "tests").is_dir():
            tests.append("python3 -m unittest discover -s tests")
        else:
            tests.append("python3 -m unittest discover")

    # JavaScript / TypeScript
    pkg_json = root / "package.json"
    if pkg_json.is_file():
        ecosystems.append("javascript/typescript")
        scripts: dict[str, Any] = {}
        try:
            pkg = json.loads(pkg_json.read_text(encoding="utf-8"))
            if isinstance(pkg, dict) and isinstance(pkg.get("scripts"), dict):
                scripts = pkg["scripts"]
        except (OSError, json.JSONDecodeError):
            pass

        if (root / "biome.json").is_file() and _has("biome"):
            formatters.append("biome format .")
            linters.append("biome check .")
        if "lint" in scripts and _has("npm"):
            linters.append("npm run lint")
        elif _has("eslint"):
            linters.append("eslint .")
        if "format:check" in scripts and _has("npm"):
            formatters.append("npm run format:check")
        elif _has("prettier"):
            formatters.append("prettier --check .")
        if (root / "tsconfig.json").is_file():
            if "typecheck" in scripts and _has("npm"):
                typecheckers.append("npm run typecheck")
            elif _has("tsc"):
                typecheckers.append("tsc --noEmit")
        if "test" in scripts and _has("npm"):
            tests.append("npm test")

    # Rust
    if (root / "Cargo.toml").is_file():
        ecosystems.append("rust")
        if _has("cargo"):
            formatters.append("cargo fmt --check")
            linters.append("cargo clippy --all-targets")
            typecheckers.append("cargo check --all-targets")
            tests.append("cargo test")

    # Go
    if (root / "go.mod").is_file():
        ecosystems.append("go")
        if _has("gofmt"):
            formatters.append("gofmt -l .")
        if _has("go"):
            linters.append("go vet ./...")
            tests.append("go test ./...")

    # R
    if (root / "DESCRIPTION").is_file() or (root / ".lintr").is_file():
        ecosystems.append("r")
        if _has("Rscript"):
            linters.append('Rscript -e "lintr::lint_package()"')
            tests.append('Rscript -e "testthat::test_local()"')

    return {
        "repoRoot": str(root),
        "ecosystems": ecosystems,
        "formatters": formatters,
        "linters": linters,
        "typecheckers": typecheckers,
        "tests": tests,
        "customVerifyCommands": config.get("verifyCommands", {}),
    }


def verify_file(file_path: Path, repo_root: Path, timeout: int = 20) -> dict[str, Any]:
    """Run a fast, deterministic syntax/lint check on a single edited file.

    Returns dict: {"status": "pass"|"fail"|"skip", "command": str, "output": str}.
    """
    resolved = file_path.resolve(strict=False)
    if not resolved.is_file():
        return {"status": "skip", "command": "", "output": "File does not exist on disk."}

    ext = resolved.suffix.lower()
    config = load_repo_config(repo_root)
    custom_cmds: dict[str, str] = config.get("verifyCommands", {})

    # 1. Custom repo override via .mindspace.json
    if ext in custom_cmds:
        template = custom_cmds[ext]
        cmd_str = template.replace("{file}", shlex.quote(str(resolved)))
        try:
            proc = subprocess.run(
                cmd_str,
                cwd=str(repo_root),
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            combined = (proc.stdout + "\n" + proc.stderr).strip()
            return {
                "status": "pass" if proc.returncode == 0 else "fail",
                "command": cmd_str,
                "output": combined[:2000],
            }
        except (OSError, subprocess.SubprocessError) as exc:
            return {"status": "fail", "command": cmd_str, "output": str(exc)}

    # 2. Built-in zero-dependency JSON verification
    if ext == ".json":
        try:
            json.loads(resolved.read_text(encoding="utf-8"))
            return {"status": "pass", "command": "python3:json.loads", "output": ""}
        except (OSError, json.JSONDecodeError) as exc:
            return {"status": "fail", "command": "python3:json.loads", "output": str(exc)}

    # 3. Language-specific fast verifiers
    commands_to_run: list[list[str]] = []

    if ext == ".py":
        commands_to_run.append([_python_bin(), "-m", "py_compile", str(resolved)])
        if _has("ruff"):
            commands_to_run.append(["ruff", "check", str(resolved)])
    elif ext in {".js", ".mjs", ".cjs"}:
        if (repo_root / "biome.json").is_file() and _has("biome"):
            commands_to_run.append(["biome", "check", str(resolved)])
        elif _has("node"):
            commands_to_run.append(["node", "--check", str(resolved)])
    elif ext in {".ts", ".tsx", ".jsx"}:
        if (repo_root / "biome.json").is_file() and _has("biome"):
            commands_to_run.append(["biome", "check", str(resolved)])
        elif _has("eslint") and any(
            (repo_root / f).exists()
            for f in ("eslint.config.js", "eslint.config.mjs", ".eslintrc.json", ".eslintrc.js")
        ):
            commands_to_run.append(["eslint", str(resolved)])
    elif ext == ".go":
        if _has("gofmt"):
            commands_to_run.append(["gofmt", "-e", str(resolved)])
    elif ext == ".rs":
        if (repo_root / "Cargo.toml").is_file() and _has("cargo"):
            commands_to_run.append(["cargo", "check", "--quiet"])
    elif ext == ".sh":
        if _has("shellcheck"):
            commands_to_run.append(["shellcheck", str(resolved)])
        elif _has("bash"):
            commands_to_run.append(["bash", "-n", str(resolved)])
    elif ext == ".r":
        if _has("Rscript"):
            escaped = str(resolved).replace("\\", "\\\\").replace("'", "\\'")
            commands_to_run.append(["Rscript", "-e", f"parse(file='{escaped}')"])

    if not commands_to_run:
        return {"status": "skip", "command": "", "output": f"No verifier configured for {ext or 'file'}."}

    ran: list[str] = []
    for argv in commands_to_run:
        display_cmd = " ".join(argv)
        ran.append(display_cmd)
        try:
            proc = subprocess.run(
                argv,
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return {"status": "fail", "command": display_cmd, "output": str(exc)}

        if proc.returncode != 0:
            combined = (proc.stdout + "\n" + proc.stderr).strip()
            return {
                "status": "fail",
                "command": display_cmd,
                "output": combined[:2000],
            }

    return {"status": "pass", "command": " && ".join(ran), "output": ""}


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    result = detect_toolchain(target)
    sys.stdout.write(json.dumps(result, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
