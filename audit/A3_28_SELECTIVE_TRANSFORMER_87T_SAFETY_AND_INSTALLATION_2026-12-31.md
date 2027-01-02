# A3.28 Selective Transformer ANSI 87 Safety and Installation Provenance — 2026-12-31

## Integrated

- A3.28.1: the pure differential kernel and Application evaluation service reject transformer-protected schemes until an equipment-specific winding/CT association and vector-group/phase-compensation contract is available. Non-transformer differential evaluation is unchanged.
- A3.28.4: Core MeasurementSourceInstallation now has explicit integral, external, and legacy_unqualified modes. Old persisted mappings without the field restore as legacy_unqualified; no inference from installation location or naming is made.

## Selective exclusion

The A3.28.2/3 TransformerDifferentialWindingContract implementation from PR #2148 was not copied. The consolidated #2158 implementation supplies a newer typed transformer/CT association resolver, persisted association lifecycle and readiness projection; retaining both would create competing association authorities.

The #2148 core/protection/__init__.py export patch contained literal escaped-newline sequences in the import/export source and was excluded rather than copying a syntax-invalid module edit.

## Verification boundary

Source fetch-back and delimiter/string-balance scan only. No Python AST/py_compile, imports, tests, CI, startup, runtime, GUI or numerical checks. The fail-closed guard is a safety boundary, not an ANSI 87T implementation or operational acceptance.
