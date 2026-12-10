"""Черновик письма в Outlook для пункта «Связаться с ОАП»."""
from __future__ import annotations

OL_MAIL_ITEM = 0


class OutlookUnavailableError(RuntimeError):
    """Outlook недоступен или письмо не удалось создать."""


def _connect_outlook(application=None):
    if application is not None:
        return application
    try:
        import win32com.client  # type: ignore[import-untyped]
    except ImportError as exc:
        raise OutlookUnavailableError(
            "Не установлен пакет pywin32 — без него нельзя создать письмо в Outlook."
        ) from exc
    try:
        import pythoncom  # type: ignore[import-untyped]

        pythoncom.CoInitialize()
    except Exception:
        pass
    try:
        return win32com.client.Dispatch("Outlook.Application")
    except Exception as exc:
        raise OutlookUnavailableError(
            "Не удалось открыть Outlook. Проверьте, что Outlook установлен и запущен."
            f"\n\nПодробности: {exc}"
        ) from exc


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
    try:
        outlook = _connect_outlook(application)
        mail = outlook.CreateItem(OL_MAIL_ITEM)
        mail.To = dest
        mail.CC = copy
        mail.Subject = title
        mail.Display(False)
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
