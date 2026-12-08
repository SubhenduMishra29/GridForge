from ui.plugins.menu_plugin import MenuSubmenuSpec, default_menus


def test_sld_layers_is_exposed_in_view_panels_menu():
    view_menu = next(menu for menu in default_menus() if menu.menu_id == "view")
    panels_menu = next(
        item for item in view_menu.actions
        if isinstance(item, MenuSubmenuSpec) and item.menu_id == "view.panels"
    )

    assert any(
        getattr(item, "action_id", None) == "view.layers"
        and item.text == "SLD Layers"
        for item in panels_menu.items
    )



def test_edit_menu_exposes_separate_project_scoped_history_actions():
    edit_menu = next(menu for menu in default_menus() if menu.menu_id == "edit")
    action_ids = {
        getattr(item, "action_id", None)
        for item in edit_menu.actions
    }

    assert "edit.undo" in action_ids
    assert "edit.redo" in action_ids
    assert "edit.undo_project" in action_ids
    assert "edit.redo_project" in action_ids
