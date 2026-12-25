from __future__ import annotations

from core.application.project_lifecycle import ProjectLifecycleService


def _callback(events: list[str], name: str):
    def activate(*_args):
        events.append(name)

        def rollback():
            events.append(f"undo:{name}")

        return rollback

    return activate


def test_detach_application_callbacks_preserves_other_callback_owners() -> None:
    events: list[str] = []
    base_owner = object()
    application_owner = object()
    replacement_owner = object()
    service = ProjectLifecycleService(
        network=object(),
        network_factory=object,
        activate_network=lambda _network: None,
        project_state_activator=_callback(events, "state:base"),
        presentation_activator=_callback(events, "presentation:base"),
    )

    service.compose_project_state_activator(
        _callback(events, "state:application"), owner=application_owner
    )
    service.compose_project_state_activator(
        _callback(events, "state:replacement"), owner=replacement_owner
    )
    service.configure_presentation_activator(
        _callback(events, "presentation:application"), owner=application_owner
    )
    service.configure_presentation_activator(
        _callback(events, "presentation:replacement"), owner=replacement_owner
    )
    service.configure_post_network_activator(
        _callback(events, "post:base")
    )
    service.configure_post_network_activator(
        _callback(events, "post:application"), owner=application_owner
    )
    service.configure_post_network_activator(
        _callback(events, "post:replacement"), owner=replacement_owner
    )

    assert service.detach_application_callbacks(application_owner) is True
    assert service.detach_application_callbacks(application_owner) is False

    args = (None, None, object(), 1)
    state_rollback = service._project_state_activator(*args)
    presentation_rollback = service._presentation_activator(None, None)
    post_rollback = service._post_network_activator(*args)

    assert events == [
        "state:replacement", "state:base",
        "presentation:replacement", "presentation:base",
        "post:replacement", "post:base",
    ]

    post_rollback()
    presentation_rollback()
    state_rollback()

    assert events[-6:] == [
        "undo:post:base", "undo:post:replacement",
        "undo:presentation:base", "undo:presentation:replacement",
        "undo:state:base", "undo:state:replacement",
    ]


def test_detaching_owner_without_registrations_is_a_noop() -> None:
    service = ProjectLifecycleService(
        network=object(),
        network_factory=object,
        activate_network=lambda _network: None,
    )

    assert service.detach_application_callbacks(object()) is False
