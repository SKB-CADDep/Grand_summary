# -*- coding: utf-8 -*-
"""Сборка лаунчера dist/GrandSummary.exe и одного exe релиза в dist/releases/."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from src.app_info import APP_EXE_NAME, APP_VERSION, LAUNCHER_EXE_NAME
from src.services.updates import write_manifest

PROJECT = Path(__file__).resolve().parent
DIST = PROJECT / "dist"
BUILD = PROJECT / "build"
NAME = "GrandSummary"
ENTRY = PROJECT / "run_desktop.py"

SEP = ";" if sys.platform == "win32" else ":"

HIDDEN = [
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "fastapi",
    "starlette",
    "sqlalchemy",
    "pydantic",
    "openpyxl",
    "docx",
    "reportlab",
    "multipart",
    "httpx",
    "httpx._transports.asgi",
    "PyQt6",
    "PyQt6.QtCore",
    "PyQt6.QtGui",
    "PyQt6.QtWidgets",
    "backend.main",
    "backend.routers.health",
    "backend.routers.objects",
    "backend.routers.updates",
    "backend.routers.workbooks",
    "desktop.client",
    "desktop.history",
    "desktop.ui.window",
    "desktop.ui.table_page",
    "desktop.ui.object_page",
    "desktop.ui.triangle_page",
    "desktop.ui.report_page",
    "desktop.ui.dialogs",
    "desktop.ui.style",
    "desktop.outlook",
    "win32com",
    "win32com.client",
    "pythoncom",
]


# Пул: (имя для import, спецификация pip). Как в Balance+ / прочности:
# недостающие пакеты ставятся сами перед сборкой exe.
_BUILD_IMPORTS: tuple[tuple[str, str], ...] = (
    ("fastapi", "fastapi>=0.110.0"),
    ("uvicorn", "uvicorn[standard]>=0.27.0"),
    ("pydantic", "pydantic>=2.0.0"),
    ("sqlalchemy", "sqlalchemy>=2.0.0"),
    ("docx", "python-docx>=1.1.0"),
    ("reportlab", "reportlab>=4.0.0"),
    ("openpyxl", "openpyxl>=3.1.0"),
    ("httpx", "httpx>=0.27.0"),
    ("multipart", "python-multipart>=0.0.9"),
    ("starlette", "fastapi>=0.110.0"),
    ("PyQt6", "PyQt6>=6.6"),
    ("PyInstaller", "pyinstaller>=6.0"),
)
# Как при запуске: без pywin32 собираем exe, кнопка Outlook в нём не работает.
_OPTIONAL_HIDDEN = ("win32com", "win32com.client", "pythoncom")


def _project_venv_python() -> Path | None:
    """python.exe из venv или .venv в корне проекта (оба имени встречаются на машинах)."""
    for name in (".venv", "venv"):
        win = PROJECT / name / "Scripts" / "python.exe"
        unix = PROJECT / name / "bin" / "python"
        if win.is_file():
            return win
        if unix.is_file():
            return unix
    return None


def _running_in_dir(exe: Path, root: Path) -> bool:
    try:
        exe.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _should_reexec_with_venv() -> bool:
    if os.environ.get("GRAND_SUMMARY_NO_VENV_REEXEC") == "1":
        return False
    venv_py = _project_venv_python()
    if venv_py is None:
        return False
    return not _running_in_dir(Path(sys.executable), venv_py.parent.parent)


def _reexec_with_project_venv() -> None:
    """py -3 / системный Python обходят активированный venv и лезут на pypi."""
    if not _should_reexec_with_venv():
        return
    venv_py = _project_venv_python()
    assert venv_py is not None
    print(f"[compile] системный интерпретатор: {sys.executable}", flush=True)
    print(f"[compile] переключаюсь на venv проекта: {venv_py}", flush=True)
    raise SystemExit(
        subprocess.call([str(venv_py), str(PROJECT / "compile.py"), *sys.argv[1:]])
    )


def run(cmd: list[str], cwd: Path | None = None) -> None:
    print("[compile]", " ".join(cmd))
    result = subprocess.run(cmd, cwd=str(cwd or PROJECT))
    if result.returncode != 0:
        sys.exit(result.returncode)


def _hidden_imports() -> list[str]:
    try:
        __import__("win32com")
        return list(HIDDEN)
    except ImportError:
        print(
            "[compile] нет pywin32 — «Связаться с ОАП» в exe через PowerShell/COM",
            flush=True,
        )
        skip = set(_OPTIONAL_HIDDEN)
        return [name for name in HIDDEN if name not in skip]


def _ensure_build_deps() -> bool:
    missing: list[str] = []
    for module_name, spec in _BUILD_IMPORTS:
        try:
            __import__(module_name)
        except ImportError:
            missing.append(spec)
    if not missing:
        return True
    print("[compile] не хватает пакетов для сборки, ставлю из vendor/wheels:")
    print("[compile]   " + " ".join(missing))
    from src.bootstrap import _pip_install

    if _pip_install(missing) != 0:
        print(
            "[compile] не удалось поставить пакеты из vendor/wheels (без pypi.org).\n"
            "  После git pull в корне проекта:\n"
            "  python compile.py",
            flush=True,
        )
        return False
    still = []
    for module_name, spec in _BUILD_IMPORTS:
        try:
            __import__(module_name)
        except ImportError:
            still.append(spec)
    if still:
        print("[compile] после установки всё ещё нет: " + " ".join(still), flush=True)
        return False
    return True


def _verify_exe(path: Path) -> None:
    if not path.is_file():
        raise SystemExit(f"Нет {path}")
    if path.read_bytes()[:2] != b"MZ":
        raise SystemExit(f"Файл не похож на Windows exe: {path}")


def _publish_dist(app_exe: Path, launcher_exe: Path) -> Path:
    """dist/GrandSummary.exe — лаунчер, dist/releases/<версия>/ — приложение."""
    _verify_exe(app_exe)
    _verify_exe(launcher_exe)
    if DIST.exists():
        shutil.rmtree(DIST, ignore_errors=True)
    release_bundle = DIST / "releases" / APP_VERSION
    release_bundle.mkdir(parents=True, exist_ok=True)
    shutil.copy2(app_exe, release_bundle / APP_EXE_NAME)
    shutil.copy2(launcher_exe, DIST / LAUNCHER_EXE_NAME)
    write_manifest(DIST, APP_VERSION)
    _verify_exe(DIST / LAUNCHER_EXE_NAME)
    _verify_exe(release_bundle / APP_EXE_NAME)
    return release_bundle


def main() -> None:
    if not ENTRY.is_file():
        print("Нет run_desktop.py")
        sys.exit(1)
    _reexec_with_project_venv()
    from src.bootstrap import ensure_python_packages

    ensure_python_packages()
    if not _ensure_build_deps():
        sys.exit(1)
    for folder in (DIST, BUILD):
        if folder.exists():
            shutil.rmtree(folder, ignore_errors=True)
    app_output = BUILD / "app-output"
    app_work = BUILD / "app-work"
    launcher_output = BUILD / "launcher-output"
    launcher_work = BUILD / "launcher-work"
    app_output.mkdir(parents=True)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onefile",
        "--name",
        NAME,
        "--paths",
        str(PROJECT),
        "--distpath",
        str(app_output),
        "--workpath",
        str(app_work),
    ]
    for src, dest in (
        (PROJECT / "templates", "templates"),
        (PROJECT / "docs", "docs"),
        (PROJECT / "data" / "acl.json", "data"),
    ):
        if src.exists():
            cmd.extend(["--add-data", f"{src}{SEP}{dest}"])
        else:
            print(f"[compile] нет {src} — не включаю в exe", flush=True)
    cmd.extend(
        [
            "--collect-all",
            "docx",
            "--collect-all",
            "reportlab",
        ]
    )
    # Весь PyQt6 — это Qt3D, QML, видео и дизайнер (~190 МБ). Окну нужны Core, Gui и Widgets;
    # их подтянет анализ импортов вместе с плагинами окна, стиля и PNG.
    for name in (
        "PyQt6.QtWebEngineCore",
        "PyQt6.QtWebEngineWidgets",
        "PyQt6.QtWebEngineQuick",
        "PyQt6.QtWebEngine",
        "PyQt6.QtQuick",
        "PyQt6.QtQuick3D",
        "PyQt6.QtQuickWidgets",
        "PyQt6.QtQml",
        "PyQt6.QtMultimedia",
        "PyQt6.QtMultimediaWidgets",
        "PyQt6.Qt3DCore",
        "PyQt6.Qt3DRender",
        "PyQt6.Qt3DExtras",
        "PyQt6.Qt3DAnimation",
        "PyQt6.Qt3DInput",
        "PyQt6.Qt3DLogic",
        "PyQt6.QtCharts",
        "PyQt6.QtDataVisualization",
        "PyQt6.QtPdf",
        "PyQt6.QtPdfWidgets",
        "PyQt6.QtDesigner",
        "PyQt6.QtHelp",
        "PyQt6.QtBluetooth",
        "PyQt6.QtNfc",
        "PyQt6.QtPositioning",
        "PyQt6.QtSensors",
        "PyQt6.QtSerialPort",
        "PyQt6.QtSql",
        "PyQt6.QtTest",
        "PyQt6.QtTextToSpeech",
        "PyQt6.QtRemoteObjects",
        "PyQt6.QtWebChannel",
        "PyQt6.QtWebSockets",
        "PyQt6.QtSpatialAudio",
        "pytest",
    ):
        cmd.extend(["--exclude-module", name])
    for name in _hidden_imports():
        cmd.extend(["--hidden-import", name])
    cmd.append(str(ENTRY))
    run(cmd)

    exe = app_output / APP_EXE_NAME
    _verify_exe(exe)

    launcher_cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onefile",
        "--name",
        LAUNCHER_EXE_NAME.removesuffix(".exe"),
        "--paths",
        str(PROJECT),
        "--distpath",
        str(launcher_output),
        "--workpath",
        str(launcher_work),
        str(PROJECT / "desktop" / "launcher.py"),
    ]
    run(launcher_cmd)
    built_launcher = launcher_output / LAUNCHER_EXE_NAME
    release_bundle = _publish_dist(exe, built_launcher)
    print(f"[compile] лаунчер: {DIST / LAUNCHER_EXE_NAME}")
    print(f"[compile] релиз {APP_VERSION}: {release_bundle / APP_EXE_NAME}")
    print("[compile] dist готов; на шару обновлений автоматически не копировалось.")


if __name__ == "__main__":
    main()
