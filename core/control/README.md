# Core Control

Headless control-domain state, signals, logic, interlocks, and control semantics. Control actions are exposed through Application workflows and remain distinct from UI graphics and presentation state. No Qt or canvas dependency belongs here.


## FBD variable references and typed expressions

The headless FBD contract resolves identifiers by stable page and node identity,
using instance-local → page → program → global precedence. The bounded
`fbd_expression` authoring compiler parses numeric and BOOL literals,
identifiers, grouping, unary operators, arithmetic, comparisons and Boolean
operators into an immutable, source-positioned AST. Compilation resolves names
to stable variable IDs and checks operand compatibility; evaluation accepts
explicit values keyed by those IDs. It deliberately excludes calls, assignments,
member access, implicit truthiness and Python evaluation. This is an authoring
primitive only: it is not attached to FBDNode expression bindings or the
LogicEngine scan path. Dependency ordering, cycle diagnostics and complete IEC
type/promotion semantics remain open.
