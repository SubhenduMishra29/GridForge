# GridForge V2 — Thermal Modelling Requirements Specification

**Status:** Frozen requirements baseline for implementation planning  
**Authority:** Additive V2 architecture amendment; subordinate to the frozen Core/Application/UI boundaries  
**Scope:** Critical equipment thermal modelling  
**First model:** Oil-immersed power transformer

## 1. Frozen decisions

| Decision | Requirement |
|---|---|
| Coverage | Critical equipment only; not every project asset by default |
| Initial equipment classes | Cable, overhead line, transformer, motor, busbar/bus duct and generator |
| First implementation priority | Transformer |
| Electrothermal coupling | Iterative two-way coupling where temperature materially changes electrical behaviour |
| Missing data policy | Engineering estimates permitted with explicit provenance, confidence and warnings |
| Model architecture | Common thermal contracts with equipment-specific physical models |
| Fidelity | Lumped and multi-node models first; distributed models only when justified |

The architecture supports all six equipment classes, while each project explicitly identifies which equipment instances are thermally critical. Criticality may consider rating, loading/duty, failure consequence, insulation limits, environment, plant-continuity importance and data availability. GridForge must not instantiate detailed thermal models for every asset automatically.

## 2. Engineering objectives

For configured critical equipment, calculate and expose:
- temperature under simulated or measured electrical loading;
- heating and cooling trajectories and rates;
- normal, overload and transient thermal behaviour;
- thermal limits, operating margin and permissible overload duration;
- temperature-dependent resistance and losses where physically applicable;
- alarm/trip threshold crossings and thermal history;
- ageing indicators only when a suitable equipment-specific model is implemented.

A calculated temperature, estimated parameter, equipment rating and protection threshold are distinct facts and must not be conflated.

## 3. Equipment scope and physical requirements

### 3.1 Transformer — first priority

Initial target: oil-immersed power transformers. Implement a physically meaningful lumped or multi-node model with, as applicable:
- ambient temperature;
- top-oil temperature;
- average winding temperature;
- winding hot-spot temperature;
- no-load/core loss and load-dependent winding loss;
- oil and winding thermal capacitances/time constants;
- cooling mode and cooling-stage availability;
- temperature-dependent winding resistance;
- equipment-specific temperature limits and overload response.

ONAN/ONAF and other cooling modes require corresponding model parameters and cooling-state inputs. Dry-type transformers are a separate model family and must not be treated as equivalent to oil-immersed units. Do not claim detailed oil-flow/CFD behaviour in the initial model. Ageing/loss-of-life calculations require a selected standard-based model and its complete required inputs.

### 3.2 Power cable

Support conductor temperature and, at appropriate fidelity, insulation/sheath/surrounding-medium thermal states. Inputs include conductor material/area, insulation and sheath properties, installation method, ambient or soil temperature, soil thermal resistivity where buried, spacing/grouping, current, losses and thermal limits. Parallel bundles require explicit current-sharing; neutral, PE, screen and armour currents must not be inferred from a balanced positive-sequence phase current.

### 3.3 Overhead line

Support conductor temperature using current-dependent losses, conductor properties/dimensions, ambient temperature, wind speed/direction, solar radiation, convection and radiation. Missing weather inputs may be estimated only with explicit provenance and confidence. Sag or clearance assessment is a separate capability requiring mechanical/conductor data; temperature alone does not prove clearance.

### 3.4 Motor

Initial states include stator winding and, where supported by data/model, rotor thermal state. Account for load-dependent copper losses, iron/mechanical losses as available, cooling arrangement, ambient temperature, speed/duty, starting and overload response. Do not equate nameplate rating with actual operating load or claim rotor thermal fidelity without appropriate parameters.

### 3.5 Busbar and bus duct

Support conductor and, separately, joint/contact thermal states where joint resistance is known or explicitly estimated. Inputs include material, geometry/cross-section, current, ambient, enclosure/ventilation, installation and thermal limits. Do not assume a joint has the same temperature as the main bar.

### 3.6 Generator

Support stator and, where justified, rotor thermal states, with copper/core losses, loading and power factor, cooling medium/configuration, ambient conditions and equipment-specific limits. Air-, hydrogen- and water-cooled configurations require distinct parameterization; a generic model must not imply equivalent fidelity across them.

## 4. Common framework and model fidelity

The common thermal framework owns model identity, equipment association, parameter metadata, initial conditions, environmental inputs, loss/operating inputs, integration coordination, limits, validity/readiness, provenance, sample-aligned result contracts and persistence integration. Equipment-specific Core models own physical equations and state definitions.

**Level 1 — lumped:** one or a small number of physically justified thermal states. A representative balance is
`C_th dT/dt = P_loss - Q_cooling`.

**Level 2 — multi-node:** distinct physical nodes connected by thermal resistances:
`C_i dT_i/dt = P_i - Σ_j (T_i - T_j)/R_ij`.

**Level 3 — distributed:** spatially resolved heat transfer, e.g.
`ρ c_p ∂T/∂t = ∇·(k∇T) + q'''`.
Use only where geometry, materials, boundary conditions and validation justify it. A lumped model must never display fabricated spatial gradients. The existing distributed conductor work is an optional model foundation, not the universal thermal architecture.

## 5. Iterative electrothermal coupling

Support iterative two-way coupling where temperature materially changes electrical parameters or losses:
1. obtain the electrical operating point/sample;
2. calculate equipment losses;
3. advance the thermal states using losses and environmental conditions;
4. update temperature-dependent electrical parameters (e.g. conductor/winding resistance);
5. recalculate the electrical solution and losses;
6. iterate to defined convergence or report non-convergence;
7. publish only a correctly labelled accepted/converged state.

Coupling is equipment/model-specific; do not force feedback where it has no meaningful physical effect. Define iteration limits, tolerances, time-step constraints, relaxation where needed, physical bounds and last-valid-state behaviour. Non-converged results must never be represented as converged. Thermal state must remain continuous across switching events unless the physical model explicitly defines a discontinuity.

## 6. Inputs, estimates and model readiness

Every parameter records value, unit, equipment/model association, source category, source reference or calculation basis, assumptions, confidence, revision and responsible input process/user where available.

Source categories:
- manufacturer-confirmed;
- standard-derived;
- calculated from known project data;
- engineering estimate;
- unknown.

Confidence (low/medium/high) is separate from source category. An estimate is never relabelled as manufacturer-confirmed. Missing values are not silently replaced with undocumented defaults. Unknown critical parameters trigger a readiness warning and may prevent execution when the physics would otherwise be meaningless. The model identifies which outputs depend on estimated inputs and retains the exact parameter revision used for each result.

Readiness states: **not configured**, **incomplete**, **ready with estimates**, **ready with verified data**, **invalid configuration**.

## 7. Operating conditions and distinct study types

Thermal models consume actual sample-aligned electrical conditions available from the solver: current, voltage, active/reactive power, frequency, power factor, harmonics where supported, equipment/switching state, load history, ambient conditions, cooling state and initial thermal state.

Keep these study types distinct:
- steady-state thermal rating;
- transient thermal simulation;
- short-circuit thermal withstand;
- cyclic/emergency overload capability;
- thermal protection coordination;
- thermal ageing/insulation-life assessment.

Support for one does not imply support for the others.

## 8. Limits, alarms and protection semantics

Support equipment-specific normal limits, warning/alarm/trip thresholds, overload duration and thermal margin. Limits must be tied to the equipment configuration and valid source/basis. A thermal alarm is not itself a protection operation. Actual protection action must pass through the existing ProtectionDecision → Application authorization/command → device state/feedback pathway. Ageing is enabled only with a validated equipment-specific model.

## 9. SLD and Engineering Station projection

Application read models expose typed equipment/node thermal signals, temperature and unit, limits, margin, alarm state, validity, convergence, provenance and confidence. SLD presents equipment-level status for lumped models. Segment/spatial overlays are permitted only for distributed results with a canonical physical-to-SLD mapping. No channel-name parsing, assumed identity equivalence, artificial interpolation or gradient is allowed. Missing, invalid or unconverged data must be visibly distinct from normal.

## 10. Persistence and result contracts

Persist model type/version, equipment association, parameters, initial conditions, environmental configuration, provenance/confidence, limits, readiness and relevant physical-to-SLD mapping. Persist results with sample timestamp/index, equipment and thermal-node identity, value/unit, source electrical sample identity, model/parameter revision, validity/convergence and provenance. Thermal values remain sample-aligned with electrical results. Project save/close/reopen must preserve configuration; result archives preserve their project/study/source revision and activation provenance. Application exposes typed read models, not mutable Core state or display-label-derived identities.

## 11. Layer ownership

**Core:** equipment-specific physical thermal models, parameter/state definitions, equations, thermal limits, model validity and immutable result structures. Core remains headless and imports no Qt, QGraphics, SLD or UI types.

**Application:** configuration commands, lifecycle, orchestration, iterative coupling, simulation integration, persistence coordination, events and typed read models.

**UI/SLD:** configuration/inspection, provenance and readiness display, trends, alarms and supported spatial projection. SLD is a projection/authoring surface, never the thermal or electrical authority.

## 12. Reference basis

Use applicable editions and scopes of IEC 60076 (including IEC 60076-7 for transformer loading/thermal behaviour), IEEE C57.91 (mineral-oil-immersed transformer loading), IEC 60287 and IEC 60853 (cable rating), IEEE 738 (overhead conductor current-temperature), IEC 60034 (rotating machines), and applicable switchgear/busbar/generator standards. Record selected edition, model applicability and clauses in each equipment model. Standards do not replace equipment-specific inputs or validation.

## 13. Explicit initial-release exclusions

No universal 3D CFD/finite-element simulation; no detailed oil-flow model; no universal spatial gradients; no automatic manufacturer-data discovery; no claim of OEM-equivalent accuracy from estimates; no full ageing model for every asset; no detailed rotor/loop/arc-flash thermal behaviour without separate physical requirements and data; no automatic protection operation from a thermal alarm.

## 14. Implementation sequence

0. Common contracts, metadata, readiness, result/persistence and coupling design.
1. Oil-immersed transformer model and Application integration.
2. Cable and overhead-line models.
3. Motor and busbar/joint models.
4. Generator model.
5. Engineering Station/SLD trends, alarms and overlays with canonical mapping.
6. Advanced overload, protection coordination, ageing and justified distributed models.

## 15. Engineering acceptance and claims

For each equipment model document equations, assumptions, units, valid range, initial conditions and reference cases. Review dimensional consistency, energy balance, steady-state and transient heating/cooling, load/ambient response, limits, sensitivity to estimated inputs, coupling convergence, persistence and projection. Compare against manufacturer data, published reference cases or applicable standards where available. Distinguish source implementation, static inspection, runtime verification, numerical validation and commissioned/production-enabled status. A calculated temperature alone is not proof of an engineering-validated model.

## 16. Freeze conditions

These decisions are the V2 thermal requirements baseline. Do not:
1. use the existing distributed conductor implementation as the universal architecture;
2. reuse one physical equation for all equipment classes;
3. treat estimates as verified data;
4. claim gradients from lumped models;
5. equate thermal alarms with protection operations;
6. claim convergence for failed iterations;
7. run with physically essential unknown parameters;
8. declare the overall thermal programme complete because one equipment model exists.

Changes to coverage, initial equipment classes, transformer-first priority, iterative coupling, estimation policy or model fidelity require an explicit specification revision and reconciliation with the V2 architecture.
