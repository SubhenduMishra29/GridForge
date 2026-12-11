from __future__ import annotations

from ui.panels.voltage_transformer_secondary_circuit_panel import PTCVTSecondarySchematic


def _trace(*lines: str, discrepancies: int = 0) -> str:
    return "\n".join((*lines, f"Trace discrepancies: {discrepancies}"))


def test_ptcvt_diagnostic_requires_both_routes_and_closed_accessories_for_healthy():
    status, findings = PTCVTSecondarySchematic._classify_diagnostic(
        "IN_SERVICE",
        "CLOSED",
        "CLOSED",
        (_trace(), _trace()),
    )

    assert status == "HEALTHY"
    assert findings == ()


def test_ptcvt_open_fuse_is_not_classified_as_broken_conductor():
    status, findings = PTCVTSecondarySchematic._classify_diagnostic(
        "IN_SERVICE",
        "OPEN",
        "CLOSED",
        (
            _trace("INTENTIONAL OPEN FUSE: continuity is interrupted at the fuse accessory."),
            _trace(),
        ),
    )

    assert status == "OPEN_FUSE"
    assert findings == ("OPEN_FUSE",)
    assert "BROKEN_CONDUCTOR" not in findings


def test_ptcvt_disconnected_terminal_boundary_is_broken_conductor():
    status, findings = PTCVTSecondarySchematic._classify_diagnostic(
        "IN_SERVICE",
        "CLOSED",
        "CLOSED",
        (
            _trace("DISCONNECTED boundary: ('PT-1', 'X1', 'TP-1') → ('TB-1', '1', 'TP-2')", discrepancies=1),
            _trace(),
        ),
    )

    assert status == "BROKEN_CONDUCTOR"
    assert findings == ("BROKEN_CONDUCTOR",)


def test_ptcvt_incomplete_route_is_not_reported_healthy():
    status, findings = PTCVTSecondarySchematic._classify_diagnostic(
        "IN_SERVICE",
        "CLOSED",
        "CLOSED",
        (
            _trace("Destination mismatch/incomplete: declared TP-9; reached None.", discrepancies=1),
            _trace(),
        ),
    )

    assert status == "INCOMPLETE_ROUTE"
    assert findings == ("INCOMPLETE_ROUTE",)


def test_ptcvt_open_protective_earth_is_reported_separately_from_measurement_route():
    status, findings = PTCVTSecondarySchematic._classify_diagnostic(
        "IN_SERVICE",
        "CLOSED",
        "OPEN",
        (
            _trace("PROTECTIVE-EARTH BOND OPEN: PE continuity is interrupted."),
            _trace(),
        ),
    )

    assert status == "MISSING_PE"
    assert findings == ("MISSING_PE",)


def test_ptcvt_isolation_does_not_hide_open_fuse_finding():
    status, findings = PTCVTSecondarySchematic._classify_diagnostic(
        "ISOLATED",
        "OPEN",
        "CLOSED",
        (
            _trace("INTENTIONAL OPEN FUSE: continuity is interrupted at the fuse accessory."),
            _trace(),
        ),
    )

    assert status == "OPEN_FUSE"
    assert findings == ("OPEN_FUSE", "ISOLATED")


def test_ptcvt_invalid_accessory_keeps_simultaneous_pe_and_fuse_findings():
    status, findings = PTCVTSecondarySchematic._classify_diagnostic(
        "IN_SERVICE",
        "REMOVED",
        "OPEN",
        (
            _trace(
                "Fuse insertion references INVALID or INCOMPLETE.",
                "INTENTIONAL OPEN FUSE: fuse is open.",
                "PROTECTIVE-EARTH BOND OPEN: PE continuity is interrupted.",
                discrepancies=3,
            ),
            _trace(),
        ),
    )

    assert status == "INVALID_ACCESSORY"
    assert findings == ("INVALID_ACCESSORY", "MISSING_PE", "OPEN_FUSE")


def test_ptcvt_unknown_inventory_state_fails_closed():
    status, findings = PTCVTSecondarySchematic._classify_diagnostic(
        "IN_SERVICE",
        "UNAVAILABLE",
        "CLOSED",
        (_trace(), _trace()),
    )

    assert status == "INVALID_ACCESSORY"
    assert findings == ("INVALID_ACCESSORY",)
