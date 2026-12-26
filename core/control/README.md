# Core Control

Headless control-domain state, signals, logic, interlocks, and control semantics. Control actions are exposed through Application workflows and remain distinct from UI graphics and presentation state. No Qt or canvas dependency belongs here.


## FBD scoped references and typed expressions

The headless FBD contract resolves identifiers by stable page/node identity using instance-local → page → program → global precedence. `core/control/fbd_expression.py` provides a restricted immutable numeric/BOOL AST compiler and evaluator. It rejects unsupported syntax, resolves references to stable variable IDs, and enforces explicit expression length, token, nesting and evaluation-node limits. Integer runtime values are checked against their declared IEC integer ranges. This is an authoring primitive only; persisted expression bindings, driven-variable dependency ordering/cycle diagnostics and canonical LogicEngine scan integration remain open.


## FBD persisted expression bindings

FBD document schema v2 adds stable expression bindings (`expression_id`, target variable ID, page ID, node ID and source expression). Construction and deserialization compile each binding through the restricted typed expression parser, resolve identifiers through stable lexical scope, and reject unknown references, duplicate expression IDs/targets, constant targets, conflicting function-block output drivers, cross-scope targets and target/result IEC type mismatches. Schema-v1 documents migrate in memory with an empty expression-binding collection. The document is already persisted inside the canonical `ControlConfiguration.fbd_document` member through `ControlConfiguration.to_dict/from_dict`; it is not duplicated as a second project-package root key. The existing Control lifecycle snapshot/command path therefore remains the persistence authority.


FBD expression bindings are edited through dedicated Application commands (`control.upsert_fbd_expression_binding` and `control.remove_fbd_expression_binding`). They share the existing FBD aggregate transaction/undo path. Page/node deletion removes expression bindings owned by the removed scope; variable deletion is rejected while an expression targets or references that variable. The document validation boundary compiles a deterministic expression dependency plan and rejects cycles with a stable variable-ID cycle path. The plan is not yet consumed by the LogicEngine scan; runtime execution and scan-atomic value publication remain separate work.


### FBD expression execution boundary

FBD expression bindings are evaluated before the canonical LogicEngine scan. The bounded expression planner resolves stable variable IDs, orders expression-driven inputs by dependency, and rejects dependency cycles. Expression targets must be bound to function-block input ports; expressions cannot read function-block output variables in the same scan because those outputs are produced only after LogicEngine evaluation. Explicit external values cannot override expression-driven inputs. Expression results are type-validated and enter the same FBD input-resolution path as authored initial/RETAIN values. RETAIN values are committed only after the complete Control evaluation has reached its commit point; failed expression or LogicEngine evaluation does not update the retained-value map.


## FBD expression scan phase

The canonical Control evaluation path now compiles a deterministic expression dependency plan, resolves each expression from the current effective external inputs plus valid RETAIN/initial values, and injects computed target values into the existing FBD input map before calling the single canonical LogicEngine scan. Expression targets must be bound to function-block input ports; expressions that read function-block output variables are rejected because those outputs do not exist until after the current scan. External attempts to override expression-driven targets are rejected. Computed values join the existing RETAIN candidate map and are committed only after the Control evaluation reaches its existing successful commit point. Same-scan expressions that depend on function-block outputs still require a graph-integrated/phased evaluation design.

 Numeric expressions may assign across IEC numeric types only; the computed result is revalidated against the target variable's exact range/type before it is admitted to the scan.
