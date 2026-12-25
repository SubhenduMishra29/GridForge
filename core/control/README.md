# Core Control

Headless control-domain state, signals, logic, interlocks, and control semantics. Control actions are exposed through Application workflows and remain distinct from UI graphics and presentation state. No Qt or canvas dependency belongs here.


## FBD scoped references and typed expressions

The headless FBD contract resolves identifiers by stable page/node identity using instance-local → page → program → global precedence. `core/control/fbd_expression.py` provides a restricted immutable numeric/BOOL AST compiler and evaluator. It rejects unsupported syntax, resolves references to stable variable IDs, and enforces explicit expression length, token, nesting and evaluation-node limits. Integer runtime values are checked against their declared IEC integer ranges. This is an authoring primitive only; persisted expression bindings, driven-variable dependency ordering/cycle diagnostics and canonical LogicEngine scan integration remain open.
