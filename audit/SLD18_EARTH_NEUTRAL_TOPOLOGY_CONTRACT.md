# SLD-18 — explicit grounding, bonding and earth/neutral return contract

**Status:** source-grounded architecture audit and coordination proposal; not an implementation approval.  
**Baseline:** PR #2022 head `fc0d9536c123018fe2bf64e1c93e280bee4ceaa1`.  
**Scope:** shared grounding/bonding/earth-return semantics needed by SLD-16 and wider phase-domain topology.

## 1. Existing source contracts

### Phase-domain graph
- `PhaseDomainNodeKind` distinguishes `EARTH_NODE` (local earth) and `EARTH_REFERENCE` (global reference). The graph permits only one global `EARTH_REFERENCE`.
- Earth-domain nodes must use conductor role `EARTH`, carry no conductor_id, and cannot claim equipment-terminal or Bus-attachment identity.
- `PhaseDomainConnection` stores finite complex impedance in ohms, in-service state and optional `source_reference`.
- Connection kinds are semantically distinct: `BOND`, `EQUIPMENT_BOND`, `SCREEN_BOND`, `GROUND_ELECTRODE`, and `EARTH_RETURN`.
- `GROUND_ELECTRODE` must join one physical conductor node to one local `EARTH_NODE`; phase and pilot conductors cannot be permanently grounded by this connection kind.
- `EARTH_RETURN` joins explicit earth-domain nodes and requires a local `EARTH_NODE`.
- `EQUIPMENT_BOND` requires an explicit PE endpoint; `SCREEN_BOND` requires an explicit shield endpoint. Generic `BOND` is not permitted to substitute for these typed relationships.
- The graph does not infer earth equipotentiality or earth reachability from a node's existence. Explicit paths and declared impedance are required.

### Transformer grounding
- `plugins/transformer/grounding.py` models winding designation, grounding method, resistance/reactance in ohms and neutral availability.
- It distinguishes ungrounded, solidly grounded, resistance-grounded, reactance-grounded and impedance-grounded configurations and validates method-specific impedance constraints.
- The plugin documents physical equipment capability only; conversion to per-unit and sequence-network representation belongs to network/solver layers.
- The transformer phase-domain projection creates a neutral terminal node, local earth node and earth reference, then uses a source-referenced `GROUND_ELECTRODE` edge with the winding's neutral-grounding impedance and a separate `EARTH_RETURN` edge with the declared earth-return impedance.
- Source preparation independently requires a canonical N terminal, exactly one source-referenced grounding edge, matching explicit grounding impedance, and a local earth node with an explicit path to global earth reference. It rejects missing or ideal zero impedance for the grounded source model.

### Persistence and lifecycle
- Phase-domain nodes/connections are persisted by connectivity schema 3.
- Application graph create/update/remove commands and the phase-domain conductor service already provide transaction rollback and reversible-command patterns.

## 2. Semantic layers that must remain separate

1. **Equipment grounding capability/configuration:** what the equipment winding or source declares (method, neutral availability and equipment-side impedance).
2. **Physical terminal identity:** the actual neutral, PE, shield, case or other canonical terminal. A local-earth node is not an equipment terminal.
3. **Local earth domain:** a bounded physical earth region/reference point, not automatically the global equipotential reference.
4. **Connection element:** the typed electrode, equipment bond, screen bond, bond or earth-return relationship, with explicit endpoints and impedance.
5. **Network/solver projection:** only the explicit, commissioned physical graph and compatible impedance data may contribute to a numerical equivalent. A topology association alone is not a solver model.

Do not collapse these layers into a generic `grounded=True` flag or a single zero-ohm edge.

## 3. Required shared contract

- Every physical endpoint must have a stable canonical identity and typed role; no connection may invent a neutral, PE, shield, case or instrument primary terminal.
- Every connection kind must define allowed endpoint classes, directionality if relevant, equipment ownership, duplicate rules and permitted in-service states.
- Local-earth references need an explicit scope/identity policy. A local earth node must not be silently reused as another installation's earth node or treated as the unique global reference.
- Connection impedance must be declared in ohms, finite and source/evidence referenced. Method-specific constraints (including when zero is physically valid) belong to the owning typed contract, not a generic default.
- Equipment configuration and graph edge values must agree where both describe the same physical connection. Source preparation's existing comparison is the precedent for source neutral grounding.
- Earth-return paths must remain explicit and independently impedance-bearing. Do not infer return impedance from electrode impedance, or vice versa.
- Provenance must identify the source record, equipment/winding or terminal scope, revision and commissioning/qualification state. Missing or stale evidence must remain unqualified.
- Topology snapshots must preserve endpoint identity and typed connection identity; a local-earth node must never masquerade as a Bus or terminal attachment.
- Persistence/version migration must preserve legacy evidence without inferring missing earth paths, neutral availability, or impedance.
- Create/update/delete, rollback, undo/redo and save/reopen must preserve exact connection endpoints and provenance, including dependent-edge deletion ordering.
- Solver projections must reject unsupported or uncommissioned grounding arrangements rather than silently approximating them.

## 4. SLD-16 interface requirements

PT/CVT primary terminal-to-local-earth association is not automatically a `GROUND_ELECTRODE`, equipment case bond, secondary PE link or earth-return path. SLD-16 must consume the shared endpoint/reference semantics without weakening their endpoint restrictions. The instrument primary winding remains a two-sided shunt branch with distinct terminal identities; grounding one side must not join the two sides or imply a solver equivalent.

The dedicated PT/CVT primary binding and its impedance/evidence must be explicitly represented and validated. Its relationship to a physical earth connection must be defined by the shared SLD-18 contract rather than by overloading an existing connection kind.

## 5. Decisions requiring engineering-owner review

- Local-earth identity scope: project-wide reusable domain, installation/site domain, or equipment-owned local reference.
- Whether equipment grounding configuration owns the impedance value while a graph edge references it, or whether the edge is the sole physical impedance authority. The source-preparation precedent should guide consistency.
- Whether a separate typed terminal-to-local-earth connection kind is needed for instrument primary endpoints, and its exact endpoint constraints.
- Whether multiple earth references can be modelled by explicit domain identifiers while retaining one global solver reference per study snapshot.
- Commissioning/evidence schema and revision invalidation rules.
- Deterministic dependent deletion and undo/redo semantics across equipment configuration, graph edges, local-earth nodes and topology snapshots.
- Connectivity schema evolution and migration behavior.

Until these decisions are approved and implemented, retain existing fail-closed behavior for unsupported arrangements. This proposal does not authorize new grounding paths, impedance defaults or solver behavior.


## 6. Exact source limits verified against PR #2022

The following details narrow the open work and prevent this proposal from duplicating the separate SLD-16 blocker recorded in PR #2027.

### Connection evidence is currently a reference string, not a commissioning record
- `PhaseDomainConnection` is immutable and stores `connection_id`, typed `kind`, endpoint node IDs, complex `impedance_ohm`, `in_service` and optional `source_reference`.
- `source_reference` is validated only as a non-empty string. It does not itself carry a source type, owner, equipment/winding scope, evidence document identity, commissioning state, validity interval or revision binding.
- `PhaseDomainConductorNetwork` carries project ID, activation generation and topology revision at graph-snapshot level. Those fields do not qualify the individual connection's physical evidence or establish that its impedance is commissioned.
- Therefore a present source_reference must not be described as complete provenance or commissioning qualification.

### Persistence contract
- Connectivity schema 3 serializes phase-domain node and connection arrays. Connection impedance is stored as real/imaginary ohmic components; source_reference is stored as a scalar string/null.
- `PhaseDomainConnection.from_dict` requires the exact current field set. Connectivity schemas 1 and 2 reject phase-domain graph arrays; schema 3 reconstructs the typed graph and validates the complete Network.
- The serializer provides deterministic current-schema round-trip structure, but no schema-4 evidence object or migration policy exists for richer per-connection provenance. Do not retrofit new fields into schema 3 without an explicit version/migration decision.

### Lifecycle boundary
- Application exposes separate create/update/remove node and connection commands with immutable inverse snapshots and transaction rollback for individual operations.
- The source inspected here does not establish one composite command that atomically creates/removes a local-earth domain together with all dependent electrode/return/bond connections and updates every dependent read model. That coordinated lifecycle remains open; individual reversible graph commands are not proof of complete multi-object deletion/history behavior.

### Scope relationship to PR #2027
- PR #2027 is the SLD-16 consumer-side blocker: a PT/CVT primary terminal needs a typed earth-domain endpoint that can be selected, resolved and projected without masquerading as a Bus or equipment Terminal.
- This PR #2035 is the SLD-18 provider-side grounding contract: ownership/scope of local earth, typed physical connection semantics, impedance/evidence authority and lifecycle of earth/neutral return topology.
- These are related but not interchangeable. PR #2035 does not define the PT/CVT endpoint attachment or authorize phase-to-earth insertion; PR #2027 must consume only an approved SLD-18 physical contract. Keep the existing phase-to-earth rejection until both contracts and their cross-layer implementation are complete.


## 7. Reuse existing commissioning and migration patterns — without conflating their scope

### Existing evidence patterns
- `core/application/ct_commissioning.py` defines immutable `CTCommissioningEvidence`: project/equipment identity, test type, observed value and unit, acceptance criteria, test instrument and calibration reference, performed timestamp, operator, recorded/accepted/rejected disposition, reviewer and project revision. Its Application manager uses immutable record snapshots and stale-update protection; its command handler scopes writes to the active project activation and records transaction undo.
- `core/protection/instrument_commissioning.py` defines versioned `ProtectionInstrumentCommissioning` for CT/PT/CVT measurement bindings. Schema v1 remains `legacy-unqualified` and preserves its original payload without retrospective unit assignment; schema v2 requires canonical A/A for CT and V/V for PT/CVT, explicit polarity/phase/terminal identity and commissioning revision.
- These are useful design precedents for typed evidence, explicit identity, qualification status, revision binding and non-destructive legacy handling. They are not a substitute for an earth-connection evidence model: CT commissioning evidence qualifies a CT test; protection commissioning qualifies an instrument-to-channel binding. Neither asserts that an electrode, bond or earth-return path was installed, measured or accepted.
- The source inspected does not establish that the CT evidence manager's records are serialized as part of the canonical Network connectivity payload. Do not assume that adding a record type automatically makes it durable across project save/reopen.

### Connectivity migration constraints
- `ProjectMigrationService._migrate_network_connectivity` upgrades connectivity schema 1 and 2 by adding empty phase-domain node/connection arrays; schema 3 validates and preserves the arrays; the current serializer requires exact node/connection field sets.
- Adding typed connection-evidence fields or changing the shape of connection provenance is therefore a connectivity schema evolution, not a harmless optional-field edit. It requires a new connectivity schema version, explicit migration step, serializer/deserializer update, and preservation rules for pre-existing schema-3 records.
- Migration must not fabricate evidence IDs, commissioning status, installer/operator, calibration reference, measured impedance, earth-domain ownership or a terminal identity. Existing schema-3 `source_reference` values remain opaque legacy references until separately resolved and recommissioned; they must not be promoted to qualified evidence by migration.
- The exact migration must preserve old payload semantics and round-trip all existing impedance values. If evidence is absent, qualification remains unqualified and any solver consumer requiring commissioned evidence must fail closed.

### Recommended implementation sequence (pending owner approval)
1. Agree the canonical local-earth identity scope and the permitted physical endpoint matrix for each connection kind.
2. Define a typed, immutable earth-connection evidence record and ownership/reference policy. Reuse the CT/protection commissioning patterns for explicit identity, revision, review and legacy status, but do not reuse their domain types.
3. Define whether the evidence record is authoritative for measured/declared impedance or merely supports an independently authoritative configuration/connection value; specify agreement checks and evidence invalidation when endpoints, equipment, configuration or project revision changes.
4. Version connectivity schema and implement non-inferential migration before persisting the richer record.
5. Add one Application transaction boundary for local-earth domain plus dependent connection lifecycle, then update projections/read models and solver qualification gates.
6. Only after the shared provider contract is accepted should SLD-16 implement its PT/CVT consumer binding and revisit the existing fail-closed guard.

This sequence is a recommendation for owner review, not approval to create schema 4 or introduce a new production model in this tranche.
