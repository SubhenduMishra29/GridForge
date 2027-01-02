
## 2026-12-27 — #1937 / issue #836 continuation API integration

The unique worker-supervisor API from PR #1937 was selectively integrated as `core/plugin_sdk/isolated_container.py` and exported from `core/plugin_sdk/__init__.py`. The parent detaches and recursively freezes JSON-shaped plugin configuration before spawn; the child receives only bounded JSON-byte configuration and request messages. Startup/request deadlines reject non-finite values. A stale exited worker's process/pipe handles are disposed before restart, and a failed process start closes both pipe ends. The SDK README now states that this is opt-in and is not wired into the existing `EngineeringPluginHost` or UI `PluginManager`.

This remains **PARTIAL / NOT SECURITY ACCEPTED**. It is not a hostile-code sandbox; POSIX rlimits are best-effort, Windows Job Objects are absent, and network/filesystem/OS-identity restrictions require external enforcement. No worker telemetry is connected to canonical Application diagnostics. The remaining 300-file PR #1937 branch overlaps many newer #2022 files and was not merged wholesale. Issue #836 remains open pending OS-level containment, deployment ownership, security review and authorized acceptance.

**Verification:** source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, resource-limit, cross-platform or security checks were run.

# GridForge V2 — Plugin Security Traceability Register

**Issue:** #836 — Isolated Hot-Swappable Custom Plugin Containers  
**Implementation source:** `core/plugin_sdk/isolated_container.py`  
**Integration branch:** `balance/engineering-workbench-continuation-2026-12-25` / PR #2022  
**Disposition:** PARTIAL — explicit process supervisor integrated; not security accepted.

| Requirement | Source disposition | Remaining evidence/work |
|---|---|---|
| Separate worker process | Implemented with multiprocessing spawn and one owned worker per container | Cross-platform lifecycle acceptance |
| No live Application/Core/Qt/service objects across IPC | JSON-only config/request/result boundary | Review worker import side effects and deployment composition |
| Versioned, bounded IPC | UTF-8 JSON bytes, protocol version, request IDs, request/response byte ceilings; no pickle payloads | Fuzz/negative protocol tests |
| Startup and execution deadlines | Startup and request deadlines; timeout terminates worker | Stress, race and shutdown acceptance |
| Crash/error isolation | Structured worker error response; parent detects IPC exit | Canonical Application diagnostic projection |
| Stale process/pipe cleanup | Parent disposes stale process handles and pipes before restarting a dead worker | Cross-platform repeated crash/restart acceptance |
| Configuration immutability | JSON configuration detached and recursively frozen in parent; thawed only into worker payload | Test deep immutability and serialization boundaries |
| CPU/memory/open-file limits | Best-effort POSIX rlimits before plugin import | Windows Job Objects and enforceable OS-specific resource limits |
| Network isolation | Not implemented | External network namespace / egress-deny policy |
| Filesystem isolation / OS identity | Not implemented | Dedicated low-privilege identity, filesystem allowlist and handle policy |
| Hostile-code containment | Not provided; native code and same-user OS permissions remain reachable | External OS/container sandbox and security review |
| Engineering plugin compatibility | Worker API uses initialize(config)/handle(payload), not GridForgePlugin.initialize(HostPluginContext) | Reviewed adapter and result contract required |
| Lifecycle ownership | One explicit container owner; not automatically activated by EngineeringPluginHost or PluginManager | Integrate deployment/restart policy with canonical Application owner |
| Engineering mutation safety | Worker returns JSON data only | Per-plugin result schema and Application-side authorization/command adapter |

## Security decision

A separate Python process provides crash and timeout containment, but does
not constitute a complete sandbox for hostile Python code. The worker retains
the host user's filesystem/network permissions unless an external OS/container
policy constrains it. Do not enable arbitrary third-party plugins or represent
this API as production-safe untrusted-code execution. Production enablement
requires OS/container enforcement, deployment policy, security review and
explicit acceptance.

## Verification boundary

Source fetch-back only. No tests, imports, compilation, CI/workflows,
application startup, runtime, GUI, resource-limit, cross-platform or security
checks were run. Issue #836 remains open and partial.
