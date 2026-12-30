# WB-12 — Warehouse provider and domain audit (2026-12-30)

Canonical PR #2022 continuation branch was refreshed to include the WB-11 Library provider audit before this reconciliation.

## Findings

The native Warehouse menu currently contains three explanatory disabled entries: Warehouse inventory, Material requisitions, and Stock and issue transactions. Repository searches and targeted source inspection did not identify a Warehouse domain package, inventory/requisition/stock transaction Application service, corresponding read model, or registered UI action provider. The three entries therefore remain correctly unavailable; there is no grounded provider to wire into UIActionRouter.

Existing similarly named concepts are not Warehouse providers:

- Project equipment inventory is an engineering read-model projection, not a store/warehouse stock ledger.
- Physical conductor and instrumentation inventories are engineering-domain records with topology, wiring, commissioning and persistence semantics; they are not generic stock quantities.
- EquipmentRegistry is the engineering definition catalogue, not a stock catalogue or purchasing authority.
- TemperatureInstrumentService and InstrumentationWiringService own project-scoped engineering inventories and commands; they must not be repurposed for procurement or warehouse transactions.

## Adjacent architecture evidence

The existing engineering change / commissioning / handover architecture research document describes a procurement and receipt lifecycle: technical requisition, vendor bid evaluation, approved vendor documents, purchase order line items, vendor submittals/revisions, inspection/test certificates, shipping/receipt, material identification, storage/preservation and release to installation. It explicitly distinguishes a purchased product model from the installed asset and requires actual manufacturer/model/serial/nameplate and inspection evidence to be associated with installed-item identity. Discrepancies should create findings/change requests; receipt data must not silently overwrite design ratings.

This is architectural research, not evidence of an implemented Warehouse provider. It is also broader than the three current menu entries and should not be mistaken for a completed ERP/procurement subsystem.

## Required ownership and contracts

1. Define separate bounded contexts for procurement commitments (requisition, bid, PO and vendor documents), physical warehouse custody (location/bin, lot/serial, receipt, reservation, issue, transfer, return, adjustment and count), and engineering installed-asset identity/acceptance.
2. Use stable item/material identity and explicit units of measure, conversion rules, lot/serial and batch tracking, location, custody status, condition/preservation, source documents and immutable transaction lineage. Never infer engineering ratings from stock descriptions or vendor catalogues.
3. Distinguish generic consumables/spares from serialized engineered equipment and installation materials. Receipt of a product must not create or mutate an installed Core equipment object automatically.
4. Define authorization, segregation of duties, approval limits, traceable corrections/reversals, audit history and project/company/site scope before transaction actions become available.
5. Provide Application-owned commands, transactional persistence, event/read-model projections, concurrency/idempotency rules and lifecycle-safe project/site scope. Keep UI presentation and routing in UIActionRouter.
6. Define explicit handover from received serialized equipment to engineering asset/installed-item records, retaining manufacturer/model/serial/nameplate, inspection, discrepancy and commissioning evidence. Engineering design ratings remain authoritative until governed engineering change/review.
7. Add menu actions only when their provider and end-to-end contracts exist; do not expose a UI-local stock ledger or map engineering conductor/instrument inventories into warehouse quantities.

## Conclusion

No product-code change is justified in this batch. The Warehouse menu correctly communicates provider unavailability. The research architecture gives a useful future lifecycle direction but does not authorize implementation or enablement of inventory, requisition, or stock/issue actions. Preserve current disabled entries and existing engineering authorities.

## Verification boundary

Static repository search and source/document inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, database/persistence round-trip, authorization, transaction, stock valuation, or procurement acceptance checks were run.
