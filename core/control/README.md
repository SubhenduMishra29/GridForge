# Core Control

Headless control-domain state, signals, logic, interlocks, and control semantics. Control actions are exposed through Application workflows and remain distinct from UI graphics and presentation state. No Qt or canvas dependency belongs here.


## FBD variable identifier scope

`FBDDocument.resolve_variable_reference(name, page_id, node_id)` provides deterministic, headless identifier lookup for future IEC expression authoring. Resolution follows instance-local → owning page → program → global precedence, compares identifiers case-insensitively, and requires stable page/node identity. This is intentionally only a name-resolution primitive: FBD nodes still expose variable-ID port bindings, not expression bindings, and no expression source is parsed or evaluated by this API. Expression grammar, type inference, driven-variable dependency ordering and cycle diagnostics remain separate work.
