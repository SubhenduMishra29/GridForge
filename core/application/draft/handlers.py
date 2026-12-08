# ============================================================
# File: core/application/draft/handlers.py
# GridForge V2
# Author: Subhendu Mishra
# ============================================================
"""Application-owned draft authoring and deterministic Draft→Core commit."""

from __future__ import annotations

from typing import Any, Mapping

from core.model import EndpointReference, EquipmentType
from core.network import TopologyEndpointReference
from ..creation import CreationCommitIntent, CreationCommandPreparer, validate_creation_contract_metadata
from ..results import ApplicationResult
from ..services.simple_wire_service import SimpleWireConnectionService
from .network import DraftConnection, DraftEndpointReference, DraftEquipment, DraftNetwork


def _thaw_payload(value: Any) -> Any:
    """Convert immutable Command containers into canonical mutable containers."""
    if isinstance(value, Mapping):
        return {key: _thaw_payload(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_payload(item) for item in value]
    if isinstance(value, frozenset):
        return {_thaw_payload(item) for item in value}
    return value


def _draft_commit_replay_signature(value: Any) -> dict[str, Any] | None:
    """Return electrical/authoring graph content, excluding derived validation and registry echoes."""
    payload = _thaw_payload(value)
    if not isinstance(payload, Mapping):
        return None
    signature = dict(payload)
    signature.pop("validation_state", None)
    equipment = []
    for item in signature.get("equipment", ()):
        normalized = dict(item)
        # These fields are canonical registry metadata and validation output;
        # commit validation re-resolves them against the active registry.
        normalized.pop("parameter_contract", None)
        normalized.pop("conditional_requirements", None)
        normalized.pop("validation_state", None)
        equipment.append(normalized)
    signature["equipment"] = equipment
    connections = []
    for item in signature.get("connections", ()):
        normalized = dict(item)
        normalized.pop("validation_state", None)
        connections.append(normalized)
    signature["connections"] = connections
    return signature


def _record_draft_undo(draft: DraftNetwork, transaction: Any) -> None:
    """Register exact immutable DraftNetwork objects as the transaction inverse."""
    snapshot = draft.snapshot_state()
    transaction.record_undo(
        lambda snapshot=snapshot, draft=draft: draft.restore_state(snapshot)
    )


class DraftCommandHandlers:
    def __init__(self, draft_provider):
        self._draft_provider = draft_provider

    def _draft(self, command) -> DraftNetwork:
        document_id = command.payload.get("document_id")
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("Draft authoring command requires a captured document_id.")
        draft = self._draft_provider(document_id)
        if draft is None:
            raise RuntimeError("Application DraftNetwork is not active for the requested SLD document.")
        return draft

    def handlers(self):
        return {
            "draft.add_equipment": self.add_equipment,
            "draft.update_equipment": self.update_equipment,
            "draft.remove_equipment": self.remove_equipment,
            "draft.add_connection": self.add_connection,
            "draft.create_connection": self.add_connection,
            "draft.remove_connection": self.remove_connection,
            "draft.update_connection_route": self.update_connection_route,
            "draft.reconnect_connection": self.reconnect_connection,
            "draft.paste_selection": self.paste_selection,
            "draft.create_shunt_instrument": self.create_shunt_instrument,
        }

    def add_equipment(self, command, context, transaction):
        draft = self._draft(command)
        equipment = DraftEquipment.from_dict(
            _thaw_payload(command.payload["equipment"])
        )
        _record_draft_undo(draft, transaction)
        draft.add_equipment(equipment)
        return ApplicationResult.success_result(value={"draft_id": equipment.draft_id})

    def update_equipment(self, command, context, transaction):
        draft = self._draft(command)
        _record_draft_undo(draft, transaction)
        equipment = draft.update_equipment(
            str(command.payload["draft_id"]),
            **_thaw_payload(command.payload["changes"]),
        )
        return ApplicationResult.success_result(value={"draft_id": equipment.draft_id})

    def remove_equipment(self, command, context, transaction):
        draft = self._draft(command)
        _record_draft_undo(draft, transaction)
        equipment = draft.remove_equipment(str(command.payload["draft_id"]))
        return ApplicationResult.success_result(value={"draft_id": equipment.draft_id})

    def add_connection(self, command, context, transaction):
        draft = self._draft(command)
        connection = DraftConnection.from_dict(_thaw_payload(command.payload["connection"]))
        # Reject invalid candidates before registering a transaction inverse.
        # A failed preflight must not trigger snapshot restoration that replaces
        # otherwise unchanged draft objects and can stale UI projection references.
        network = getattr(context, "network", None)
        draft.validate_connection_candidate(connection, network=network)
        _record_draft_undo(draft, transaction)
        draft.add_connection(connection, network=network)
        return ApplicationResult.success_result(value={"connection_id": connection.connection_id})

    def update_connection_route(self, command, context, transaction):
        draft = self._draft(command)
        payload = command.payload
        if str(payload.get("project_id", "")) != draft.project_id:
            raise ValueError("Draft route update project_id does not match the active project.")
        if int(payload.get("activation_generation", -1)) != draft.activation_generation:
            raise ValueError(
                "Draft route update activation_generation does not match the active project."
            )
        connection_id = str(payload["connection_id"])
        # Build and validate the replacement before recording an inverse. A
        # rejected edit must leave both the draft object and command history intact.
        current = next(
            (item for item in draft.connections if item.connection_id == connection_id),
            None,
        )
        if current is None:
            raise KeyError(f"Unknown draft connection: {connection_id}")
        replacement = DraftConnection(
            connection_id=current.connection_id,
            source=current.source,
            target=current.target,
            connection_kind=current.connection_kind,
            route=_thaw_payload(payload["route"]),
            validation_state=dict(current.validation_state),
            layer_id=current.layer_id,
        )
        draft.validate_connection_candidate(
            replacement,
            replacing_connection_id=connection_id,
            network=getattr(context, "network", None),
        )
        _record_draft_undo(draft, transaction)
        updated = draft.update_connection_route(
            connection_id,
            _thaw_payload(payload["route"]),
        )
        return ApplicationResult.success_result(
            value={"connection_id": updated.connection_id}
        )


    def reconnect_connection(self, command, context, transaction):
        """Preflight and replace one endpoint while retaining route/layer/identity."""
        draft = self._draft(command)
        payload = command.payload
        connection_id = str(payload["connection_id"])
        current = next(
            (item for item in draft.connections if item.connection_id == connection_id),
            None,
        )
        if current is None:
            raise KeyError(f"Unknown draft connection: {connection_id}")
        expected_source = DraftEndpointReference.from_value(_thaw_payload(payload["expected_source"]))
        expected_target = DraftEndpointReference.from_value(_thaw_payload(payload["expected_target"]))
        replacement_endpoint = DraftEndpointReference.from_value(_thaw_payload(payload["replacement_endpoint"]))
        if current.source != expected_source or current.target != expected_target:
            raise ValueError(
                f"{connection_id}: reconnect rejected because the selected wire endpoints changed."
            )
        end = payload.get("end")
        if end not in {"source", "target"}:
            raise ValueError("Draft reconnect end must be exactly 'source' or 'target'.")
        selected_endpoint = current.source if end == "source" else current.target
        if replacement_endpoint == selected_endpoint:
            raise ValueError("Draft reconnect replacement must differ from the selected endpoint.")
        source = replacement_endpoint if end == "source" else current.source
        target = replacement_endpoint if end == "target" else current.target
        candidate = DraftConnection(
            connection_id=current.connection_id,
            source=source,
            target=target,
            connection_kind=current.connection_kind,
            route=dict(current.route),
            validation_state=dict(current.validation_state),
            layer_id=current.layer_id,
        )
        draft.validate_connection_candidate(
            candidate,
            replacing_connection_id=connection_id,
            network=getattr(context, "network", None),
            allow_endpoint_replacement=True,
        )
        # Replacement is atomic. Register the inverse with the exact new
        # immutable object as the only permitted occupant of this identity;
        # rollback must still reject unrelated concurrent identity changes.
        snapshot = draft.snapshot_state()
        updated = draft.replace_connection(candidate)
        transaction.record_undo(
            lambda snapshot=snapshot, updated=updated, draft=draft:
                draft.restore_state(
                    snapshot,
                    expected_replacements={updated.connection_id: updated},
                )
        )
        return ApplicationResult.success_result(
            value={"connection_id": updated.connection_id},
            message=f"Draft wire {connection_id} reconnected at its {end} end.",
            metadata={
                "connection_id": connection_id,
                "reconnected_end": end,
                "route_preserved": True,
                "layer_id": updated.layer_id,
            },
        )

    def remove_connection(self, command, context, transaction):
        draft = self._draft(command)
        _record_draft_undo(draft, transaction)
        connection = draft.remove_connection(str(command.payload["connection_id"]))
        return ApplicationResult.success_result(value={"connection_id": connection.connection_id})

    def create_shunt_instrument(self, command, context, transaction):
        """Preflight and atomically add a PT/CVT draft plus its primary leads."""
        draft = self._draft(command)
        payload = _thaw_payload(command.payload)
        equipment = DraftEquipment.from_dict(payload["equipment"])
        connections = tuple(
            DraftConnection.from_dict(item) for item in payload["connections"]
        )
        equipment_type = str(equipment.equipment_type).strip().lower()
        expected_roles = (
            ("primary_a", "primary_b")
            if equipment_type == "potential_transformer"
            else ("H1", "H2") if equipment_type == "cvt" else ()
        )
        if not expected_roles:
            raise ValueError("Draft shunt authoring supports potential_transformer or cvt only.")
        if not set(expected_roles).issubset(set(equipment.terminal_contract)):
            raise ValueError(
                f"{equipment_type}: draft terminal contract must include primary roles {expected_roles!r}."
            )
        if tuple(equipment.required_connection_terminals) != tuple(expected_roles):
            raise ValueError(
                f"{equipment_type}: both primary terminals must be required draft connections."
            )
        if len(connections) != 2:
            raise ValueError("PT/CVT draft authoring requires exactly two primary connections.")
        connection_ids = tuple(item.connection_id for item in connections)
        if len(set(connection_ids)) != 2:
            raise ValueError("PT/CVT primary connections require distinct connection identities.")
        connected_roles = []
        for connection in connections:
            matches = [
                endpoint.terminal_role
                for endpoint in (connection.source, connection.target)
                if endpoint.is_terminal
                and endpoint.scope == "draft"
                and endpoint.object_id == equipment.draft_id
                and endpoint.equipment_type == equipment_type
            ]
            if len(matches) != 1 or matches[0] not in expected_roles:
                raise ValueError(
                    f"{connection.connection_id}: each primary lead must terminate at exactly one "
                    f"{equipment_type} primary terminal."
                )
            connected_roles.append(matches[0])
        if set(connected_roles) != set(expected_roles):
            raise ValueError(
                f"{equipment_type}: primary leads must connect each of {expected_roles!r} exactly once."
            )
        if equipment.draft_id in {item.draft_id for item in draft.equipment}:
            raise ValueError(f"Draft equipment already exists: {equipment.draft_id}")
        if set(connection_ids) & {item.connection_id for item in draft.connections}:
            raise ValueError("PT/CVT primary connection identity collides with an existing draft wire.")

        # Clone-and-preflight ensures both lead connections and the symbol enter
        # the live DraftNetwork as one undoable mutation or not at all.
        candidate = DraftNetwork.from_dict(
            draft.to_dict(),
            project_id=draft.project_id,
            activation_generation=draft.activation_generation,
        )
        candidate.add_equipment(equipment)
        network = getattr(context, "network", None)
        for connection in connections:
            candidate.add_connection(connection, network=network)
        errors = candidate.validate(network=network)
        if errors:
            raise ValueError("PT/CVT draft attachment is invalid: " + "; ".join(errors))

        _record_draft_undo(draft, transaction)
        draft.add_equipment(equipment)
        for connection in connections:
            draft.add_connection(connection, network=network)
        return ApplicationResult.success_result(
            value={"draft_id": equipment.draft_id, "connection_ids": connection_ids},
            metadata={
                "equipment_type": equipment_type,
                "draft_id": equipment.draft_id,
                "connection_ids": connection_ids,
                "primary_terminals": expected_roles,
                "atomic": True,
            },
        )

    def paste_selection(self, command, context, transaction):
        """Preflight and add a complete clipboard graph under one transaction."""
        draft = self._draft(command)
        payload = _thaw_payload(command.payload)
        equipment = tuple(
            DraftEquipment.from_dict(item)
            for item in payload.get("equipment", ())
        )
        connections = tuple(
            DraftConnection.from_dict(item)
            for item in payload.get("connections", ())
        )
        if not equipment:
            raise ValueError("A draft clipboard paste requires at least one equipment item.")
        equipment_ids = tuple(item.draft_id for item in equipment)
        connection_ids = tuple(item.connection_id for item in connections)
        if len(set(equipment_ids)) != len(equipment_ids):
            raise ValueError("Clipboard paste contains duplicate draft equipment identities.")
        if len(set(connection_ids)) != len(connection_ids):
            raise ValueError("Clipboard paste contains duplicate draft connection identities.")
        if set(equipment_ids) & {item.draft_id for item in draft.equipment}:
            raise ValueError("Clipboard paste collides with existing DraftNetwork equipment.")
        if set(connection_ids) & {item.connection_id for item in draft.connections}:
            raise ValueError("Clipboard paste collides with existing DraftNetwork connections.")

        # Validate the complete candidate graph before touching the live DraftNetwork.
        candidate = DraftNetwork.from_dict(
            draft.to_dict(),
            project_id=draft.project_id,
            activation_generation=draft.activation_generation,
        )
        for item in equipment:
            candidate.add_equipment(item)
        network = getattr(context, "network", None)
        for connection in connections:
            candidate.add_connection(connection, network=network)

        # One inverse snapshot makes the complete group atomic for rollback/undo.
        _record_draft_undo(draft, transaction)
        for item in equipment:
            draft.add_equipment(item)
        for connection in connections:
            draft.add_connection(connection, network=network)
        return ApplicationResult.success_result(
            value={"draft_ids": equipment_ids, "connection_ids": connection_ids},
            metadata={"draft_ids": equipment_ids, "connection_ids": connection_ids},
        )


class DraftConnectivityResolver:
    def _to_core_endpoint(self, endpoint, core_id_map):
        """Translate one canonical DraftEndpointReference to Core identity."""
        if endpoint.scope == "draft":
            try:
                core_id = core_id_map[endpoint.object_id]
            except KeyError as exc:
                raise ValueError(
                    f"Draft endpoint references unknown draft equipment {endpoint.object_id!r}."
                ) from exc
        else:
            core_id = endpoint.object_id

        if endpoint.is_junction:
            return TopologyEndpointReference.from_junction(core_id)

        if endpoint.is_bus:
            return EndpointReference.bus(
                core_id,
                endpoint.attachment_id or "",
            )

        # Draft/catalogue names are not always Core EquipmentType values.
        # PT and CT use their domain TYPE identities ("pt" and "ct") in Core.
        equipment_type_aliases = {
            "potential_transformer": "pt",
            "current_transformer": "ct",
        }
        core_type = equipment_type_aliases.get(
            str(endpoint.equipment_type or "").strip().lower(),
            str(endpoint.equipment_type or "").strip().lower(),
        )
        try:
            equipment_type = EquipmentType(core_type)
        except ValueError as exc:
            raise ValueError(
                f"Unsupported draft endpoint equipment type: {endpoint.equipment_type!r}"
            ) from exc
        return EndpointReference.terminal(
            equipment_type=equipment_type,
            equipment_id=core_id,
            terminal_role=endpoint.terminal_role or "",
        )

    _to_core_connection_endpoint = _to_core_endpoint


class CommitNetworkHandler:
    def __init__(self, draft_provider, command_executor, creation_contract_provider=None):
        if not callable(command_executor):
            raise TypeError("command_executor must be callable.")
        if creation_contract_provider is not None and not callable(creation_contract_provider):
            raise TypeError("creation_contract_provider must be callable or None.")
        self._draft_provider = draft_provider
        self._command_executor = command_executor
        self._creation_contract_provider = creation_contract_provider
        self._resolver = DraftConnectivityResolver()

    @staticmethod
    def _core_id_for(item) -> str:
        """Derive the deterministic Application-owned Core identity for a draft."""
        equipment_type = str(item.equipment_type).strip().lower()
        draft_id = str(item.draft_id).strip()
        if not equipment_type or not draft_id:
            raise ValueError("Draft equipment requires non-empty type and draft identity.")
        return f"{equipment_type}-{draft_id}"

    @staticmethod
    def _terminal_for_equipment(item, endpoint, semantic_name):
        return (
            endpoint.is_terminal
            and endpoint.scope == "draft"
            and endpoint.object_id == item.draft_id
            and endpoint.equipment_type == str(item.equipment_type).strip().lower()
            and endpoint.terminal_role == semantic_name
        )

    def _resolve_equipment_endpoints(self, item, core_ids, connections):
        """Resolve only endpoint fields represented by actual draft connections.

        Placement and property editing must remain possible before wiring. A creation
        endpoint mapping describes how a connected terminal is passed to a Core create
        command; it does not, by itself, make that terminal mandatory or connected.
        DraftConnection is the sole topology authority. Required connection
        cardinality must be defined by explicit equipment-specific commit rules;
        it must not be inferred from endpoint mappings.
        """
        resolved = {}
        for semantic_name in sorted(item.endpoint_mapping):
            if semantic_name not in item.terminal_contract:
                raise ValueError(
                    f"{item.draft_id}: mapped endpoint {semantic_name!r} does not identify "
                    "a canonical equipment terminal."
                )

            terminal_connections = []
            for connection in connections:
                if self._terminal_for_equipment(item, connection.source, semantic_name):
                    terminal_connections.append((connection, connection.target))
                if self._terminal_for_equipment(item, connection.target, semantic_name):
                    terminal_connections.append((connection, connection.source))

            if len(terminal_connections) > 1:
                raise ValueError(
                    f"{item.draft_id}: terminal {semantic_name!r} has multiple "
                    f"DraftConnections ({len(terminal_connections)}); resolve the "
                    "connection conflict before commit."
                )

            # An unwired terminal is allowed here. Do not promote
            # DraftEquipment.endpoints into a parallel topology source; the draft
            # connection graph is authoritative and a missing endpoint remains absent.
            if not terminal_connections:
                continue

            _, graph_endpoint = terminal_connections[0]
            resolved[semantic_name] = self._resolver._to_core_endpoint(
                graph_endpoint, core_ids
            )
        return resolved

    @staticmethod
    def _validate_connection_terminal_compatibility(snapshot, canonical_contracts, registry):
        """Reject Simple Wire endpoints not approved by trusted terminal contracts.

        Terminal inventories describe physical terminals; they do not imply that
        every terminal participates in ordinary electrical topology. CT/PT/CVT
        measurement-secondary terminals must use measurement/acquisition workflows.
        """
        draft_by_id = {item.draft_id: item for item in snapshot.equipment}
        for connection in snapshot.connections:
            if connection.connection_kind != "simple_wire":
                raise ValueError(
                    f"{connection.connection_id}: unsupported connection kind "
                    f"{connection.connection_kind!r}."
                )
            for endpoint in (connection.source, connection.target):
                if not endpoint.is_terminal:
                    continue
                if endpoint.scope == "draft":
                    item = draft_by_id.get(endpoint.object_id)
                    if item is None:
                        raise ValueError(
                            f"{connection.connection_id}: terminal endpoint references "
                            f"unknown draft equipment {endpoint.object_id!r}."
                        )
                    if str(item.equipment_type).strip().lower() != endpoint.equipment_type:
                        raise ValueError(
                            f"{connection.connection_id}: endpoint equipment type does "
                            "not match its canonical draft equipment."
                        )
                    contract = canonical_contracts[item.draft_id]
                else:
                    # Core endpoint identities use domain TYPE values ("pt",
                    # "ct"), while the neutral creation catalogue uses
                    # descriptive authoring family names.
                    canonical_type = {
                        "pt": "potential_transformer",
                        "ct": "current_transformer",
                    }.get(
                        str(endpoint.equipment_type or "").strip().lower(),
                        str(endpoint.equipment_type or "").strip().lower(),
                    )
                    contract = registry.resolve(canonical_type)

                requirements = contract.get("terminal_requirements", ())
                requirement = next(
                    (record for record in requirements
                     if record.get("terminal_name") == endpoint.terminal_role),
                    None,
                )
                if requirement is None:
                    raise ValueError(
                        f"{connection.connection_id}: terminal "
                        f"{endpoint.equipment_type}.{endpoint.terminal_role} is not "
                        "present in the trusted canonical creation contract."
                    )
                allowed = set(requirement.get("allowed_connection_types", ()))
                if not ({"electrical", "simple_wire"} & allowed):
                    raise ValueError(
                        f"{connection.connection_id}: terminal "
                        f"{endpoint.equipment_type}.{endpoint.terminal_role} does not "
                        "permit ordinary electrical Simple Wire connections; use the "
                        "dedicated measurement/acquisition workflow where applicable."
                    )

    def __call__(self, command, context, transaction):
        payload = command.payload
        document_id = payload.get("document_id")
        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("CommitNetworkCommand requires a captured document_id.")
        active_draft = self._draft_provider(document_id)
        if active_draft is None:
            raise RuntimeError("Application DraftNetwork is not active.")

        project_id = str(payload["project_id"])
        activation_generation = int(payload["activation_generation"])
        if project_id != active_draft.project_id:
            raise ValueError("CommitNetworkCommand project_id does not match the active project.")
        if activation_generation != active_draft.activation_generation:
            raise ValueError(
                "CommitNetworkCommand activation_generation does not match the active project."
            )

        expected_snapshot_id = payload.get("draft_snapshot_id")
        expected_revision = payload.get("draft_revision")
        if (
            not isinstance(expected_snapshot_id, str)
            or not expected_snapshot_id.strip()
            or isinstance(expected_revision, bool)
            or not isinstance(expected_revision, int)
            or expected_revision < 0
        ):
            raise ValueError("CommitNetworkCommand requires a valid captured DraftNetwork version token.")
        token_matches = active_draft.version_token == (expected_snapshot_id, expected_revision)
        # Undo restores the exact graph captured by the original commit, while
        # correctly advancing its monotonic revision. Redo replays that original
        # command. Permit replay only when the entire captured graph payload is
        # byte-for-byte equivalent in value to the current authoritative graph;
        # any intervening authoring edit remains a hard stale-command rejection.
        captured_graph = _thaw_payload(payload.get("draft_network"))
        captured_signature = _draft_commit_replay_signature(captured_graph)
        active_signature = _draft_commit_replay_signature(active_draft.to_dict())
        graph_matches = (
            captured_signature is not None
            and captured_signature == active_signature
        )
        if not token_matches and not graph_matches:
            active_payload = active_draft.to_dict()
            differing_fields = tuple(
                key for key in sorted(set(captured_graph or {}) | set(active_payload))
                if (captured_graph or {}).get(key) != active_payload.get(key)
            )
            captured_equipment_ids = tuple(
                str(item.get("draft_id", "")) for item in (captured_graph or {}).get("equipment", ())
            )
            active_equipment_ids = tuple(item.draft_id for item in active_draft.equipment)
            captured_connection_ids = tuple(
                str(item.get("connection_id", "")) for item in (captured_graph or {}).get("connections", ())
            )
            active_connection_ids = tuple(item.connection_id for item in active_draft.connections)
            active_equipment_payload = {
                item.draft_id: item.to_dict() for item in active_draft.equipment
            }
            equipment_differences = {
                str(item.get("draft_id", "")): tuple(
                    key for key in sorted(set(item) | set(active_equipment_payload.get(str(item.get("draft_id", "")), {})))
                    if item.get(key) != active_equipment_payload.get(str(item.get("draft_id", "")), {}).get(key)
                )
                for item in (captured_graph or {}).get("equipment", ())
                if item.get("draft_id") in active_equipment_payload
            }
            raise ValueError(
                "CommitNetworkCommand DraftNetwork version token is stale and "
                "its captured graph differs from the active document; fields: "
                + ", ".join(differing_fields)
                + f"; equipment IDs captured/active={captured_equipment_ids!r}/{active_equipment_ids!r}"
                + f"; connection IDs captured/active={captured_connection_ids!r}/{active_connection_ids!r}"
                + f"; equipment field differences={equipment_differences!r}"
                + f"; validation captured/active={(captured_graph or {}).get('validation_state')!r}/{active_payload.get('validation_state')!r}"
            )

        # The Application-owned graph is authoritative. The command carries
        # its immutable version token; commit the exact active object only when
        # that token still matches. Do not rebuild a second graph from a
        # serialized command payload, which can normalize presentation data
        # differently and create a false stale-content mismatch.
        snapshot = active_draft
        if not snapshot.equipment and not snapshot.connections:
            raise ValueError(
                "DraftNetwork commit is empty; add equipment or connections before committing."
            )

        registry = self._creation_contract_provider() if self._creation_contract_provider is not None else None
        if registry is None:
            raise RuntimeError(
                "Canonical creation contracts are not configured in the Application composition path."
            )
        canonical_contracts = {}
        for item in snapshot.equipment:
            canonical_contract = registry.resolve(item.equipment_type)
            validate_creation_contract_metadata(
                equipment_type=item.equipment_type,
                command_type=item.command_type,
                id_field=item.id_field,
                parameter_mapping=item.parameter_mapping,
                endpoint_mapping=item.endpoint_mapping,
                terminal_contract=item.terminal_contract,
                required_connection_terminals=item.required_connection_terminals,
                parameter_contract=item.parameter_contract,
                conditional_requirements=item.conditional_requirements,
                canonical_contract=canonical_contract,
                command_field_dispositions=item.command_field_dispositions,
            )
            canonical_contracts[item.draft_id] = canonical_contract

        self._validate_connection_terminal_compatibility(
            snapshot, canonical_contracts, registry
        )

        errors = snapshot.validate(getattr(context, "network", None))
        errors += snapshot.validate_required_connections()
        if errors:
            raise ValueError("Draft validation failed: " + "; ".join(errors))

        network = getattr(context, "network", None)
        if network is None:
            raise RuntimeError("CommitNetworkHandler requires the canonical Core Network.")

        # Allocate deterministic identities and detect global Core collisions
        # before any Core mutation is permitted.
        core_ids = {
            item.draft_id: self._core_id_for(item)
            for item in sorted(snapshot.equipment, key=lambda item: item.draft_id)
        }
        if len(set(core_ids.values())) != len(core_ids):
            raise ValueError("Draft equipment maps to duplicate Core identities.")

        for draft_id, core_id in core_ids.items():
            try:
                network.get_by_identity(core_id)
            except KeyError:
                continue
            raise ValueError(
                f"Core identity collision: draft equipment {draft_id!r} "
                f"maps to existing Core identity {core_id!r}."
            )

        # Prepare every Core equipment command before the first transaction
        # mutation. CreationCommandPreparer is the sole creation translation
        # boundary; command construction performs the canonical required-field
        # and payload-shape checks.
        preparer = CreationCommandPreparer()
        prepared_commands = []
        created_elements = []
        for item in sorted(snapshot.equipment, key=lambda value: value.draft_id):
            values = dict(item.engineering_data)
            # display_name is only projected into an existing canonical name
            # parameter mapping; it is never added as an ad-hoc intent field.
            if "name" not in values:
                for parameter_id, command_field in item.parameter_mapping.items():
                    if command_field == "name":
                        values[parameter_id] = item.display_name
                        break

            canonical_contract = canonical_contracts[item.draft_id]
            intent = CreationCommitIntent(
                command_type=canonical_contract["command_type"],
                id_field=canonical_contract["id_field"],
                object_id=core_ids[item.draft_id],
                parameter_mapping=canonical_contract["parameter_mapping"],
                endpoint_mapping=canonical_contract["endpoint_mapping"],
                values=values,
                endpoints=self._resolve_equipment_endpoints(item, core_ids, snapshot.connections),
                position=item.placement,
                parameter_contract=canonical_contract["parameter_contract"],
                conditional_requirements=canonical_contract["conditional_requirements"],
                equipment_type=canonical_contract["equipment_type"],
                command_field_dispositions=canonical_contract.get("command_field_dispositions", {}),
            )
            prepared = preparer.prepare(intent, canonical_contract=canonical_contract)
            prepared_commands.append(prepared)
            x, y = item.placement if item.placement is not None else (None, None)
            created_elements.append({
                "draft_id": item.draft_id,
                "core_id": core_ids[item.draft_id],
                "element_type": item.equipment_type,
                "x": x,
                "y": y,
                "presentation": dict(item.presentation),
                "sld_node_id": f"sld-core-{core_ids[item.draft_id]}",
                "command_field_dispositions": {
                    field_name: dict(disposition)
                    for field_name, disposition in canonical_contract.get(
                        "command_field_dispositions", {}
                    ).items()
                },
            })

        # Prepare every Simple Wire command before the first Core mutation as
        # well. DraftConnectivityResolver remains the sole endpoint identity
        # translation boundary; the Simple Wire service owns command creation.
        connection_service = SimpleWireConnectionService()
        prepared_connections = []
        committed_connections = []
        for connection in sorted(snapshot.connections, key=lambda value: value.connection_id):
            source = self._resolver._to_core_connection_endpoint(connection.source, core_ids)
            target = self._resolver._to_core_connection_endpoint(connection.target, core_ids)
            prepared_connections.append(
                connection_service.create_command(
                    connection_id=connection.connection_id,
                    source=source,
                    target=target,
                )
            )
            committed_connections.append({
                "connection_id": connection.connection_id,
                "endpoint_a": dict(source.to_mapping()),
                "endpoint_b": dict(target.to_mapping()),
                "connection_kind": connection.connection_kind,
                "route": dict(connection.route),
                "layer_id": connection.layer_id,
            })

        # Draft authoring state is a transaction participant. It is cleared
        # for the successful commit, and the registered inverse restores the
        # exact command snapshot if Core/SLD pre-commit validation fails or if
        # the committed history entry is undone.
        draft_snapshot = active_draft.to_dict()
        transaction.record_undo(
            lambda snapshot=draft_snapshot, draft=active_draft: draft.restore_snapshot(snapshot)
        )

        for prepared_command in prepared_commands:
            self._command_executor(prepared_command, transaction)

        for prepared_command in prepared_connections:
            self._command_executor(prepared_command, transaction)

        active_draft.clear_after_commit()
        return ApplicationResult.success_result(
            value={
                "project_id": project_id,
                "equipment_count": len(snapshot.equipment),
                "connection_count": len(snapshot.connections),
            },
            metadata={
            "created_elements": tuple(created_elements),
                "committed_connections": tuple(committed_connections),
            },
        )


__all__ = ["DraftCommandHandlers", "DraftConnectivityResolver", "CommitNetworkHandler"]
