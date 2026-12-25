# Core Control

Headless control-domain state, signals, logic, interlocks, and control semantics. Control actions are exposed through Application workflows and remain distinct from UI graphics and presentation state. No Qt or canvas dependency belongs here.


## FBD scoped references and typed expressions

The headless FBD contract resolves identifiers by stable page/node identity using instance-local → page → program → global precedence. `core/control/fbd_expression.py` provides a restricted immutable numeric/BOOL AST compiler and evaluator. It rejects unsupported syntax, resolves references to stable variable IDs, and enforces explicit expression length, token, nesting and evaluation-node limits. Integer runtime values are checked against their declared IEC integer ranges. This is an authoring primitive only; persisted expression bindings, driven-variable dependency ordering/cycle diagnostics and canonical LogicEngine scan integration remain open.


## FBD persisted expression bindings

FBD document schema v2 adds stable expression bindings (`expression_id`, target variable ID, page ID, node ID and source expression). Construction and deserialization compile each binding through the restricted typed expression parser, resolve identifiers through stable lexical scope, and reject unknown references, duplicate expression IDs/targets, constant targets, conflicting function-block output drivers, cross-scope targets and target/result IEC type mismatches. Schema-v1 documents migrate in memory with an empty expression-binding collection. The document is already persisted inside the canonical `ControlConfiguration.fbd_document` member through `ControlConfiguration.to_dict/from_dict`; it is not duplicated as a second project-package root key. The existing Control lifecycle snapshot/command path therefore remains the persistence authority.
