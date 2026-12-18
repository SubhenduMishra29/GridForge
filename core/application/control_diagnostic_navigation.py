"""Project-scoped resolution of Control execution diagnostics to engineer targets."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True, slots=True)
class ControlDiagnosticNavigationResolution:
    """Immutable, project-bound result for a diagnostic navigation request."""

    status: str
    project_id: str
    activation_generation: int
    component_ids: tuple[str, ...] = ()
    matched_inputs: tuple[str, ...] = ()
    matched_sources: tuple[tuple[str, str, str, str], ...] = ()
    diagnostics: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.status not in {"resolved", "partial", "ambiguous", "unavailable"}:
            raise ValueError("Unsupported Control diagnostic navigation status.")
        if (
            not isinstance(self.project_id, str) or not self.project_id.strip()
            or isinstance(self.activation_generation, bool)
            or not isinstance(self.activation_generation, int)
            or self.activation_generation < 1
        ):
            raise ValueError("A valid project activation identity is required.")
        for name in ("component_ids", "matched_inputs", "diagnostics"):
            values = tuple(str(value).strip() for value in getattr(self, name))
            if any(not value for value in values):
                raise ValueError(f"{name} cannot contain empty values.")
            object.__setattr__(self, name, values)
        sources = tuple(tuple(str(part).strip() for part in item) for item in self.matched_sources)
        if any(len(item) != 4 or any(not part for part in item) for item in sources):
            raise ValueError("matched_sources must contain four-part source identities.")
        object.__setattr__(self, "matched_sources", sources)


def resolve_control_diagnostic_navigation(
    *,
    read_model: Any,
    signal_mapping: Any,
    project_id: str,
    activation_generation: int,
    control_id: str | None,
    component_id: str | None = None,
    interlock_id: str | None = None,
    input_names: Iterable[str] = (),
    source_identities: Iterable[tuple[str, str, str, str]] = (),
) -> ControlDiagnosticNavigationResolution:
    """Resolve only exact identities present in the active project's read model.

    Control IDs identify action decisions; component IDs identify ladder nodes.
    The resolver deliberately does not parse diagnostic prose or consult caches.
    """
    project_id = str(project_id).strip()
    if not project_id or isinstance(activation_generation, bool) or not isinstance(activation_generation, int) or activation_generation < 1:
        raise ValueError("A valid active project activation is required.")
    requested_inputs = tuple(dict.fromkeys(str(value).strip() for value in input_names if str(value).strip()))
    source_values = []
    for item in source_identities:
        identity = tuple(str(part).strip() for part in item)
        if len(identity) == 4 and all(identity):
            source_values.append(identity)
    requested_sources = tuple(dict.fromkeys(source_values))
    if not any((control_id, component_id, interlock_id, requested_inputs, requested_sources)):
        return ControlDiagnosticNavigationResolution(
            status="unavailable", project_id=project_id,
            activation_generation=activation_generation,
            diagnostics=("No structured diagnostic identity was supplied for navigation.",),
        )
    components = {
        str(item.component_id): item
        for item in getattr(read_model, "components", ())
        if str(getattr(item, "component_id", "")).strip()
    }
    if not components:
        return ControlDiagnosticNavigationResolution(
            status="unavailable", project_id=project_id,
            activation_generation=activation_generation,
            diagnostics=("The active project has no readable Control components.",),
        )

    bindings = tuple(getattr(signal_mapping, "bindings", ()) or ())
    candidates: set[str] = set()
    matched_inputs: set[str] = set()
    matched_sources: set[tuple[str, str, str, str]] = set()
    stale_destinations: set[str] = set()

    if component_id:
        requested_component = str(component_id).strip()
        if requested_component in components:
            candidates.add(requested_component)
        else:
            stale_destinations.add(requested_component)

    interlock_matches = tuple(
        item for item in getattr(read_model, "interlocks", ())
        if interlock_id and str(getattr(item, "interlock_id", "")) == str(interlock_id)
    )
    if interlock_id and not interlock_matches:
        stale_destinations.add(f"interlock:{interlock_id}")
    if interlock_matches and not requested_inputs and not requested_sources:
        for required_id in tuple(getattr(interlock_matches[0], "required_inputs", ()) or ()):
            required_id = str(required_id)
            if required_id in components:
                candidates.add(required_id)

    for binding in bindings:
        destination = getattr(binding, "destination", None)
        source = getattr(binding, "source", None)
        if destination is None or source is None:
            continue
        if control_id and str(getattr(destination, "control_id", "")) != str(control_id):
            continue
        input_name = str(getattr(destination, "input_name", ""))
        component_id = str(getattr(destination, "component_id", ""))
        if requested_inputs and input_name not in requested_inputs:
            continue
        identity = (
            str(getattr(source, "domain", "")),
            str(getattr(source, "element_type", "")),
            str(getattr(source, "object_id", "")),
            str(getattr(source, "signal", "")),
        )
        if requested_sources and identity not in requested_sources:
            continue
        matched_inputs.add(input_name)
        matched_sources.add(identity)
        if component_id in components:
            candidates.add(component_id)
        else:
            stale_destinations.add(component_id)

    # Without interlock input attribution, the action binding's source component
    # is a valid secondary target. Never use this fallback when an input was named.
    if not candidates and not requested_inputs and not requested_sources and control_id:
        for action in getattr(read_model, "action_bindings", ()):
            if str(getattr(action, "control_id", "")) != str(control_id):
                continue
            component_id = str(getattr(action, "source_component", ""))
            if component_id in components:
                candidates.add(component_id)

    if len(candidates) > 1:
        return ControlDiagnosticNavigationResolution(
            status="ambiguous", project_id=project_id,
            activation_generation=activation_generation,
            component_ids=tuple(sorted(candidates)),
            matched_inputs=tuple(sorted(matched_inputs)),
            matched_sources=tuple(sorted(matched_sources)),
            diagnostics=("The diagnostic resolves to multiple Control components; no selection was changed.",),
        )
    if len(candidates) == 1:
        component_id = next(iter(candidates))
        requested_source_match = not requested_sources or set(requested_sources).issubset(matched_sources)
        requested_input_match = not requested_inputs or set(requested_inputs).issubset(matched_inputs)
        requested_interlock_match = not interlock_id or bool(interlock_matches)
        status = (
            "resolved"
            if requested_source_match and requested_input_match and requested_interlock_match
            else "partial"
        )
        notes = []
        if status == "partial":
            notes.append("A Control component was identified, but not every requested component/interlock/input/source identity matched.")
        if interlock_id:
            notes.append(f"Interlock identity retained: {interlock_id}.")
        return ControlDiagnosticNavigationResolution(
            status=status, project_id=project_id,
            activation_generation=activation_generation,
            component_ids=(component_id,),
            matched_inputs=tuple(sorted(matched_inputs)),
            matched_sources=tuple(sorted(matched_sources)),
            diagnostics=tuple(notes),
        )

    details = ["No unique Control component could be resolved from the active project's exact mapping identities."]
    if stale_destinations:
        details.append("One or more mapped destination components are no longer present in the active Control program.")
    if requested_sources and not matched_sources:
        details.append("The supplied engineering source identity did not match an active project mapping.")
    if requested_inputs and not matched_inputs:
        details.append("The supplied interlock input name did not match an active project mapping.")
    if interlock_id:
        details.append(f"Interlock identity {interlock_id} is retained for diagnosis but has no unique component target.")
    return ControlDiagnosticNavigationResolution(
        status="unavailable", project_id=project_id,
        activation_generation=activation_generation,
        diagnostics=tuple(details),
    )


__all__ = [
    "ControlDiagnosticNavigationResolution",
    "resolve_control_diagnostic_navigation",
]
