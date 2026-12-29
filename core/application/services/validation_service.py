# ============================================================
# File: core/application/services/validation_service.py
# GridForge V2 — Application Validation Service
# Author: Subhendu Mishra
# ============================================================

"""Application-owned validation lifecycle over authoritative Core state."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from core.network import Network
from core.network.electrical_boundary import EndpointCompatibility
from core.model import EndpointReference
from core.application.sld_presentation_types import (
    SLDCoreConnectionBinding,
    SLDCoreEquipmentBinding,
    SLDConnectionIntent,
    SLDEndpointReference,
    SLDEquipmentAuthoring,
)

from ..validation import (
    SLDAssociationReference,
    SLDAssociationState,
    SLDAssociationValidationResult,
    ValidationIssue,
    ValidationResult,
    ValidationSeverity,
    ValidationSummary,
)


class ValidationService:
    """Validate the authoritative Network without mutating it."""

    def __init__(self, network: Network) -> None:
        if not isinstance(network, Network):
            raise TypeError("ValidationService requires a Network.")
        self._network = network
        self._result: ValidationResult | None = None

    @property
    def result(self) -> ValidationResult | None:
        return self._result

    def validate_project(
        self,
        *,
        context: Any | None = None,
        presentation: Any | None = None,
        presentation_documents: tuple[Any, ...] | None = None,
        sld_connection_diagnostics: tuple[Mapping[str, Any], ...] = (),
    ) -> ValidationResult:
        """Validate Core state plus optional Application-owned SLD associations.

        SLD association diagnostics are read-only. They do not choose an orphan
        repair/deletion policy and do not mutate the persistent document.
        """
        issues: list[ValidationIssue] = []
        try:
            self._network.validate()
        except Exception as exc:
            issues.append(
                ValidationIssue(
                    code="NETWORK_INTEGRITY_FAILED",
                    message=str(exc),
                    severity=ValidationSeverity.ERROR,
                )
            )
        for element in self._elements():
            try:
                valid = element.validate()
            except Exception as exc:  # noqa: BLE001 - domain diagnostics are surfaced as issues
                issues.append(
                    ValidationIssue(
                        code="MODEL_VALIDATION_EXCEPTION",
                        message=str(exc),
                        severity=ValidationSeverity.ERROR,
                        element_id=getattr(element, "id", None),
                        element_type=getattr(element, "element_type", type(element).__name__),
                    )
                )
                continue
            if valid is False:
                issues.append(
                    ValidationIssue(
                        code="MODEL_VALIDATION_FAILED",
                        message=f"Model validation failed for {getattr(element, 'id', '<unknown>')}",
                        severity=ValidationSeverity.ERROR,
                        element_id=getattr(element, "id", None),
                        element_type=getattr(element, "element_type", type(element).__name__),
                    )
                )

        if context is not None:
            documents = (
                tuple(presentation_documents)
                if presentation_documents is not None
                else ((presentation,) if presentation is not None else ())
            )
            seen_documents: set[int] = set()
            for document in documents:
                if document is None or id(document) in seen_documents:
                    continue
                seen_documents.add(id(document))
                sld_validation = self.validate_sld_associations(context, self._network, document)
                document_id = getattr(document, "document_id", None)
                for issue in sld_validation.issues:
                    prefix = f"SLD document {document_id!r}: " if document_id is not None else ""
                    issues.append(ValidationIssue(
                        code=issue.code,
                        message=prefix + issue.message,
                        severity=issue.severity,
                        element_id=issue.element_id,
                        element_type=issue.element_type,
                        document_id=(
                            document_id.strip()
                            if isinstance(document_id, str) and document_id.strip()
                            else None
                        ),
                    ))

        for diagnostic in sld_connection_diagnostics:
            if not isinstance(diagnostic, Mapping):
                issues.append(ValidationIssue(
                    code="SLD_CONNECTION_AUDIT_FAILED",
                    message="SLD connection audit returned a non-mapping diagnostic.",
                    severity=ValidationSeverity.ERROR,
                    element_type="SLD_CONNECTION",
                ))
                continue
            source_code = str(diagnostic.get("code") or "")
            issue_code = {
                "SLD_WIRE_WITHOUT_CORE": "SLD_WIRE_WITHOUT_CORE",
                "PRESENTATION_ID_MISMATCH": "SLD_PRESENTATION_ID_MISMATCH",
                "DUPLICATE_PRESENTATION_COMPANION": "SLD_DUPLICATE_CORE_WIRE_COMPANION",
                "ENDPOINT_MISMATCH": "SLD_CONNECTION_ENDPOINT_MISMATCH",
                "CORE_WIRE_WITHOUT_SLD_COMPANION": "SLD_CORE_WIRE_WITHOUT_SLD_COMPANION",
                "SLD_ENDPOINT_NODE_UNRESOLVED": "SLD_ENDPOINT_NODE_UNRESOLVED",
                "SLD_CONNECTION_AUDIT_UNAVAILABLE": "SLD_CONNECTION_AUDIT_UNAVAILABLE",
                "SLD_PRESENTATION_COLLECTION_UNAVAILABLE": "SLD_PRESENTATION_COLLECTION_UNAVAILABLE",
                "SLD_ACTIVE_PRESENTATION_NOT_IN_COLLECTION": "SLD_ACTIVE_PRESENTATION_NOT_IN_COLLECTION",
                "SLD_ACTIVE_PRESENTATION_COLLECTION_MISMATCH": "SLD_ACTIVE_PRESENTATION_COLLECTION_MISMATCH",
                "SLD_PRESENTATION_COLLECTION_AUDIT_FAILED": "SLD_PRESENTATION_COLLECTION_AUDIT_FAILED",
                "SLD_DOCUMENT_PROJECT_MISMATCH": "SLD_DOCUMENT_PROJECT_MISMATCH",
                "SLD_DOCUMENT_ID_INVALID": "SLD_DOCUMENT_ID_INVALID",
                "SLD_PRESENTATION_DOCUMENT_ID_DUPLICATE": "SLD_PRESENTATION_DOCUMENT_ID_DUPLICATE",
            }.get(source_code, "SLD_CONNECTION_AUDIT_FAILED")
            connection_id = diagnostic.get("connection_id")
            core_connection_id = diagnostic.get("core_connection_id")
            reason = diagnostic.get("reason")
            document_id = diagnostic.get("document_id")
            identity_prefix = f"SLD document {document_id!r}: " if document_id is not None else ""
            if source_code in {
                "SLD_PRESENTATION_COLLECTION_UNAVAILABLE",
                "SLD_ACTIVE_PRESENTATION_NOT_IN_COLLECTION",
                "SLD_ACTIVE_PRESENTATION_COLLECTION_MISMATCH",
                "SLD_PRESENTATION_COLLECTION_AUDIT_FAILED",
                "SLD_DOCUMENT_PROJECT_MISMATCH",
                "SLD_DOCUMENT_ID_INVALID",
                "SLD_PRESENTATION_DOCUMENT_ID_DUPLICATE",
            }:
                message = f"{identity_prefix}presentation collection integrity failed: {reason or source_code}."
            else:
                identity = (
                    f"{identity_prefix}connection {connection_id!r}"
                    if connection_id is not None
                    else f"{identity_prefix}Simple-Wire/Core connection association"
                )
                details = []
                if core_connection_id is not None:
                    details.append(f"Core connection {core_connection_id!r}")
                if reason:
                    details.append(str(reason))
                suffix = f" ({'; '.join(details)})" if details else ""
                message = f"{identity} failed semantic association validation{suffix}."
            issues.append(ValidationIssue(
                code=issue_code,
                message=message,
                severity=ValidationSeverity.ERROR,
                element_id=str(connection_id or core_connection_id) if (connection_id or core_connection_id) else None,
                element_type="SLD_CONNECTION" if connection_id is not None or core_connection_id is not None else "SLD_DOCUMENT",
                document_id=(
                    document_id.strip()
                    if isinstance(document_id, str) and document_id.strip()
                    else None
                ),
            ))

        if self._network.topology_dirty:
            issues.append(
                ValidationIssue(
                    code="TOPOLOGY_NOT_REBUILT",
                    message="Authoritative topology is not rebuilt for the current network state.",
                    severity=ValidationSeverity.WARNING,
                )
            )

        summary = ValidationSummary(
            errors=sum(issue.severity is ValidationSeverity.ERROR for issue in issues),
            warnings=sum(issue.severity is ValidationSeverity.WARNING for issue in issues),
            infos=sum(issue.severity is ValidationSeverity.INFO for issue in issues),
        )
        self._result = ValidationResult(
            model_revision=getattr(self._network.state, "model_revision", self._network.state.topology_revision),
            topology_revision=self._network.topology_revision,
            issues=tuple(issues),
            summary=summary,
        )
        return self._result

    @staticmethod
    def _validate_sld_v5_associations(
        context: Any,
        network: Network,
        payload: Mapping[str, Any],
    ) -> SLDAssociationValidationResult:
        """Validate typed v5 equipment and terminal references against Core identity."""
        issues: list[ValidationIssue] = []
        references: list[SLDAssociationReference] = []
        project_id = context.project_id
        if payload.get("project_id") not in (None, project_id):
            issues.append(ValidationIssue(
                code="SLD_PROJECT_ID_MISMATCH",
                message="Persistent SLD project_id does not match ProjectContext.project_id.",
                severity=ValidationSeverity.ERROR,
            ))

        model = payload.get("model")
        if not isinstance(model, Mapping):
            return SLDAssociationValidationResult(
                project_id=project_id,
                issues=(ValidationIssue(
                    code="SLD_V5_MODEL_INVALID",
                    message="SLD v5 model must be a mapping.",
                    severity=ValidationSeverity.ERROR,
                ),),
            )
        nodes = model.get("nodes")
        connections = model.get("connections")
        if not isinstance(nodes, (list, tuple)) or not isinstance(connections, (list, tuple)):
            return SLDAssociationValidationResult(
                project_id=project_id,
                issues=(ValidationIssue(
                    code="SLD_V5_COLLECTION_INVALID",
                    message="SLD v5 nodes and connections must be arrays.",
                    severity=ValidationSeverity.ERROR,
                ),),
            )

        node_by_id: dict[str, Mapping[str, Any]] = {}
        binding_by_node: dict[str, SLDCoreEquipmentBinding | None] = {}
        core_by_node: dict[str, Any] = {}

        def issue(code: str, message: str, element_id: str, element_type: str) -> None:
            issues.append(ValidationIssue(
                code=code,
                message=message,
                severity=ValidationSeverity.ERROR,
                element_id=element_id,
                element_type=element_type,
            ))

        for index, node in enumerate(nodes):
            if not isinstance(node, Mapping):
                issue("SLD_V5_NODE_INVALID", f"SLD v5 node at index {index} must be a mapping.", f"<index:{index}>", "SLD_NODE")
                continue
            node_id = node.get("node_id")
            if not isinstance(node_id, str) or not node_id.strip():
                issue("SLD_V5_NODE_ID_INVALID", f"SLD v5 node at index {index} has no valid node_id.", f"<index:{index}>", "SLD_NODE")
                continue
            if node_id in node_by_id:
                issue("SLD_V5_NODE_ID_DUPLICATE", f"SLD v5 node identity {node_id!r} is duplicated.", node_id, "SLD_NODE")
                continue
            node_by_id[node_id] = node
            raw_binding = node.get("core_binding")
            if raw_binding is None:
                binding_by_node[node_id] = None
                references.append(SLDAssociationReference(
                    node_id=node_id, equipment_id=None, state=SLDAssociationState.UNREFERENCED,
                ))
                continue
            try:
                binding = raw_binding if isinstance(raw_binding, SLDCoreEquipmentBinding) else SLDCoreEquipmentBinding.from_dict(raw_binding)
            except (TypeError, ValueError) as exc:
                binding_by_node[node_id] = None
                references.append(SLDAssociationReference(
                    node_id=node_id, equipment_id=None, state=SLDAssociationState.UNRESOLVED,
                ))
                issue("SLD_V5_EQUIPMENT_BINDING_INVALID", f"SLD v5 node {node_id!r} has an invalid Core binding: {exc}", node_id, "SLD_NODE")
                continue
            binding_by_node[node_id] = binding
            if binding.qualification == "legacy_unqualified":
                references.append(SLDAssociationReference(
                    node_id=node_id, equipment_id=binding.equipment_id, state=SLDAssociationState.UNRESOLVED,
                ))
                continue
            try:
                core_object = network.get_by_identity(binding.equipment_id)
            except (KeyError, TypeError, ValueError) as exc:
                references.append(SLDAssociationReference(
                    node_id=node_id, equipment_id=binding.equipment_id, state=SLDAssociationState.UNRESOLVED,
                ))
                issue("SLD_V5_EQUIPMENT_UNRESOLVED", f"SLD v5 node {node_id!r} references missing Core equipment {binding.equipment_id!r}: {exc}", node_id, "SLD_NODE")
                continue
            actual_incarnation = getattr(core_object, "equipment_incarnation_id", None)
            if (
                getattr(core_object, "id", None) != binding.equipment_id
                or actual_incarnation is None
                or actual_incarnation != binding.incarnation_id
            ):
                references.append(SLDAssociationReference(
                    node_id=node_id, equipment_id=binding.equipment_id, state=SLDAssociationState.UNRESOLVED,
                ))
                issue("SLD_V5_EQUIPMENT_INCARNATION_MISMATCH", f"SLD v5 node {node_id!r} Core equipment incarnation does not match its qualified binding.", node_id, "SLD_NODE")
                continue
            core_by_node[node_id] = core_object
            references.append(SLDAssociationReference(
                node_id=node_id, equipment_id=binding.equipment_id, state=SLDAssociationState.RESOLVED,
            ))

        def validate_endpoint(raw_reference: Any, connection_id: str, side: str) -> SLDEndpointReference | None:
            if raw_reference is None:
                return None
            try:
                reference = raw_reference if isinstance(raw_reference, SLDEndpointReference) else SLDEndpointReference.from_dict(raw_reference)
            except (TypeError, ValueError) as exc:
                issue("SLD_V5_ENDPOINT_REFERENCE_INVALID", f"SLD v5 connection {connection_id!r} {side} endpoint reference is invalid: {exc}", connection_id, "SLD_CONNECTION")
                return None
            if reference.kind == "core_terminal":
                node = node_by_id.get(reference.node_id)
                binding = binding_by_node.get(reference.node_id)
                core_object = core_by_node.get(reference.node_id)
                if node is None or binding is None or binding.qualification != "qualified":
                    issue("SLD_V5_TERMINAL_NODE_UNRESOLVED", f"SLD v5 connection {connection_id!r} {side} terminal endpoint has no qualified SLD node binding.", connection_id, "SLD_CONNECTION")
                    return reference
                if binding.equipment_id != reference.equipment_id or core_object is None:
                    issue("SLD_V5_TERMINAL_EQUIPMENT_MISMATCH", f"SLD v5 connection {connection_id!r} {side} terminal equipment does not match its SLD node binding.", connection_id, "SLD_CONNECTION")
                    return reference
                terminals = getattr(core_object, "terminals", None)
                if terminals is None:
                    issue("SLD_V5_TERMINAL_COLLECTION_MISSING", f"Core equipment {reference.equipment_id!r} exposes no authoritative terminal collection.", connection_id, "SLD_CONNECTION")
                    return reference
                matches = [
                    terminal for terminal in tuple(terminals)
                    if getattr(terminal, "owner", None) is core_object
                    and getattr(terminal, "role", None) == reference.semantic_role
                ]
                if len(matches) != 1:
                    issue("SLD_V5_TERMINAL_ROLE_UNRESOLVED", f"Core equipment {reference.equipment_id!r} does not expose exactly one owned terminal with semantic role {reference.semantic_role!r}.", connection_id, "SLD_CONNECTION")
            elif reference.kind == "authoring_terminal":
                node = node_by_id.get(reference.node_id)
                if node is None:
                    issue("SLD_V5_AUTHORING_NODE_UNRESOLVED", f"SLD v5 connection {connection_id!r} {side} authoring endpoint references a missing node.", connection_id, "SLD_CONNECTION")
                    return reference
                if binding_by_node.get(reference.node_id) is not None:
                    issue("SLD_V5_AUTHORING_TERMINAL_HAS_CORE_BINDING", f"SLD v5 authoring terminal on node {reference.node_id!r} cannot remain an authoring endpoint after Core equipment binding.", connection_id, "SLD_CONNECTION")
                    return reference
                try:
                    authoring = SLDEquipmentAuthoring.from_dict(node.get("authoring"))
                except (TypeError, ValueError) as exc:
                    issue("SLD_V5_AUTHORING_CONTRACT_INVALID", f"SLD v5 node {reference.node_id!r} has no valid authoring terminal contract: {exc}", connection_id, "SLD_CONNECTION")
                    return reference
                matches = [
                    terminal for terminal in authoring.terminal_interfaces
                    if terminal.role == reference.semantic_role
                    and all(
                        getattr(reference, field) is None
                        or getattr(terminal, field) == getattr(reference, field)
                        for field in ("phase", "conductor", "terminal_block")
                    )
                ]
                if len(matches) != 1:
                    issue("SLD_V5_AUTHORING_TERMINAL_UNRESOLVED", f"SLD v5 node {reference.node_id!r} does not expose exactly one authoring terminal matching role {reference.semantic_role!r} and its supplied qualifiers.", connection_id, "SLD_CONNECTION")
            elif reference.kind == "bus_attachment":
                try:
                    EndpointCompatibility.validate_reference(
                        EndpointReference.bus(reference.bus_id, reference.attachment_id),
                        network,
                    )
                except (TypeError, ValueError, KeyError) as exc:
                    issue("SLD_V5_BUS_ATTACHMENT_UNRESOLVED", f"SLD v5 connection {connection_id!r} {side} Bus attachment cannot be resolved in Core: {exc}", connection_id, "SLD_CONNECTION")
            elif reference.kind in {
                "control_pin", "measurement_channel", "instrumentation_endpoint",
                "protection_endpoint", "iec61850_endpoint",
            }:
                issue("SLD_V5_DOMAIN_ENDPOINT_VALIDATOR_MISSING", f"SLD v5 connection {connection_id!r} {side} {reference.kind} endpoint requires validation by its owning domain aggregate; no domain resolver is available in the Core-only validation context.", connection_id, "SLD_CONNECTION")
            return reference

        for index, connection in enumerate(connections):
            if not isinstance(connection, Mapping):
                issue("SLD_V5_CONNECTION_INVALID", f"SLD v5 connection at index {index} must be a mapping.", f"<index:{index}>", "SLD_CONNECTION")
                continue
            connection_id = connection.get("connection_id")
            if not isinstance(connection_id, str) or not connection_id.strip():
                connection_id = f"<index:{index}>"
                issue("SLD_V5_CONNECTION_ID_INVALID", "SLD v5 connection has no valid connection_id.", connection_id, "SLD_CONNECTION")
            raw_intent = connection.get("intent")
            try:
                intent = raw_intent if isinstance(raw_intent, SLDConnectionIntent) else SLDConnectionIntent.from_dict(raw_intent)
            except (TypeError, ValueError) as exc:
                issue("SLD_V5_CONNECTION_INTENT_INVALID", f"SLD v5 connection {connection_id!r} has an invalid typed intent: {exc}", connection_id, "SLD_CONNECTION")
                continue
            state = intent.state
            source = validate_endpoint(connection.get("source_reference"), connection_id, "source")
            target = validate_endpoint(connection.get("target_reference"), connection_id, "target")
            if source is not None and source.node_id != connection.get("source_node_id"):
                issue("SLD_V5_SOURCE_NODE_MISMATCH", f"SLD v5 connection {connection_id!r} source reference does not match source_node_id.", connection_id, "SLD_CONNECTION")
            if target is not None and target.node_id != connection.get("target_node_id"):
                issue("SLD_V5_TARGET_NODE_MISMATCH", f"SLD v5 connection {connection_id!r} target reference does not match target_node_id.", connection_id, "SLD_CONNECTION")
            raw_binding = connection.get("core_binding")
            if state == "bound":
                if source is None or target is None or raw_binding is None:
                    issue("SLD_V5_BOUND_CONNECTION_INCOMPLETE", f"Bound SLD v5 connection {connection_id!r} requires both typed endpoints and a Core connection binding.", connection_id, "SLD_CONNECTION")
                    continue
                try:
                    binding = raw_binding if isinstance(raw_binding, SLDCoreConnectionBinding) else SLDCoreConnectionBinding.from_dict(raw_binding)
                except (TypeError, ValueError) as exc:
                    issue("SLD_V5_CORE_CONNECTION_BINDING_INVALID", f"Bound SLD v5 connection {connection_id!r} has an invalid Core binding: {exc}", connection_id, "SLD_CONNECTION")
                    continue
                if binding.source_endpoint != source or binding.target_endpoint != target:
                    issue("SLD_V5_CORE_CONNECTION_ENDPOINT_MISMATCH", f"Bound SLD v5 connection {connection_id!r} typed endpoints do not match its Core connection binding.", connection_id, "SLD_CONNECTION")
                    continue
                if binding.record_type.strip().lower() != intent.kind.strip().lower():
                    issue("SLD_V5_CORE_CONNECTION_KIND_MISMATCH", f"Bound SLD v5 connection {connection_id!r} intent kind does not match its Core record discriminator.", connection_id, "SLD_CONNECTION")
                    continue
                if binding.source_revision > network.topology_revision:
                    issue("SLD_V5_CORE_CONNECTION_REVISION_INVALID", f"Bound SLD v5 connection {connection_id!r} references a future Core topology revision.", connection_id, "SLD_CONNECTION")
                    continue
                try:
                    core_connection = network.connectivity.get(binding.connection_id)
                except (AttributeError, KeyError, TypeError, ValueError) as exc:
                    issue("SLD_V5_CORE_CONNECTION_UNRESOLVED", f"Bound SLD v5 connection {connection_id!r} references missing Core connectivity record {binding.connection_id!r}: {exc}", connection_id, "SLD_CONNECTION")
                    continue
                if (
                    getattr(core_connection, "connection_id", None) != binding.connection_id
                    or str(getattr(core_connection, "kind", "")).strip().lower() != binding.record_type.strip().lower()
                ):
                    issue("SLD_V5_CORE_CONNECTION_IDENTITY_MISMATCH", f"Bound SLD v5 connection {connection_id!r} Core record identity or type does not match its binding.", connection_id, "SLD_CONNECTION")
                    continue

                def core_endpoint_identity(endpoint: Any) -> tuple[Any, ...] | None:
                    if getattr(endpoint, "is_terminal", False):
                        reference = endpoint.terminal_reference
                        return ("core_terminal", reference.object_id, reference.terminal_role, None, None)
                    if getattr(endpoint, "is_bus", False):
                        reference = endpoint.bus_reference
                        return ("bus_attachment", None, None, reference.object_id, reference.attachment_id)
                    return None

                expected_core_endpoints = (
                    core_endpoint_identity(core_connection.endpoint_a),
                    core_endpoint_identity(core_connection.endpoint_b),
                )
                actual_core_endpoints = tuple(
                    (
                        reference.kind,
                        reference.equipment_id,
                        reference.semantic_role,
                        reference.bus_id,
                        reference.attachment_id,
                    )
                    for reference in (source, target)
                )
                if any(endpoint is None for endpoint in expected_core_endpoints) or actual_core_endpoints != expected_core_endpoints:
                    issue("SLD_V5_CORE_CONNECTION_RECORD_ENDPOINT_MISMATCH", f"Bound SLD v5 connection {connection_id!r} endpoint pair does not match the authoritative Core connectivity record.", connection_id, "SLD_CONNECTION")
            elif raw_binding is not None:
                issue("SLD_V5_UNBOUND_CONNECTION_HAS_CORE_BINDING", f"Unbound SLD v5 connection {connection_id!r} must not carry an active Core connection binding.", connection_id, "SLD_CONNECTION")

        return SLDAssociationValidationResult(
            project_id=project_id,
            references=tuple(references),
            issues=tuple(issues),
        )

    @staticmethod
    def validate_sld_associations(
        context: Any,
        network: Network,
        presentation: Any,
    ) -> SLDAssociationValidationResult:
        """Validate persistent SLD/Core associations and retained orphan state.

        SLD structure remains presentation data. This Application-owned audit is
        read-only: it diagnoses stale or malformed references but never repairs
        presentation or infers Core connectivity from geometry.
        """
        if not hasattr(context, "project_id") or not isinstance(context.project_id, str):
            raise TypeError("context must expose a string project_id.")
        if not isinstance(network, Network):
            raise TypeError("network must be a Network.")
        if presentation is None:
            return SLDAssociationValidationResult(project_id=context.project_id)
        payload = presentation.to_dict() if hasattr(presentation, "to_dict") else presentation
        if not isinstance(payload, Mapping):
            raise TypeError("presentation must be an SLDDocument-like object or Mapping.")
        if payload.get("schema") == 5:
            return ValidationService._validate_sld_v5_associations(context, network, payload)

        issues: list[ValidationIssue] = []
        presentation_project_id = payload.get("project_id")
        if presentation_project_id is not None and presentation_project_id != context.project_id:
            issues.append(ValidationIssue(
                code="SLD_PROJECT_ID_MISMATCH",
                message="Persistent SLD project_id does not match ProjectContext.project_id.",
                severity=ValidationSeverity.ERROR,
            ))

        model = payload.get("model", {})
        if not isinstance(model, Mapping):
            issues.append(ValidationIssue(
                code="SLD_MODEL_INVALID",
                message="Persistent SLD model must be a mapping.",
                severity=ValidationSeverity.ERROR,
            ))
            return SLDAssociationValidationResult(project_id=context.project_id, issues=tuple(issues))

        nodes = model.get("nodes", ())
        if not isinstance(nodes, (list, tuple)):
            issues.append(ValidationIssue(
                code="SLD_NODES_INVALID",
                message="Persistent SLD nodes must be an array.",
                severity=ValidationSeverity.ERROR,
            ))
            return SLDAssociationValidationResult(project_id=context.project_id, issues=tuple(issues))

        references: list[SLDAssociationReference] = []
        node_by_id: dict[str, Mapping[str, Any]] = {}
        for index, node in enumerate(nodes):
            if not isinstance(node, Mapping):
                issues.append(ValidationIssue(
                    code="SLD_NODE_INVALID",
                    message=f"Persistent SLD node at index {index} must be a mapping.",
                    severity=ValidationSeverity.ERROR,
                    element_type="SLD_NODE",
                ))
                continue

            node_id = str(node.get("node_id", f"<index:{index}>"))
            if node_id in node_by_id:
                issues.append(ValidationIssue(
                    code="SLD_NODE_ID_DUPLICATE",
                    message=f"Persistent SLD node identity {node_id!r} is duplicated.",
                    severity=ValidationSeverity.ERROR,
                    element_id=node_id,
                    element_type="SLD_NODE",
                ))
            else:
                node_by_id[node_id] = node

            properties = node.get("properties", {})
            if not isinstance(properties, Mapping):
                issues.append(ValidationIssue(
                    code="SLD_NODE_PROPERTIES_INVALID",
                    message=f"Persistent SLD node {node_id!r} properties must be a mapping.",
                    severity=ValidationSeverity.ERROR,
                    element_id=node_id,
                    element_type="SLD_NODE",
                ))
                properties = {}

            lifecycle = str(properties.get("lifecycle_state", "BOUND")).strip().upper()
            equipment_id_value = node.get("equipment_id")
            equipment_id = (
                None
                if equipment_id_value is None or not str(equipment_id_value).strip()
                else str(equipment_id_value).strip()
            )

            if lifecycle == "ORPHANED":
                former_id = properties.get("orphaned_equipment_id")
                former_text = f" from former Core equipment {former_id!r}" if former_id else ""
                issues.append(ValidationIssue(
                    code="SLD_NODE_ORPHANED",
                    message=f"SLD node {node_id!r} is retained as an authored orphan{former_text}.",
                    severity=ValidationSeverity.WARNING,
                    element_id=node_id,
                    element_type="SLD_NODE",
                ))
                if equipment_id is not None:
                    issues.append(ValidationIssue(
                        code="SLD_ORPHAN_NODE_HAS_ACTIVE_EQUIPMENT_BINDING",
                        message=f"Orphaned SLD node {node_id!r} still carries active Core equipment binding {equipment_id!r}.",
                        severity=ValidationSeverity.ERROR,
                        element_id=equipment_id,
                        element_type="SLD_NODE",
                    ))
            elif lifecycle != "BOUND":
                issues.append(ValidationIssue(
                    code="SLD_NODE_LIFECYCLE_INVALID",
                    message=f"SLD node {node_id!r} has unsupported lifecycle state {lifecycle!r}.",
                    severity=ValidationSeverity.ERROR,
                    element_id=node_id,
                    element_type="SLD_NODE",
                ))

            if equipment_id is None:
                references.append(SLDAssociationReference(
                    node_id=node_id,
                    equipment_id=None,
                    state=SLDAssociationState.UNREFERENCED,
                ))
                if lifecycle != "ORPHANED":
                    issues.append(ValidationIssue(
                        code="SLD_NODE_EQUIPMENT_REFERENCE_MISSING",
                        message=f"Non-orphan SLD node {node_id!r} has no Core equipment identity.",
                        severity=ValidationSeverity.ERROR,
                        element_id=node_id,
                        element_type="SLD_NODE",
                    ))
                continue

            try:
                network.get_by_identity(equipment_id)
            except (KeyError, TypeError, ValueError):
                state = SLDAssociationState.UNRESOLVED
                issues.append(ValidationIssue(
                    code="SLD_EQUIPMENT_REFERENCE_UNRESOLVED",
                    message=f"Persistent SLD node {node_id!r} references missing Core equipment {equipment_id!r}.",
                    severity=ValidationSeverity.ERROR,
                    element_id=equipment_id,
                    element_type="SLD_NODE",
                ))
            else:
                state = SLDAssociationState.RESOLVED
            references.append(SLDAssociationReference(
                node_id=node_id,
                equipment_id=equipment_id,
                state=state,
            ))

        connections = model.get("connections", ())
        if not isinstance(connections, (list, tuple)):
            issues.append(ValidationIssue(
                code="SLD_CONNECTIONS_INVALID",
                message="Persistent SLD connections must be an array.",
                severity=ValidationSeverity.ERROR,
            ))
        else:
            for index, connection in enumerate(connections):
                if not isinstance(connection, Mapping):
                    issues.append(ValidationIssue(
                        code="SLD_CONNECTION_INVALID",
                        message=f"Persistent SLD connection at index {index} must be a mapping.",
                        severity=ValidationSeverity.ERROR,
                        element_type="SLD_CONNECTION",
                    ))
                    continue

                connection_id = str(connection.get("connection_id", f"<index:{index}>"))
                properties = connection.get("properties", {})
                if not isinstance(properties, Mapping):
                    issues.append(ValidationIssue(
                        code="SLD_CONNECTION_PROPERTIES_INVALID",
                        message=f"SLD connection {connection_id!r} properties must be a mapping.",
                        severity=ValidationSeverity.ERROR,
                        element_id=connection_id,
                        element_type="SLD_CONNECTION",
                    ))
                    properties = {}

                lifecycle = str(properties.get("lifecycle_state", "BOUND")).strip().upper()
                if lifecycle == "ORPHANED":
                    former_id = properties.get("orphaned_from_core_connection_id")
                    former_text = f" from former Core connection {former_id!r}" if former_id else ""
                    issues.append(ValidationIssue(
                        code="SLD_CONNECTION_ORPHANED",
                        message=f"SLD connection {connection_id!r} is retained as an authored orphan{former_text}.",
                        severity=ValidationSeverity.WARNING,
                        element_id=connection_id,
                        element_type="SLD_CONNECTION",
                    ))
                    if properties.get("core_connection_id") is not None:
                        issues.append(ValidationIssue(
                            code="SLD_ORPHAN_CONNECTION_HAS_ACTIVE_CORE_BINDING",
                            message=f"Orphaned SLD connection {connection_id!r} still carries an active Core connection binding.",
                            severity=ValidationSeverity.ERROR,
                            element_id=connection_id,
                            element_type="SLD_CONNECTION",
                        ))
                    if connection.get("source_endpoint") is not None or connection.get("target_endpoint") is not None:
                        issues.append(ValidationIssue(
                            code="SLD_ORPHAN_CONNECTION_HAS_SEMANTIC_ENDPOINT",
                            message=f"Orphaned SLD connection {connection_id!r} still carries semantic endpoint identity.",
                            severity=ValidationSeverity.ERROR,
                            element_id=connection_id,
                            element_type="SLD_CONNECTION",
                        ))
                elif lifecycle != "BOUND":
                    issues.append(ValidationIssue(
                        code="SLD_CONNECTION_LIFECYCLE_INVALID",
                        message=f"SLD connection {connection_id!r} has unsupported lifecycle state {lifecycle!r}.",
                        severity=ValidationSeverity.ERROR,
                        element_id=connection_id,
                        element_type="SLD_CONNECTION",
                    ))
                else:
                    connection_kind = str(properties.get("connection_kind", "")).strip().upper()
                    core_connection_id = properties.get("core_connection_id")
                    if connection_kind == "SIMPLE_WIRE" or core_connection_id is not None:
                        if not isinstance(core_connection_id, str) or not core_connection_id.strip():
                            issues.append(ValidationIssue(
                                code="SLD_WIRE_WITHOUT_CORE",
                                message=f"BOUND SLD Simple-Wire connection {connection_id!r} has no canonical Core connection identity.",
                                severity=ValidationSeverity.ERROR,
                                element_id=connection_id,
                                element_type="SLD_CONNECTION",
                            ))
                        elif connection_kind != "SIMPLE_WIRE":
                            issues.append(ValidationIssue(
                                code="SLD_CONNECTION_CORE_KIND_MISMATCH",
                                message=f"SLD connection {connection_id!r} carries a Core Simple-Wire identity but is not typed SIMPLE_WIRE.",
                                severity=ValidationSeverity.ERROR,
                                element_id=connection_id,
                                element_type="SLD_CONNECTION",
                            ))
                        else:
                            try:
                                core_connection = network.connectivity.get(core_connection_id.strip())
                            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                                issues.append(ValidationIssue(
                                    code="SLD_CORE_CONNECTION_REFERENCE_UNRESOLVED",
                                    message=f"BOUND SLD connection {connection_id!r} references missing Core Simple-Wire connection {core_connection_id!r}: {exc}",
                                    severity=ValidationSeverity.ERROR,
                                    element_id=connection_id,
                                    element_type="SLD_CONNECTION",
                                ))
                            else:
                                expected_endpoints = []
                                endpoint_error = None
                                for core_endpoint in (core_connection.endpoint_a, core_connection.endpoint_b):
                                    endpoint_mapping = core_endpoint.to_mapping()
                                    endpoint_kind = str(endpoint_mapping.get("kind") or "")
                                    endpoint_data = endpoint_mapping.get("endpoint")
                                    if endpoint_kind not in {"bus", "terminal"} or not isinstance(endpoint_data, Mapping):
                                        endpoint_error = f"unsupported Core endpoint kind {endpoint_kind!r}"
                                        break
                                    object_id = str(endpoint_data.get("object_id") or "")
                                    matching_nodes = []
                                    for candidate_id, candidate in node_by_id.items():
                                        candidate_properties = candidate.get("properties", {})
                                        if not isinstance(candidate_properties, Mapping):
                                            continue
                                        if (
                                            str(candidate.get("equipment_id") or "") == object_id
                                            and str(candidate_properties.get("lifecycle_state", "BOUND")).strip().upper() == "BOUND"
                                        ):
                                            matching_nodes.append((candidate_id, candidate))
                                    if len(matching_nodes) != 1:
                                        endpoint_error = (
                                            f"Core endpoint {endpoint_kind}:{object_id} resolves to "
                                            f"{len(matching_nodes)} BOUND SLD nodes; expected exactly one"
                                        )
                                        break
                                    node_id, _node = matching_nodes[0]
                                    expected_endpoints.append({
                                        "kind": "bus" if endpoint_kind == "bus" else "equipment",
                                        "node_id": node_id,
                                        "equipment_id": object_id if endpoint_kind == "terminal" else None,
                                        "terminal_role": endpoint_data.get("terminal_role") if endpoint_kind == "terminal" else None,
                                        "bus_id": object_id if endpoint_kind == "bus" else None,
                                        "attachment_id": endpoint_data.get("attachment_id") if endpoint_kind == "bus" else None,
                                        "terminal_point_id": None,
                                    })
                                if endpoint_error is not None:
                                    issues.append(ValidationIssue(
                                        code="SLD_CORE_ENDPOINT_NODE_UNRESOLVED",
                                        message=f"BOUND SLD connection {connection_id!r} cannot resolve its canonical Core endpoint to one BOUND SLD node: {endpoint_error}.",
                                        severity=ValidationSeverity.ERROR,
                                        element_id=connection_id,
                                        element_type="SLD_CONNECTION",
                                    ))
                                else:
                                    actual_endpoints = (
                                        connection.get("source_endpoint"),
                                        connection.get("target_endpoint"),
                                    )
                                    actual_node_ids = (
                                        connection.get("source_node_id"),
                                        connection.get("target_node_id"),
                                    )
                                    actual_endpoint_identities = tuple(
                                        None if endpoint is None else {
                                            field: endpoint.get(field)
                                            for field in (
                                                "kind", "node_id", "equipment_id",
                                                "terminal_role", "bus_id", "attachment_id",
                                                "terminal_point_id",
                                            )
                                        }
                                        for endpoint in actual_endpoints
                                    )
                                    expected_node_ids = tuple(item["node_id"] for item in expected_endpoints)
                                    if (
                                        actual_endpoint_identities != tuple(expected_endpoints)
                                        or tuple(actual_node_ids) != expected_node_ids
                                    ):
                                        issues.append(ValidationIssue(
                                            code="SLD_CORE_ENDPOINT_MISMATCH",
                                            message=f"BOUND SLD connection {connection_id!r} endpoint descriptors or node identities do not match Core Simple-Wire {core_connection_id!r}.",
                                            severity=ValidationSeverity.ERROR,
                                            element_id=connection_id,
                                            element_type="SLD_CONNECTION",
                                        ))

        return SLDAssociationValidationResult(
            project_id=context.project_id,
            references=tuple(references),
            issues=tuple(issues),
        )
    def invalidate(self) -> None:
        """Discard the previous result after authoritative model mutation."""
        self._result = None

    def read_validation(self) -> ValidationResult | None:
        """Return the latest validation snapshot, if one exists."""
        return self._result

    def _elements(self) -> tuple[Any, ...]:
        registry = self._network.registry
        return (
            *registry.buses,
            *registry.grids,
            *registry.generators,
            *registry.synchronous_machines,
            *registry.loads,
            *registry.motors,
            *registry.shunts,
            *registry.capacitors,
            *registry.reactors,
            *registry.solar,
            *registry.batteries,
            *registry.current_transformers,
            *registry.potential_transformers,
            *registry.capacitive_voltage_transformers,
            *registry.relays,
            *registry.lines,
            *registry.cables,
            *registry.transformers,
            *registry.breakers,
            *registry.switches,
            *registry.disconnectors,
            *registry.fuses,
        )


__all__ = ["ValidationService"]
