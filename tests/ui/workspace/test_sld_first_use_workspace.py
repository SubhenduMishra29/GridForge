"""Regression coverage for the first-use SLD workspace composition."""

from ui.workspace.workspace_defaults import SLD_EDITOR_REGIONS


def test_sld_first_use_exposes_engineering_navigation_regions():
    regions = {region.region_id: region for region in SLD_EDITOR_REGIONS}

    assert regions["explorer"].visible is True
    assert regions["sidebar"].visible is True
    assert regions["diagnostics"].visible is True


def test_sld_first_use_keeps_tool_settings_contextual():
    regions = {region.region_id: region for region in SLD_EDITOR_REGIONS}

    assert regions["tool_settings"].visible is False
    assert regions["canvas"].visible is True
    assert regions["tool_shelf"].visible is True
    assert regions["status"].visible is True
