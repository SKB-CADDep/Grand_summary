"""Установка зависимостей в текущий интерпретатор (в т.ч. при запуске из PyCharm)."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Имена модулей для import. Должны покрывать все пакеты из requirements.txt
# и прямые импорты программы (имя модуля ≠ имя pip: docx, multipart).
CORE_MODULES = (
    "fastapi",
    "uvicorn",
    "pydantic",
    "sqlalchemy",
    "openpyxl",
    "docx",
    "reportlab",
    "pytest",
    "httpx",
    "multipart",
    "starlette",
    "PyQt6",
)
# Нужен только для «Связаться с ОАП». Без него программа запускается.
OPTIONAL_MODULES = ("win32com",) if sys.platform == "win32" else ()


def _project_root() -> Path:
    from src.paths import project_root

    return project_root()


def requirements_path() -> Path:
    return _project_root() / "requirements.txt"


def _marker_path() -> Path:
    digest = hashlib.sha256(sys.prefix.encode("utf-8", "replace")).hexdigest()[:16]
    folder = _project_root() / ".bootstrap"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{digest}.sha256"


def _requirements_hash() -> str:
    raw = requirements_path().read_bytes() if requirements_path().is_file() else b""
    return hashlib.sha256(raw).hexdigest()


def _missing(names: tuple[str, ...]) -> list[str]:
    import importlib.util

    missing: list[str] = []
    for name in names:
        try:
            module_spec = importlib.util.find_spec(name)
        except ModuleNotFoundError:
            module_spec = None
        if module_spec is None:
            missing.append(name)
    return missing


def _core_missing() -> list[str]:
    return _missing(CORE_MODULES)


def _optional_missing() -> list[str]:
    return _missing(OPTIONAL_MODULES)


def _write_marker() -> None:
    _marker_path().write_text(f"{_requirements_hash()}\n{sys.executable}\n", encoding="utf-8")


def _marker_matches() -> bool:
    marker = _marker_path()
    if not marker.is_file():
        return False
    expected = f"{_requirements_hash()}\n{sys.executable}\n"
    return marker.read_text(encoding="utf-8") == expected


def _run(cmd: list[str], cwd: Path | None = None) -> None:
    print("[env]", " ".join(cmd), flush=True)
    result = subprocess.run(cmd, cwd=str(cwd) if cwd else None)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def _pip_install(args: list[str]) -> int:
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--default-timeout",
        "60",
        *args,
    ]
    print("[env]", " ".join(cmd), flush=True)
    return subprocess.run(cmd).returncode


def ensure_python_packages(*, force: bool = False) -> None:
    if getattr(sys, "frozen", False):
        return
    if os.environ.get("GRAND_SUMMARY_SKIP_BOOTSTRAP") == "1" and not force:
        return
    req = requirements_path()
    if not req.is_file():
        print("[env] нет requirements.txt — пропускаю установку пакетов", flush=True)
        return
    missing = _core_missing()
    optional = _optional_missing()
    if not force and not missing and _marker_matches():
        if optional:
            print("[env] нет пакетов: " + ", ".join(optional) + " — пропускаю, программа запустится", flush=True)
        return
    if not force and not missing:
        if optional:
            print(
                "[env] нет пакетов: "
                + ", ".join(optional)
                + " (кнопка «Связаться с ОАП»). Запуск без установки с pypi.org.",
                flush=True,
            )
        _write_marker()
        return
    print(f"[env] интерпретатор: {sys.executable}", flush=True)
    print("[env] нет пакетов: " + ", ".join(missing + optional), flush=True)
    print("[env] устанавливаю зависимости из requirements.txt…", flush=True)
    code = _pip_install(["-r", str(req)])
    still = _core_missing()
    if still:
        print("[env] не установились: " + ", ".join(still), file=sys.stderr, flush=True)
        if code != 0:
            print(
                "[env] pip не скачал пакеты (часто нет доступа к pypi.org с рабочего ПК).\n"
                "Поставьте зависимости вручную или через внутренний индекс:\n"
                f"  \"{sys.executable}\" -m pip install -r \"{req}\"\n"
                "Либо в конфигурации запуска PyCharm задайте GRAND_SUMMARY_SKIP_BOOTSTRAP=1, "
                "если пакеты уже стоят.",
                file=sys.stderr,
                flush=True,
            )
        raise SystemExit(1)
    leftover = _optional_missing()
    if leftover:
        print("[env] без пакетов: " + ", ".join(leftover) + " — запуск продолжается", flush=True)
    _write_marker()
    print("[env] пакеты готовы", flush=True)


def ensure_frontend(*, build: bool = True) -> None:
    if getattr(sys, "frozen", False):
        return
    if os.environ.get("GRAND_SUMMARY_SKIP_BOOTSTRAP") == "1":
        return
    root = _project_root()
    frontend = root / "frontend"
    if not (frontend / "package.json").is_file():
        return
    index = frontend / "dist" / "index.html"
    modules = frontend / "node_modules"
    need_build = build and not index.is_file()
    need_modules = not modules.is_dir() and (need_build or not build)
    if not need_modules and not need_build:
        return
    npm = shutil.which("npm")
    if not npm:
        if index.is_file() and not need_modules:
            return
        print(
            "[env] Нет npm. Для сборки интерфейса поставьте Node.js, затем:\n"
            "  cd frontend\n  npm install\n  npm run build",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(1)
    if need_modules:
        _run([npm, "install"], cwd=frontend)
    if need_build:
        _run([npm, "run", "build"], cwd=frontend)


def ensure_environment(*, frontend: bool = True, build_frontend: bool = True) -> None:
    ensure_python_packages()
    if frontend:
        ensure_frontend(build=build_frontend)
