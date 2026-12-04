from datetime import date
from types import SimpleNamespace

from src.services.report_generation import appendix_title
from src.services.report_row_flags import export_table_number, flagged_parameter_keys, report_row_flags


def test_flow_and_blading_flags_follow_plus_minus_sheet():
    flags = report_row_flags()
    assert flags["r010"]["flow"] is True
    assert flags["r011"]["flow"] is False
    assert flags["r011"]["blading"] is False
    assert flags["r006"]["flow"] is False
    assert flags["r006"]["blading"] is True
    assert "r011" not in flagged_parameter_keys("flow")
    assert "r010" in flagged_parameter_keys("short")
    assert "r006" in flagged_parameter_keys("blading")
    assert "r006" not in flagged_parameter_keys("flow")
    assert export_table_number({"key": "r010", "group": "r005"}) == 1
    assert export_table_number({"key": "r047", "group": "r039"}) == 2
    assert export_table_number({"key": "r098", "group": "r097"}) is None


def test_appendix_title_uses_report_type_object_and_date():
    obj = SimpleNamespace(turbine="К-230-12,8", station="Харанорская ГРЭС", name="Харанорская ГРЭС (ст.4) К-230-12,8")
    issued = date(2026, 11, 30)
    assert appendix_title(obj, "short", issued) == (
        "Приложение 1 - ИД по ПЧ турбины К-230-12,8 Харанорская ГРЭС от 30.11.2026"
    )
    assert appendix_title(obj, "full", issued) == (
        "Приложение 1 - ИД по облопачиванию турбины К-230-12,8 Харанорская ГРЭС от 30.11.2026"
    )
