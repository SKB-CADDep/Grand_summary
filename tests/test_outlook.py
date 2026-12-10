from __future__ import annotations

import sys
from types import SimpleNamespace


def test_compose_support_mail_sets_headers_not_body(monkeypatch):
    from desktop.outlook import compose_support_mail
    from src.app_info import SUPPORT_MAIL_CC, SUPPORT_MAIL_SUBJECT, SUPPORT_MAIL_TO

    class Mail:
        def __init__(self) -> None:
            self.To = ""
            self.CC = ""
            self.Subject = ""
            self.displayed = False
            self.body_writes: list[str] = []

        def __setattr__(self, name, value) -> None:
            if name in {"Body", "HTMLBody"}:
                self.body_writes.append(name)
            object.__setattr__(self, name, value)

        def Display(self, _modal=False) -> None:
            self.displayed = True

        def Send(self) -> None:
            raise AssertionError("черновик ОАП не должен отправляться")

    mail = Mail()
    outlook_app = SimpleNamespace(CreateItem=lambda _kind: mail)
    client = SimpleNamespace(Dispatch=lambda _name: outlook_app)
    monkeypatch.setitem(sys.modules, "win32com", SimpleNamespace(client=client))
    monkeypatch.setitem(sys.modules, "win32com.client", client)
    compose_support_mail()
    assert mail.To == SUPPORT_MAIL_TO
    assert mail.CC == SUPPORT_MAIL_CC
    assert mail.Subject == SUPPORT_MAIL_SUBJECT
    assert mail.displayed
    assert mail.body_writes == []


def test_compose_support_mail_uses_powershell_without_pywin32(monkeypatch):
    from desktop import outlook
    from src.app_info import SUPPORT_MAIL_CC, SUPPORT_MAIL_SUBJECT, SUPPORT_MAIL_TO

    def boom(_name):
        raise ImportError("win32com")

    captured: list[list[str]] = []

    def fake_run(cmd, **_kwargs):
        captured.append(list(cmd))
        return type("R", (), {"returncode": 0, "stderr": "", "stdout": ""})()

    monkeypatch.setattr(outlook, "_connect_win32com", boom)
    monkeypatch.setattr(outlook.subprocess, "run", fake_run)
    monkeypatch.setattr(outlook.sys, "platform", "win32")
    outlook.compose_support_mail()
    assert captured
    script = captured[0][-1]
    assert SUPPORT_MAIL_TO in script
    assert SUPPORT_MAIL_CC in script
    assert SUPPORT_MAIL_SUBJECT in script
    assert "Outlook.Application" in script
    assert "Display" in script
    assert "Send" not in script
