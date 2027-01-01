from __future__ import annotations

import unittest

from core.protection.tcc_device_configuration import (
    TCCConfigurationEvidence,
    TCCConfigurationStatus,
    TCCConfiguredInput,
    TCCDeviceConfiguration,
    TCCInputSourceKind,
    TCCProjectConfiguration,
)


def _device(**overrides):
    evidence = TCCConfigurationEvidence(
        evidence_id="ev-manual-01",
        source_kind=TCCInputSourceKind.MANUFACTURER_PUBLICATION,
        document_title="Manufacturer coordination guide",
        document_revision="Rev C",
        page_reference="p. 42",
        locator="Curve F-17",
        source_uri="https://example.com/guide.pdf",
    )
    values = dict(
        configuration_id="tcc-config-01",
        project_id="project-01",
        equipment_id="breaker-01",
        configuration_revision=1,
        device_family="breaker",
        provider_id="vendor.curves",
        provider_version="1.2.0",
        plugin_id="vendor.plugin",
        manufacturer="Example Electric",
        model="CB-100",
        characteristic_id="long-time-standard",
        catalogue_revision="2026.1",
        inputs=(
            TCCConfiguredInput(
                "pickup_current", 800.0, "A",
                TCCInputSourceKind.MANUFACTURER_PUBLICATION, ("ev-manual-01",),
            ),
        ),
        evidence=(evidence,),
    )
    values.update(overrides)
    return TCCDeviceConfiguration(**values)


class TCCDeviceConfigurationTests(unittest.TestCase):
    def test_round_trip_preserves_exact_provider_equipment_and_provenance(self):
        original = _device()
        restored = TCCDeviceConfiguration.from_dict(original.to_dict())
        self.assertEqual(restored, original)
        self.assertEqual(restored.equipment_id, "breaker-01")
        self.assertEqual(restored.provider_version, "1.2.0")
        self.assertEqual(restored.inputs[0].evidence_ids, ("ev-manual-01",))

    def test_project_rejects_cross_project_device(self):
        with self.assertRaisesRegex(ValueError, "different project"):
            TCCProjectConfiguration("project-02", (_device(),))

    def test_project_rejects_duplicate_equipment_family(self):
        duplicate = _device(configuration_id="tcc-config-02")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            TCCProjectConfiguration("project-01", (_device(), duplicate))

    def test_non_engineer_input_requires_evidence(self):
        with self.assertRaisesRegex(ValueError, "require explicit evidence"):
            TCCConfiguredInput(
                "pickup_current", 800.0, "A",
                TCCInputSourceKind.MANUFACTURER_PUBLICATION, (),
            )

    def test_engineer_entered_input_may_reference_only_engineer_entered_evidence(self):
        evidence = TCCConfigurationEvidence(
            "ev-engineer-1", TCCInputSourceKind.ENGINEER_ENTERED,
            "Engineering setting worksheet", "Rev 1", "p. 1", "pickup-current row",
        )
        item = _device(
            inputs=(TCCConfiguredInput(
                "pickup_current", 800.0, "A",
                TCCInputSourceKind.ENGINEER_ENTERED, ("ev-engineer-1",),
            ),),
            evidence=(evidence,),
        )
        self.assertEqual(item.inputs[0].evidence_ids, ("ev-engineer-1",))

    def test_missing_evidence_reference_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "absent from this configuration"):
            _device(inputs=(
                TCCConfiguredInput(
                    "pickup_current", 800.0, "A",
                    TCCInputSourceKind.MANUFACTURER_PUBLICATION, ("missing",),
                ),
            ))

    def test_commissioned_record_requires_engineer_record_and_evidence(self):
        with self.assertRaisesRegex(ValueError, "prepared, verified, approved"):
            _device(status=TCCConfigurationStatus.COMMISSIONED)

    def test_commissioned_record_accepts_explicit_disposition(self):
        item = _device(
            status=TCCConfigurationStatus.COMMISSIONED,
            protection_element_id="protection-function-1",
            prepared_by="engineer-10",
            verified_by="engineer-11",
            approved_by="engineer-42",
            commissioning_record_id="commissioning-2027-0001",
        )
        self.assertEqual(item.status, TCCConfigurationStatus.COMMISSIONED)

    def test_commissioning_rejects_unsubstantiated_engineer_entered_input(self):
        evidence_free = TCCConfiguredInput(
            "pickup_current", 800.0, "A", TCCInputSourceKind.ENGINEER_ENTERED,
        )
        with self.assertRaisesRegex(ValueError, "Every commissioned TCC input"):
            _device(
                status=TCCConfigurationStatus.COMMISSIONED,
                inputs=(evidence_free,),
                evidence=(),
                prepared_by="engineer-10", verified_by="engineer-11",
                approved_by="engineer-42",
                commissioning_record_id="commissioning-2027-0001",
            )

    def test_revoked_record_preserves_commissioning_and_revocation_identity(self):
        item = _device(
            status=TCCConfigurationStatus.REVOKED,
            protection_element_id="protection-function-1",
            prepared_by="engineer-10",
            verified_by="engineer-11",
            approved_by="engineer-42",
            commissioning_record_id="commissioning-2027-0001",
            revoked_by="engineer-77",
            revocation_record_id="revocation-2027-0002",
            revocation_reason="Superseded by approved replacement.",
        )
        restored = TCCDeviceConfiguration.from_dict(item.to_dict())
        self.assertEqual(restored, item)
        self.assertEqual(restored.commissioning_record_id, "commissioning-2027-0001")
        self.assertEqual(restored.revocation_record_id, "revocation-2027-0002")
        self.assertEqual(restored.revocation_reason, "Superseded by approved replacement.")

    def test_revoked_record_requires_revocation_identity(self):
        with self.assertRaisesRegex(ValueError, "revoking engineer"):
            _device(
                status=TCCConfigurationStatus.REVOKED,
                protection_element_id="protection-function-1",
                prepared_by="engineer-10",
            verified_by="engineer-11",
            approved_by="engineer-42",
                commissioning_record_id="commissioning-2027-0001",
            )

    def test_invalid_source_uri_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "absolute HTTP"):
            TCCConfigurationEvidence(
                "ev-2", TCCInputSourceKind.MANUFACTURER_PUBLICATION,
                "Guide", "A", "p. 1", "Curve 1", "file:///local/guide.pdf",
            )

    def test_configuration_is_immutable(self):
        item = _device()
        with self.assertRaises(Exception):
            item.model = "changed"


if __name__ == "__main__":
    unittest.main()
