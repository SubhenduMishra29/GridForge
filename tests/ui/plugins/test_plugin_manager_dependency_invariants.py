from __future__ import annotations

import pytest

from ui.plugins.plugin_manager import PluginDefinition, PluginManager


class _Plugin:
    def __init__(self, *, fail_shutdown: bool = False) -> None:
        self.fail_shutdown = fail_shutdown
        self.shutdown_calls = 0

    def initialize(self, context):
        return None

    def shutdown(self):
        self.shutdown_calls += 1
        if self.fail_shutdown:
            raise RuntimeError("shutdown failed")


def _manager(definitions, enabled=None, *, failing=()):
    manager = PluginManager(definitions=definitions)
    enabled = enabled or {}
    failing = set(failing)
    for definition in definitions:
        manager.registry.register(
            definition.plugin_id,
            _Plugin(fail_shutdown=definition.plugin_id in failing),
            enabled=enabled.get(definition.plugin_id, True),
        )
    return manager


def test_enable_rejects_definition_disabled_target() -> None:
    manager = _manager(
        (PluginDefinition("base", enabled=False),),
        {"base": False},
    )

    with pytest.raises(RuntimeError, match="PluginDefinition"):
        manager.enable("base")

    assert not manager.registry.is_enabled("base")


def test_enable_rejects_definition_disabled_dependency() -> None:
    manager = _manager(
        (
            PluginDefinition("base", enabled=False),
            PluginDefinition("dependent", dependencies=("base",)),
        ),
        {"base": False, "dependent": False},
    )

    with pytest.raises(RuntimeError, match="definition-disabled dependency"):
        manager.enable("dependent")

    assert not manager.registry.is_enabled("dependent")


def test_enable_rejects_runtime_disabled_dependency() -> None:
    manager = _manager(
        (
            PluginDefinition("base"),
            PluginDefinition("dependent", dependencies=("base",)),
        ),
        {"base": False, "dependent": False},
    )

    with pytest.raises(RuntimeError, match="runtime-disabled dependency"):
        manager.enable("dependent")

    assert not manager.registry.is_enabled("dependent")


def test_enable_checks_dependencies_even_when_target_already_enabled() -> None:
    manager = _manager(
        (
            PluginDefinition("base"),
            PluginDefinition("dependent", dependencies=("base",)),
        ),
        {"base": False, "dependent": True},
    )

    with pytest.raises(RuntimeError, match="runtime-disabled dependency"):
        manager.enable("dependent")

    assert manager.registry.is_enabled("dependent")
    assert not manager.registry.is_enabled("base")


def test_disable_rejects_dependency_with_one_or_multiple_enabled_dependants() -> None:
    manager = _manager(
        (
            PluginDefinition("base"),
            PluginDefinition("middle", dependencies=("base",)),
            PluginDefinition("leaf", dependencies=("middle",)),
        )
    )

    with pytest.raises(RuntimeError, match="enabled dependants remain"):
        manager.disable("base")

    assert manager.registry.is_enabled("base")
    assert manager.registry.is_enabled("middle")
    assert manager.registry.is_enabled("leaf")


def test_disable_allows_dependency_when_dependants_are_runtime_disabled() -> None:
    manager = _manager(
        (
            PluginDefinition("base"),
            PluginDefinition("dependent", dependencies=("base",)),
        ),
        {"base": True, "dependent": False},
    )

    manager.disable("base")

    assert not manager.registry.is_enabled("base")
    assert not manager.registry.is_enabled("dependent")


def test_failed_dependant_shutdown_never_disables_dependency() -> None:
    manager = _manager(
        (
            PluginDefinition("base"),
            PluginDefinition("dependent", dependencies=("base",)),
        ),
        failing=("dependent",),
    )
    manager.registry.initialize("base", context=None)
    manager.registry.initialize("dependent", context=None)

    with pytest.raises(ExceptionGroup):
        manager.shutdown("base")

    assert manager.registry.is_initialized("base")
    assert manager.registry.is_enabled("base")
    assert manager.registry.is_initialized("dependent")
    assert manager.registry.is_enabled("dependent")
