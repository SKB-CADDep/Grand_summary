from __future__ import annotations

from src import bootstrap


def test_core_modules_are_importable():
    assert bootstrap._core_missing() == []


def test_core_modules_cover_direct_imports():
    names = set(bootstrap.CORE_MODULES)
    for name in (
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
    ):
        assert name in names, name
    import sys

    if sys.platform == "win32":
        assert "win32com" in bootstrap.OPTIONAL_MODULES
        assert "win32com" not in names


def test_optional_win32com_does_not_block_bootstrap(monkeypatch):
    called = []
    monkeypatch.setattr(bootstrap, "_core_missing", lambda: [])
    monkeypatch.setattr(bootstrap, "_optional_missing", lambda: ["win32com"])
    monkeypatch.setattr(bootstrap, "_marker_matches", lambda: True)
    monkeypatch.setattr(bootstrap, "_pip_install", lambda args: called.append(args) or 0)
    bootstrap.ensure_python_packages()
    assert called == []


def test_skip_bootstrap_env(monkeypatch):
    called = []
    monkeypatch.setenv("GRAND_SUMMARY_SKIP_BOOTSTRAP", "1")
    monkeypatch.setattr(bootstrap, "_run", lambda *args, **kwargs: called.append(args))
    bootstrap.ensure_python_packages()
    assert called == []


def test_compile_build_imports_cover_runtime_and_pyinstaller():
    import compile as compile_mod

    names = {item[0] for item in compile_mod._BUILD_IMPORTS}
    for name in bootstrap.CORE_MODULES:
        if name == "pytest":
            continue
        assert name in names, name
    assert "PyInstaller" in names
