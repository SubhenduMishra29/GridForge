from __future__ import annotations

from core.application.application import Application
from core.application.read_models import (
    ProtectionFunctionConfigurationReadModel,
    ProtectionSettingValueReadModel,
    ProtectionTCCCurveReadModel,
)


def _setting(key: str, value, *, datatype: str = "number", unit: str = "A"):
    return ProtectionSettingValueReadModel(
        key=key,
        label=key,
        datatype=datatype,
        unit=unit,
        value=value,
        required=True,
        configured=True,
    )


def _configuration(element_id: str, function_code: str, settings):
    return ProtectionFunctionConfigurationReadModel(
        element_id=element_id,
        relay_id="RELAY-1",
        function_code=function_code,
        name=element_id,
        settings=tuple(settings),
        input_channel_ids={},
        enabled=True,
        blocked=False,
        priority=1,
    )


def test_application_tcc_read_model_builds_immutable_51_curve_snapshots():
    configurations = (
        _configuration(
            "51-ELEMENT",
            "51",
            (
                _setting("pickup", 100.0),
                _setting("curve", "SI", datatype="string", unit="—"),
                _setting("TMS", 0.1, unit="—"),
                _setting("curve_standard", "IEC", datatype="string", unit="—"),
            ),
        ),
        _configuration(
            "51N-ELEMENT",
            "51N",
            (
                _setting("pickup", 10.0),
                _setting("curve", "VI", datatype="string", unit="—"),
                _setting("time_dial", 0.2, unit="—"),
            ),
        ),
    )
    application = object.__new__(Application)
    application.read_protection_function_configurations = (
        lambda *, relay_id=None: configurations
    )

    result = Application.read_protection_tcc_curves(
        application,
        relay_id="RELAY-1",
    )

    assert tuple(item.element_id for item in result) == (
        "51-ELEMENT",
        "51N-ELEMENT",
    )
    assert all(isinstance(item, ProtectionTCCCurveReadModel) for item in result)
    assert result[0].curve is not None
    assert result[0].curve.curve_standard == "IEC"
    assert result[0].curve.curve == "SI"
    assert len(result[0].curve.points) == 31
    assert result[1].curve is not None
    assert result[1].curve.curve == "VI"
    assert len(result[1].curve.points) == 31


def test_application_tcc_read_model_returns_diagnostics_not_partial_curves():
    configurations = (
        _configuration(
            "51-MISSING",
            "51",
            (
                _setting("pickup", 100.0),
                _setting("curve", "SI", datatype="string", unit="—"),
            ),
        ),
        _configuration(
            "51-INVALID",
            "51",
            (
                _setting("pickup", -1.0),
                _setting("curve", "SI", datatype="string", unit="—"),
                _setting("TMS", 0.1, unit="—"),
            ),
        ),
        _configuration("21-ELEMENT", "21", ()),
    )
    application = object.__new__(Application)
    application.read_protection_function_configurations = (
        lambda *, relay_id=None: configurations
    )

    result = Application.read_protection_tcc_curves(application)

    assert all(item.curve is None for item in result)
    assert "missing TMS/time_dial" in result[0].diagnostic
    assert "refused" in result[1].diagnostic
    assert "does not use an inverse-time TCC" in result[2].diagnostic


def test_application_tcc_read_model_rejects_blank_relay_filter():
    application = object.__new__(Application)
    application.read_protection_function_configurations = lambda **_kwargs: ()

    try:
        Application.read_protection_tcc_curves(application, relay_id=" ")
    except ValueError as exc:
        assert "relay_id must be a non-empty string" in str(exc)
    else:
        raise AssertionError("blank relay_id must be rejected")
