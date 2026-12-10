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


def test_pip_install_uses_vendor_wheels_not_pypi(tmp_path, monkeypatch):
    wheels = tmp_path / "vendor" / "wheels"
    wheels.mkdir(parents=True)
    (wheels / "reportlab-1.whl").write_bytes(b"0")
    monkeypatch.setattr(bootstrap, "_project_root", lambda: tmp_path)
    captured: list[list[str]] = []
    monkeypatch.setattr(
        bootstrap.subprocess,
        "run",
        lambda cmd, **_k: captured.append(list(cmd)) or type("R", (), {"returncode": 0})(),
    )
    assert bootstrap._pip_install(["reportlab>=4.0.0"]) == 0
    assert captured
    assert "--no-index" in captured[0]
    assert str(wheels) in captured[0]
    assert "pypi.org" not in " ".join(captured[0])


def test_bootstrap_does_not_call_pypi_without_vendor(tmp_path, monkeypatch):
    req = tmp_path / "requirements.txt"
    req.write_text("reportlab>=4.0.0\n", encoding="utf-8")
    monkeypatch.setattr(bootstrap, "requirements_path", lambda: req)
    monkeypatch.setattr(bootstrap, "_project_root", lambda: tmp_path)
    monkeypatch.setattr(bootstrap, "_core_missing", lambda: ["reportlab"])
    monkeypatch.setattr(bootstrap, "_optional_missing", lambda: [])
    monkeypatch.delenv("GRAND_SUMMARY_ALLOW_PYPI", raising=False)
    called: list = []
    monkeypatch.setattr(
        bootstrap.subprocess,
        "run",
        lambda *args, **kwargs: called.append(args) or type("R", (), {"returncode": 0})(),
    )
    try:
        bootstrap.ensure_python_packages()
    except SystemExit:
        pass
    else:
        raise AssertionError("ожидали SystemExit")
    assert called == []


def test_compile_reexec_when_not_in_project_venv(tmp_path, monkeypatch):
    import compile as compile_mod

    venv_py = tmp_path / "venv" / "Scripts" / "python.exe"
    venv_py.parent.mkdir(parents=True)
    venv_py.write_bytes(b"")
    monkeypatch.setattr(compile_mod, "PROJECT", tmp_path)
    monkeypatch.setattr(compile_mod.sys, "executable", str(tmp_path / "Python312" / "python.exe"))
    monkeypatch.delenv("GRAND_SUMMARY_NO_VENV_REEXEC", raising=False)
    assert compile_mod._project_venv_python() == venv_py
    assert compile_mod._should_reexec_with_venv()


def test_compile_no_reexec_inside_venv(tmp_path, monkeypatch):
    import compile as compile_mod

    venv_py = tmp_path / ".venv" / "Scripts" / "python.exe"
    venv_py.parent.mkdir(parents=True)
    venv_py.write_bytes(b"")
    monkeypatch.setattr(compile_mod, "PROJECT", tmp_path)
    monkeypatch.setattr(compile_mod.sys, "executable", str(venv_py))
    assert not compile_mod._should_reexec_with_venv()


def test_compile_build_imports_cover_runtime_and_pyinstaller():
    import compile as compile_mod

    names = {item[0] for item in compile_mod._BUILD_IMPORTS}
    for name in bootstrap.CORE_MODULES:
        if name == "pytest":
            continue
        assert name in names, name
    assert "PyInstaller" in names
    assert "win32com" not in names


def test_compile_publish_dist_puts_launcher_and_version(tmp_path, monkeypatch):
    import compile as compile_mod
    from src.app_info import APP_EXE_NAME, APP_VERSION, LAUNCHER_EXE_NAME

    monkeypatch.setattr(compile_mod, "DIST", tmp_path / "dist")
    app = tmp_path / "app.exe"
    launcher = tmp_path / "launcher.exe"
    app.write_bytes(b"MZAPP")
    launcher.write_bytes(b"MZLAUNCH")
    bundle = compile_mod._publish_dist(app, launcher)
    dist = tmp_path / "dist"
    assert (dist / LAUNCHER_EXE_NAME).read_bytes() == b"MZLAUNCH"
    assert (bundle / APP_EXE_NAME).read_bytes() == b"MZAPP"
    assert bundle == dist / "releases" / APP_VERSION
    assert (dist / "manifest.json").is_file()


def test_compile_hidden_imports_drop_win32com_when_missing(monkeypatch):
    import compile as compile_mod
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "win32com" or name.startswith("win32com."):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    names = compile_mod._hidden_imports()
    assert "win32com" not in names
    assert "pythoncom" not in names
    assert "fastapi" in names
