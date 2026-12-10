"""Черновик письма в Outlook для пункта «Связаться с ОАП»."""
from __future__ import annotations

import subprocess
import sys

OL_MAIL_ITEM = 0


class OutlookUnavailableError(RuntimeError):
    """Outlook недоступен или письмо не удалось создать."""


def _ps_literal(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _display_mail(outlook, *, to: str, cc: str, subject: str) -> None:
    mail = outlook.CreateItem(OL_MAIL_ITEM)
    mail.To = to
    mail.CC = cc
    mail.Subject = subject
    mail.Display(False)


def _connect_win32com():
    import win32com.client  # type: ignore[import-untyped]

    try:
        import pythoncom  # type: ignore[import-untyped]

        pythoncom.CoInitialize()
    except Exception:
        pass
    return win32com.client.Dispatch("Outlook.Application")


def _compose_via_powershell(*, to: str, cc: str, subject: str) -> None:
    script = (
        "$ErrorActionPreference = 'Stop'\n"
        "$ol = New-Object -ComObject Outlook.Application\n"
        "$mail = $ol.CreateItem(0)\n"
        f"$mail.To = {_ps_literal(to)}\n"
        f"$mail.CC = {_ps_literal(cc)}\n"
        f"$mail.Subject = {_ps_literal(subject)}\n"
        "$mail.Display($false)\n"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-STA", "-Command", script],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip() or f"код {result.returncode}"
        raise OutlookUnavailableError(
            "Не удалось открыть новое письмо в Outlook. Проверьте, что Outlook установлен "
            f"и запущен.\n\nПодробности: {detail}"
        )


def compose_outlook_mail(
    *,
    to: str,
    cc: str = "",
    subject: str = "",
    application=None,
) -> None:
    dest = str(to or "").strip()
    copy = str(cc or "").strip()
    title = str(subject or "").strip()
    if not dest:
        raise OutlookUnavailableError("Не задан адрес получателя.")
    if application is not None:
        try:
            _display_mail(application, to=dest, cc=copy, subject=title)
        except OutlookUnavailableError:
            raise
        except Exception as exc:
            raise OutlookUnavailableError(
                "Не удалось открыть новое письмо в Outlook. Проверьте, что Outlook установлен "
                f"и запущен.\n\nПодробности: {exc}"
            ) from exc
        return
    try:
        outlook = _connect_win32com()
        _display_mail(outlook, to=dest, cc=copy, subject=title)
        return
    except ImportError:
        pass
    except OutlookUnavailableError:
        raise
    except Exception as exc:
        raise OutlookUnavailableError(
            "Не удалось открыть Outlook. Проверьте, что Outlook установлен и запущен."
            f"\n\nПодробности: {exc}"
        ) from exc
    if sys.platform != "win32":
        raise OutlookUnavailableError(
            "Не установлен пакет pywin32 — без него нельзя создать письмо в Outlook."
        )
    try:
        _compose_via_powershell(to=dest, cc=copy, subject=title)
    except OutlookUnavailableError:
        raise
    except Exception as exc:
        raise OutlookUnavailableError(
            "Не удалось открыть новое письмо в Outlook. Проверьте, что Outlook установлен "
            f"и запущен.\n\nПодробности: {exc}"
        ) from exc


def compose_support_mail(
    *,
    to: str = "",
    cc: str = "",
    subject: str = "",
    application=None,
) -> None:
    """Черновик письма: To/CC/Subject, без Body — чтобы вставилась подпись."""
    from src.app_info import SUPPORT_MAIL_CC, SUPPORT_MAIL_SUBJECT, SUPPORT_MAIL_TO

    dest = str(to or SUPPORT_MAIL_TO).strip()
    copy = str(cc or SUPPORT_MAIL_CC).strip()
    title = str(subject or SUPPORT_MAIL_SUBJECT).strip() or SUPPORT_MAIL_SUBJECT
    compose_outlook_mail(to=dest, cc=copy, subject=title, application=application)
