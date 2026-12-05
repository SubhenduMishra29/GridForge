# ============================================================
# GridForge V2 — Default Panels
# Author: Subhendu Mishra
# ============================================================

from __future__ import annotations

from collections.abc import Callable, Mapping
from uuid import uuid4
import logging
from typing import Any

from core.application.errors import ExecutionError
from core.application.control_signal_mapping import (
    ControlSignalBinding, ControlSignalDestination, ControlSignalMapping, ControlSignalSource,
)
from core.model.instrument_wiring import (
    CarrierKind, CableAssembly, CableCore, PanelWire, PhysicalConnectionHop,
    SignalCarrierBinding, SignalDefinition, SignalKind,
    SignalEndpointBinding, SignalEndpointKind, SignalEndpointReference,
    TerminalBlock, TerminalPoint, WiringConductorRole, WiringTerminalReference,
)

from ui.projection.projection_state import EngineeringParameterState, ProjectionState
from ui.creation.creation_context import CreationContext, CreationDraft

from ui.core.qt import (
    QCheckBox, QComboBox, QDoubleSpinBox, QDoubleValidator, QIntValidator, QFormLayout, QLabel, QLineEdit, Signal,
    QListWidget, QListWidgetItem, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QHBoxLayout, QScrollArea, QWidget, QSize, Qt, QDrag, QMimeData,
    QTableWidget, QTableWidgetItem,
)
from ui.plugins.panels_plugin import PanelSpec
from ui.equipment.symbol.palette_symbol_adapter import PaletteSymbolAdapter
from ui.equipment.symbol.symbol_factory import SymbolFactory
from ui.equipment.terminal_contract import reconcile_terminal_contract
from ui.sld.sld_equipment_identity import equipment_type_for_semantic
from ui.sld.sld_vocabulary import semantic_type
from .element_list_panel import ElementListPanelWidget
from .messages_panel import MessagesPanelWidget
from .properties_panel import PropertiesPanel
from .engineering_parameter_editor import EngineeringParameterEditor
from .transformer_configuration_editor import TransformerConfigurationEditor
from .ct_secondary_channel_editor import CTSecondaryChannelEditor
from .ct_secondary_circuit_panel import CTSecondaryCircuitPanel
from .voltage_transformer_secondary_circuit_panel import VoltageTransformerSecondaryCircuitPanel
from .instrumentation_wiring_schedule_export_panel import InstrumentationWiringScheduleExportPanel
from .study_cases_panel import StudyCasesPanelWidget


class ProjectPanelWidget(QWidget):
    """Presentation surface for the Application project hierarchy projection."""

    _SYSTEM_GROUPS = (
        "Buses", "Equipment", "Lines", "Transformers", "Loads",
        "Generators", "Shunts", "Measurements", "Protection", "Scenarios",
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("GridForgePanel_project")
        self._hierarchy: Any | None = None
        self._selection_manager: Any | None = None
        self._updating_selection = False
        self._tree = QTreeWidget(self)
        self._tree.setHeaderHidden(True)
        self._tree.setObjectName("ProjectHierarchyTree")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(self._tree)
        self._tree.itemSelectionChanged.connect(self._on_tree_selection)

    def bind_selection_manager(self, selection_manager: Any) -> None:
        if selection_manager is None or not callable(getattr(selection_manager, "select_single", None)):
            raise TypeError("selection_manager must provide select_single().")
        self._selection_manager = selection_manager
        selection_manager.selection_changed.connect(self._on_canonical_selection)

    @property
    def hierarchy(self) -> Any | None:
        return self._hierarchy

    def set_hierarchy(self, hierarchy: Any | None) -> None:
        self._hierarchy = hierarchy
        self._render_hierarchy()

    def clear_hierarchy(self) -> None:
        self._hierarchy = None
        self._tree.clear()

    def _on_tree_selection(self) -> None:
        if self._updating_selection or self._selection_manager is None:
            return
        items = self._tree.selectedItems()
        if not items:
            return
        object_id = items[0].data(0, 32)
        if object_id:
            self._selection_manager.select_single(str(object_id))

    def _on_canonical_selection(self, ids: object) -> None:
        selected = {str(value) for value in (ids or ())}
        self._updating_selection = True
        try:
            self._tree.clearSelection()
            if not selected:
                return
            iterator = self._tree.findItems("", Qt.MatchFlag.MatchContains | Qt.MatchFlag.MatchRecursive, 0)
            for item in iterator:
                if str(item.data(0, 32) or "") in selected:
                    item.setSelected(True)
                    self._tree.scrollToItem(item)
                    break
        finally:
            self._updating_selection = False

    def _render_hierarchy(self) -> None:
        self._tree.clear()
        if not isinstance(self._hierarchy, dict):
            return
        project = self._hierarchy.get("project") or {}
        root = QTreeWidgetItem([str(project.get("name") or "Project")])
        root.setData(0, 32, str(project.get("id") or ""))
        self._tree.addTopLevelItem(root)

        network = QTreeWidgetItem(["Network Elements"])
        root.addChild(network)
        grouped: dict[str, list[dict[str, Any]]] = {}
        for element in self._hierarchy.get("network_elements") or ():
            grouped.setdefault(str(element.get("type") or "Other"), []).append(element)
        for element_type, elements in sorted(grouped.items()):
            group = QTreeWidgetItem([element_type.title()])
            network.addChild(group)
            for element in elements:
                item = QTreeWidgetItem([str(element.get("name") or element.get("id"))])
                item.setData(0, 32, str(element.get("id") or ""))
                group.addChild(item)

        documents_node = QTreeWidgetItem(["Documents"])
        root.addChild(documents_node)
        for document in project.get("documents") or ():
            if isinstance(document, dict):
                documents_node.addChild(QTreeWidgetItem([
                    str(document.get("name") or document.get("type") or "Document")
                ]))

        studies = QTreeWidgetItem(["Study Cases"])
        root.addChild(studies)
        workspace_id = self._hierarchy.get("workspace_id")
        if workspace_id:
            studies.addChild(QTreeWidgetItem([f"Workspace: {workspace_id}"]))

        root.setExpanded(True)
        network.setExpanded(True)
        for group in (network.child(i) for i in range(network.childCount())):
            group.setExpanded(True)
        documents_node.setExpanded(True)
        studies.setExpanded(True)


class EquipmentPaletteListWidget(QListWidget):
    """Equipment palette drag source carrying only a stable catalogue type."""

    MIME_TYPE = "application/x-gridforge-equipment-type"

    def startDrag(self, supported_actions: Any) -> None:
        item = self.currentItem()
        equipment_type = None if item is None else item.data(32)
        if not isinstance(equipment_type, str) or not equipment_type.strip():
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(self.MIME_TYPE, equipment_type.encode("utf-8"))
        drag.setMimeData(mime)
        drag.exec(Qt.DropAction.CopyAction)


class EquipmentPanelWidget(QWidget):
    """Canonical Equipment Browser backed by the project-independent catalogue."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("GridForgePanel_equipment")
        self._equipment_registry: Any | None = None
        self._tool_manager: Any | None = None
        self._definitions: tuple[Any, ...] = ()
        self._visible_definitions: tuple[Any, ...] = ()
        self._selected_equipment_type: str | None = None
        self._active_tool_id: str | None = None
        self._properties_panel: Any | None = None
        self._symbol_registry: Any | None = None
        self._palette_symbol_adapter: PaletteSymbolAdapter | None = None

        self._search = QLineEdit(self)
        self._search.setPlaceholderText("Search components…")
        self._search.setObjectName("EquipmentSearch")
        self._category_filter = QComboBox(self)
        self._category_filter.setObjectName("EquipmentCategoryFilter")
        self._category_filter.addItem("All categories", "")
        self._category_filter.setToolTip("Limit the equipment library to one catalogue category.")
        self._list = EquipmentPaletteListWidget(self)
        self._list.setDragEnabled(True)
        self._list.setViewMode(QListWidget.ViewMode.IconMode)
        self._list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._list.setMovement(QListWidget.Movement.Static)
        self._list.setIconSize(QSize(72, 52))
        self._list.setObjectName("EquipmentPalette")
        self._list.setGridSize(QSize(112, 88))
        self._list.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(QLabel("Equipment Library", self))
        layout.addWidget(self._search)
        layout.addWidget(self._category_filter)
        layout.addWidget(self._list, 1)
        self._search.textChanged.connect(self._filter_equipment)
        self._category_filter.currentIndexChanged.connect(self._filter_equipment)
        self._list.itemClicked.connect(self._on_item_clicked)

    @property
    def equipment_registry(self) -> Any | None:
        return self._equipment_registry

    @property
    def equipment_definitions(self) -> tuple[Any, ...]:
        return self._definitions

    @property
    def selected_equipment_type(self) -> str | None:
        return self._selected_equipment_type

    @property
    def active_tool_id(self) -> str | None:
        return self._active_tool_id

    def bind_equipment_runtime(self, equipment_registry: Any, tool_manager: Any, properties_panel: Any | None = None, symbol_registry: Any | None = None) -> None:
        """Receive the canonical catalogue and live ToolManager from composition."""
        if equipment_registry is None or not callable(getattr(equipment_registry, "catalogue", None)):
            raise TypeError("equipment_registry must provide catalogue().")
        if tool_manager is None or not callable(getattr(tool_manager, "activate", None)):
            raise TypeError("tool_manager must provide activate().")
        if symbol_registry is None:
            raise TypeError("symbol_registry must be the canonical SymbolRegistry.")
        self._symbol_registry = symbol_registry
        self._palette_symbol_adapter = PaletteSymbolAdapter(symbol_registry)
        self._equipment_registry = equipment_registry
        self._tool_manager = tool_manager
        self._properties_panel = properties_panel
        self._definitions = tuple(equipment_registry.catalogue())
        previous_category = self._category_filter.currentData()
        categories = tuple(sorted({str(item.category) for item in self._definitions if str(item.category).strip()}, key=str.casefold))
        self._category_filter.blockSignals(True)
        self._category_filter.clear()
        self._category_filter.addItem("All categories", "")
        for category in categories:
            self._category_filter.addItem(category, category)
        restored_index = self._category_filter.findData(previous_category)
        self._category_filter.setCurrentIndex(restored_index if restored_index >= 0 else 0)
        self._category_filter.blockSignals(False)
        self._rebuild_equipment_list()

    def _rebuild_equipment_list(self) -> None:
        query = self._search.text().strip().casefold()
        category_filter = str(self._category_filter.currentData() or "")
        self._visible_definitions = tuple(
            definition for definition in self._definitions
            if (not category_filter or str(definition.category) == category_filter)
            and (
                not query
                or query in str(definition.display_name).casefold()
                or query in str(definition.category).casefold()
                or query in str(definition.equipment_type).casefold()
                or query in str(definition.tool_id).casefold()
            )
        )
        self._list.clear()
        for definition in self._visible_definitions:
            self._list.addItem(definition.display_name)
            item = self._list.item(self._list.count() - 1)
            if self._palette_symbol_adapter is None:
                raise RuntimeError("Equipment palette symbol adapter is not configured.")
            item.setIcon(self._palette_symbol_adapter.icon_for(definition.symbol_id))
            item.setToolTip(
                f"{definition.display_name}\\n"
                f"Category: {definition.category}\\n"
                f"Equipment type: {definition.equipment_type}\\n"
                f"Tool: {definition.tool_id}\\n"
                f"Symbol: {definition.symbol_id}"
            )
            item.setData(32, definition.equipment_type)

    def _filter_equipment(self, _value: Any = None) -> None:
        if self._equipment_registry is not None:
            self._rebuild_equipment_list()

    def select_equipment_type(self, equipment_type: str | None) -> None:
        if equipment_type is None:
            self._selected_equipment_type = None
            return
        for definition in self._definitions:
            if definition.equipment_type == equipment_type:
                self._selected_equipment_type = equipment_type
                return
        raise KeyError(f"Unknown catalogue equipment type: {equipment_type!r}")

    def activate_selected_equipment(self) -> Any:
        if self._selected_equipment_type is None:
            raise RuntimeError("No equipment type is selected.")
        return self.activate_equipment(self._selected_equipment_type)

    def activate_equipment(self, equipment_type: str) -> Any:
        if self._tool_manager is None:
            raise RuntimeError("Equipment Browser has not been composed with ToolManager.")
        if self._equipment_registry is None:
            raise RuntimeError("Equipment Browser has no EquipmentRegistry.")
        definition = self._equipment_registry.require(equipment_type)
        self._selected_equipment_type = definition.equipment_type
        tool_id = definition.tool_id

        # Palette selection is an explicit user request to change equipment.
        # If another creation session is active, cancel that transient session
        # through ToolManager before requesting the new tool.  ToolManager
        # intentionally rejects implicit destruction of an active draft.
        active_tool_id = self._tool_manager.active_tool_id
        explicit_creation_switch = (
            active_tool_id is not None
            and active_tool_id != tool_id
        )

        tool = self._tool_manager.activate(
            tool_id,
            cancel_active_creation=explicit_creation_switch,
        )
        self._active_tool_id = self._tool_manager.active_tool_id
        if self._properties_panel is not None:
            setter = getattr(self._properties_panel, "set_creation_draft", None)
            if callable(setter):
                setter(self._tool_manager.creation_context.draft)
        return tool

    def configure_active_tool(self, **parameters: Any) -> None:
        """Compatibility adapter into the canonical CreationDraft."""
        if self._tool_manager is None:
            raise RuntimeError("Equipment Browser has not been composed with ToolManager.")
        if not parameters:
            raise ValueError("Creation parameters must not be empty.")
        self._tool_manager.creation_context.update_many(parameters)
        if self._properties_panel is not None:
            setter = getattr(self._properties_panel, "set_creation_draft", None)
            if callable(setter):
                setter(self._tool_manager.creation_context.draft)

    def _on_item_clicked(self, item: Any) -> None:
        equipment_type = item.data(32)
        if not equipment_type:
            return
        self.activate_equipment(str(equipment_type))


class PropertiesPanelWidget(QWidget):
    """Qt realization of the canonical PropertiesPanel projection."""

    _commit_future_completed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("GridForgePanel_properties")
        self.logical_panel = PropertiesPanel()
        self.logical_panel.on_create()
        self._engineering_editor: EngineeringParameterEditor | None = None
        self._transformer_configuration_editor = TransformerConfigurationEditor(self)
        self._ct_secondary_channel_editor = CTSecondaryChannelEditor(self)
        self._ct_secondary_circuit_panel = CTSecondaryCircuitPanel(self)
        self._voltage_transformer_secondary_circuit_panel = VoltageTransformerSecondaryCircuitPanel(self)
        self._instrumentation_schedule_export_panel = InstrumentationWiringScheduleExportPanel(self)
        self._application: Any | None = None
        self._parameter_controls: dict[str, QWidget] = {}
        self._parameter_states: dict[str, EngineeringParameterState] = {}
        self._apply_button: QPushButton | None = None
        self._validation_label: QLabel | None = None
        self._form_layout: QFormLayout | None = None
        self._creation_context: CreationContext | None = None
        self._creation_mode = False
        self._creation_controller: Any | None = None
        self._apply_changes_connected = True
        self._place_draft_connected = False
        self._commit_network_button: QPushButton | None = None
        self._single_target_container: QWidget | None = None
        self._batch_table: QTableWidget | None = None
        self._batch_status_label: QLabel | None = None
        self._batch_targets: tuple[ProjectionState, ...] = ()
        self._batch_parameters: tuple[EngineeringParameterState, ...] = ()
        self._batch_apply_button: QPushButton | None = None
        self._commit_future_completed.connect(self._on_commit_future_completed)
        self._build_controls()

    def _build_controls(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)
        self._scroll_area = QScrollArea(self)
        self._scroll_area.setObjectName("PropertiesInspectorScrollArea")
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll_area.setFocusPolicy(Qt.NoFocus)
        self._single_target_container = QWidget()
        self._single_target_container.setObjectName("PropertiesInspectorScrollContent")
        single_layout = QVBoxLayout(self._single_target_container)
        single_layout.setContentsMargins(6, 6, 6, 6)
        single_layout.setSpacing(8)
        self._scroll_area.setWidget(self._single_target_container)
        root.addWidget(self._scroll_area, 1)
        self._form_layout = QFormLayout()
        single_layout.addLayout(self._form_layout)
        single_layout.addWidget(self._transformer_configuration_editor)
        single_layout.addWidget(self._ct_secondary_channel_editor)
        single_layout.addWidget(self._ct_secondary_circuit_panel)
        single_layout.addWidget(self._voltage_transformer_secondary_circuit_panel)
        single_layout.addWidget(self._instrumentation_schedule_export_panel)
        self._annotation_layout = QFormLayout()
        single_layout.addWidget(QLabel("SLD Data Annotations", self))
        single_layout.addLayout(self._annotation_layout)
        self._symbol_review_layout = QFormLayout()
        single_layout.addWidget(QLabel("Symbol Standard / Variant Review", self))
        single_layout.addLayout(self._symbol_review_layout)
        self._symbol_registry: Any | None = None
        self._symbol_equipment_registry: Any | None = None
        self._symbol_variant_combo: QComboBox | None = None
        self._symbol_variant_detail: QLabel | None = None
        self._symbol_variant_details: dict[str, str] = {}
        self._sld_controller: Any | None = None
        self._sld_selection_manager: Any | None = None
        self._instrumentation_wiring_navigator: Any | None = None
        self._sld_selection_ids: tuple[str, ...] = ()
        self._sld_annotations_cleared = False
        footer = QWidget(self)
        footer.setObjectName("PropertiesInspectorActionFooter")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(6, 4, 6, 6)
        footer_layout.setSpacing(4)
        self._validation_label = QLabel("Select an element to inspect.", footer)
        self._validation_label.setObjectName("PropertiesInspectorStatus")
        self._validation_label.setProperty("role", "validationInfo")
        self._validation_label.setWordWrap(True)
        footer_layout.addWidget(self._validation_label)
        self._commit_diagnostics = QListWidget(footer)
        self._commit_diagnostics.setObjectName("CommitNetworkDiagnostics")
        self._commit_diagnostics.setMaximumHeight(132)
        self._commit_diagnostics.setToolTip(
            "Select a commit diagnostic to navigate to its draft equipment terminal."
        )
        self._commit_diagnostics.itemClicked.connect(self._navigate_commit_diagnostic)
        self._commit_diagnostics.hide()
        footer_layout.addWidget(self._commit_diagnostics)
        action_row = QHBoxLayout()
        self._apply_button = QPushButton("Apply / Commit", footer)
        self._apply_button.setObjectName("PropertiesInspectorApplyCommit")
        self._apply_button.setProperty("role", "primaryAction")
        self._apply_button.setEnabled(False)
        self._apply_button.clicked.connect(self._apply_changes)
        action_row.addWidget(self._apply_button, 1)
        self._commit_network_button = QPushButton("Commit Network", footer)
        self._commit_network_button.setObjectName("PropertiesInspectorCommitNetwork")
        self._commit_network_button.setProperty("role", "commitNetworkAction")
        self._commit_network_button.setEnabled(False)
        self._commit_network_button.clicked.connect(self._commit_network)
        action_row.addWidget(self._commit_network_button, 1)
        footer_layout.addLayout(action_row)
        self._action_footer = footer
        root.addWidget(footer, 0)
        self._refresh_inspector_tab_order()
        self._batch_status_label = QLabel("Select compatible equipment to edit parameters in a table.", self)
        self._batch_status_label.setWordWrap(True)
        self._batch_status_label.setProperty("role", "validationInfo")
        root.addWidget(self._batch_status_label)
        self._batch_table = QTableWidget(self)
        self._batch_table.setObjectName("EngineeringBatchEditor")
        self._batch_table.setAlternatingRowColors(True)
        root.addWidget(self._batch_table)
        self._batch_apply_button = QPushButton("Apply Batch", self)
        self._batch_apply_button.setProperty("role", "primaryAction")
        self._batch_apply_button.clicked.connect(self._apply_batch_changes)
        root.addWidget(self._batch_apply_button)
        self._batch_status_label.hide()
        self._batch_table.hide()
        self._batch_apply_button.hide()

    def _refresh_inspector_tab_order(self) -> None:
        """Keep focus traversal aligned with scroll content and persistent footer."""
        ordered: list[QWidget] = []

        def collect(layout: Any) -> None:
            if layout is None:
                return
            for index in range(layout.count()):
                item = layout.itemAt(index)
                nested = item.layout()
                if nested is not None:
                    collect(nested)
                    continue
                widget = item.widget()
                if widget is None:
                    continue
                child_layout = widget.layout()
                if child_layout is not None:
                    collect(child_layout)
                elif widget.focusPolicy() != Qt.NoFocus:
                    ordered.append(widget)

        collect(self._single_target_container.layout())
        collect(self._action_footer.layout())
        for previous, current in zip(ordered, ordered[1:]):
            QWidget.setTabOrder(previous, current)

    def bind_configuration_runtime(self, application: Any, creation_context: CreationContext | None = None, controller: Any | None = None) -> None:
        self._application = application
        self._engineering_editor = EngineeringParameterEditor(application)
        self._transformer_configuration_editor.bind_application(application)
        self._ct_secondary_channel_editor.bind_application(application)
        self._ct_secondary_channel_editor.set_target(self.logical_panel.target)
        self._ct_secondary_circuit_panel.bind_application(application)
        self._ct_secondary_circuit_panel.set_target(self.logical_panel.target)
        self._voltage_transformer_secondary_circuit_panel.bind_application(application)
        self._instrumentation_schedule_export_panel.bind_application(application)
        self._voltage_transformer_secondary_circuit_panel.set_target(self.logical_panel.target)
        self._creation_context = creation_context
        self._creation_controller = controller
        if controller is not None:
            signal = getattr(controller, "tool_changed", None)
            connect = getattr(signal, "connect", None)
            if callable(connect):
                connect(self._on_tool_changed)
            state_signal = getattr(controller, "state_changed", None)
            state_connect = getattr(state_signal, "connect", None)
            if callable(state_connect):
                state_connect(self._refresh_commit_network_action)
        self._refresh_commit_network_action()

    def bind_sld_annotation_runtime(self, *, controller: Any, selection_manager: Any) -> None:
        """Bind annotation editing to the canonical SLD controller and selection authority."""
        if controller is None or not callable(getattr(controller, "set_annotation_blocks", None)):
            raise TypeError("controller must provide set_annotation_blocks().")
        if (
            selection_manager is None
            or not callable(getattr(selection_manager, "select_single", None))
            or not callable(getattr(selection_manager, "get_selected_ids", None))
        ):
            raise TypeError("selection_manager must be the canonical selection manager.")
        signal = getattr(selection_manager, "selection_changed", None)
        connect = getattr(signal, "connect", None)
        if not callable(connect):
            raise TypeError("selection_manager must expose selection_changed.connect().")
        if self._sld_controller is controller and self._sld_selection_manager is selection_manager:
            self._refresh_sld_annotation_controls()
            return
        self.unbind_sld_annotation_runtime()
        connect(self._on_sld_selection_changed)
        self._sld_controller = controller
        self._sld_selection_manager = selection_manager
        self._sld_selection_ids = tuple(
            str(value) for value in selection_manager.get_selected_ids()
        )
        self._refresh_sld_annotation_controls()

    def bind_instrumentation_wiring_navigator(self, navigator: Any) -> None:
        """Bind the host-composed, read-only cross-canvas instrumentation navigator."""
        if navigator is None or not callable(getattr(navigator, "provenance_targets", None)) or not callable(
            getattr(navigator, "navigate_to_consumer", None)
        ):
            raise TypeError("navigator must provide provenance_targets() and navigate_to_consumer().")
        self._instrumentation_wiring_navigator = navigator
        self._refresh_sld_annotation_controls()

    def bind_symbol_review_runtime(self, *, symbol_registry: Any, equipment_registry: Any) -> None:
        """Bind read-only symbol catalogue review to canonical registries."""
        if symbol_registry is None or not callable(getattr(symbol_registry, "variants_for_family", None)):
            raise TypeError("symbol_registry must provide variants_for_family().")
        if equipment_registry is None or not callable(getattr(equipment_registry, "approved_symbol_variants", None)):
            raise TypeError("equipment_registry must provide approved_symbol_variants().")
        self._symbol_registry = symbol_registry
        self._symbol_equipment_registry = equipment_registry
        self._refresh_symbol_variant_review_controls()

    def _refresh_symbol_variant_review_controls(self) -> None:
        layout = self._symbol_review_layout
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._symbol_variant_combo = None
        self._symbol_variant_detail = None
        self._symbol_variant_details = {}

        controller = self._sld_controller
        document = getattr(controller, "active_document", None) if controller is not None else None
        node = self._selected_sld_node()
        if document is None or node is None:
            layout.addRow(QLabel("Select one SLD equipment node to review its symbol family.", self))
            self._refresh_inspector_tab_order()
            return
        if self._symbol_registry is None or self._symbol_equipment_registry is None:
            layout.addRow(QLabel("Symbol catalogue review runtime is not bound.", self))
            self._refresh_inspector_tab_order()
            return

        element_type = (
            node.read_model.element_type
            if getattr(node, "read_model", None) is not None
            else node.properties.get("element_type")
        )
        try:
            equipment_type = equipment_type_for_semantic(semantic_type(element_type))
            equipment = self._symbol_equipment_registry.require(equipment_type)
            canonical = self._symbol_registry.require(equipment.symbol_id)
            variants = self._symbol_registry.variants_for_family(canonical.symbol_family_id)
            approved = {
                item.symbol_id
                for item in self._symbol_equipment_registry.approved_symbol_variants(
                    equipment_type, self._symbol_registry
                )
            }
        except (KeyError, TypeError, ValueError) as exc:
            layout.addRow(QLabel(f"Symbol review unavailable: {exc}", self))
            self._refresh_inspector_tab_order()
            return

        current_symbol_id = (
            getattr(getattr(node, "presentation", None), "symbol_id", None)
            or canonical.symbol_id
        )
        combo = QComboBox(self)
        combo.setObjectName("SymbolVariantReviewSelector")
        for definition in variants:
            label = (
                f"{definition.display_name} · {definition.standard_id} · "
                f"{definition.variant_id}"
            )
            combo.addItem(label, definition.symbol_id)
            report = reconcile_terminal_contract(
                equipment,
                creation_definition=equipment.creation_definition,
                symbol_definition=definition,
            )
            compatible = not report.errors
            is_approved = definition.symbol_id in approved
            anchor_lines = []
            anchor_names = sorted(set(canonical.terminal_anchors) | set(definition.terminal_anchors))
            for name in anchor_names:
                base_anchor = canonical.terminal_anchors.get(name)
                candidate_anchor = definition.terminal_anchors.get(name)
                if base_anchor is None:
                    anchor_lines.append(f"{name}: missing in canonical; candidate={candidate_anchor}")
                elif candidate_anchor is None:
                    anchor_lines.append(f"{name}: canonical={base_anchor}; missing in candidate")
                else:
                    anchor_lines.append(
                        f"{name}: canonical=({base_anchor[0]:g}, {base_anchor[1]:g}) "
                        f"candidate=({candidate_anchor[0]:g}, {candidate_anchor[1]:g})"
                    )
            review_text = [
                f"Symbol ID: {definition.symbol_id}",
                f"Family: {definition.symbol_family_id}",
                f"Catalogue standard namespace: {definition.standard_id}",
                f"Variant: {definition.variant_id}",
                (
                    f"Approved standard reference: {definition.standard_reference_id or 'Not recorded'}"
                    if definition.review_status == "approved"
                    else f"Unapproved standard reference: {definition.standard_reference_id or 'Not recorded'}"
                ),
                f"Review status: {definition.review_status}",
                f"Geometry reviewed: {'Yes' if definition.geometry_reviewed else 'No'}",
                f"Terminal anchors reviewed: {'Yes' if definition.terminal_anchors_reviewed else 'No'}",
                f"Geometry review evidence: {definition.geometry_review_reference_id or 'Not recorded'}",
                f"Terminal-anchor review evidence: {definition.terminal_anchor_review_reference_id or 'Not recorded'}",
                f"Source document: {definition.source_document_title or 'Not recorded'}",
                f"Source revision: {definition.source_document_revision or 'Not recorded'}",
                f"Source-use status: {definition.source_use_status}",
                f"Source-use scope: {definition.source_use_scope}",
                f"Equipment terminal contract: {'Compatible' if compatible else 'INCOMPATIBLE'}",
                f"Selectable: {'Yes' if is_approved else 'No — approval gate not satisfied'}",
                "Terminal-anchor comparison (local symbol coordinates):",
                *(anchor_lines or ["No terminal anchors declared."]),
            ]
            if report.errors:
                review_text.append("Contract findings: " + " ".join(report.errors))
            self._symbol_variant_details[definition.symbol_id] = "\n".join(review_text)

        current_index = combo.findData(current_symbol_id)
        combo.setCurrentIndex(current_index if current_index >= 0 else 0)
        detail = QLabel(self)
        detail.setObjectName("SymbolVariantReviewDetails")
        detail.setWordWrap(True)
        detail.setText(self._symbol_variant_details.get(
            str(combo.currentData()), "No symbol variant details are available."
        ))
        apply_button = QPushButton("Apply Approved Variant", self)
        apply_button.setObjectName("ApplyApprovedSymbolVariant")
        selected_id = str(combo.currentData() or "")
        apply_button.setEnabled(
            selected_id in approved and selected_id != current_symbol_id
        )
        combo.currentIndexChanged.connect(
            lambda _index: (
                detail.setText(
                    self._symbol_variant_details.get(
                        str(combo.currentData()), "No symbol variant details are available."
                    )
                ),
                apply_button.setEnabled(
                    str(combo.currentData() or "") in approved
                    and str(combo.currentData() or "") != current_symbol_id
                ),
            )
        )
        apply_button.clicked.connect(self._apply_selected_symbol_variant)
        layout.addRow("Catalogue candidate", combo)
        layout.addRow(detail)
        layout.addRow(apply_button)
        if not approved:
            layout.addRow(QLabel(
                "Variant application is disabled: no candidate in this equipment family "
                "has passed standard-reference, geometry, anchor, and equipment-contract approval.",
                self,
            ))
        self._symbol_variant_combo = combo
        self._symbol_variant_detail = detail
        self._refresh_inspector_tab_order()

    def _apply_selected_symbol_variant(self) -> None:
        """Apply an approved variant through SLDController's presentation command."""
        controller = self._sld_controller
        node = self._selected_sld_node()
        combo = self._symbol_variant_combo
        if controller is None or node is None or combo is None:
            return
        candidate_id = str(combo.currentData() or "")
        if not candidate_id:
            return
        element_type = (
            node.read_model.element_type
            if getattr(node, "read_model", None) is not None
            else node.properties.get("element_type")
        )
        try:
            equipment_type = equipment_type_for_semantic(semantic_type(element_type))
            equipment = self._symbol_equipment_registry.require(equipment_type)
            canonical = self._symbol_registry.require(equipment.symbol_id)
            candidate = self._symbol_registry.require(candidate_id)
            approved = self._symbol_equipment_registry.approved_symbol_variants(
                equipment_type, self._symbol_registry
            )
            if candidate_id == canonical.symbol_id or not any(
                item.symbol_id == candidate_id for item in approved
            ):
                raise ValueError("Selected symbol variant is not approved for this equipment contract.")
            if candidate.symbol_family_id != canonical.symbol_family_id:
                raise ValueError("Selected symbol variant is outside the canonical equipment family.")
            current = node.presentation
            symbol = SymbolFactory(self._symbol_registry).create(
                candidate_id,
                scale=float(getattr(current, "scale", 1.0)),
                rotation=float(getattr(current, "rotation", 0.0)),
                visible=bool(getattr(current, "visible", True)),
                representation_id=str(getattr(current, "representation_id", "symbol")),
                properties=dict(getattr(current, "properties", {}) or {}),
            )
            controller.set_node_presentation(node.node_id, symbol)
        except (KeyError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Symbol variant update rejected: {exc}")
            return
        self._refresh_sld_annotation_controls()

    def unbind_sld_annotation_runtime(self) -> None:
        """Disconnect the selection observer before Canvas composition teardown."""
        manager = self._sld_selection_manager
        signal = getattr(manager, "selection_changed", None) if manager is not None else None
        disconnect = getattr(signal, "disconnect", None)
        if callable(disconnect):
            try:
                disconnect(self._on_sld_selection_changed)
            except (RuntimeError, TypeError):
                pass
        self._sld_selection_manager = None
        self._sld_controller = None
        self._sld_selection_ids = ()
        self._sld_annotations_cleared = False
        self._refresh_sld_annotation_controls()

    def _on_sld_selection_changed(self, ids: Any) -> None:
        self._sld_selection_ids = tuple(str(value) for value in (ids or ()))
        if self._sld_annotations_cleared:
            self.clear_sld_annotation_controls()
            return
        self._refresh_sld_annotation_controls()

    def _selected_sld_node(self) -> Any | None:
        controller = self._sld_controller
        document = getattr(controller, "active_document", None) if controller is not None else None
        if document is None:
            return None
        if len(self._sld_selection_ids) != 1:
            return None
        selected_id = self._sld_selection_ids[0]
        node = document.model.get_node_optional(selected_id)
        if node is not None:
            return node
        return document.model.get_node_by_equipment_id_optional(selected_id)

    def refresh_sld_annotation_controls(self) -> None:
        """Refresh annotation controls while preserving the current selection."""
        self._sld_annotations_cleared = False
        self._refresh_sld_annotation_controls()

    def handle_sld_document_changed(self) -> None:
        """Drop selection IDs from the previous document before rebuilding controls."""
        self._sld_selection_ids = ()
        self._sld_annotations_cleared = False
        self._refresh_sld_annotation_controls()

    def clear_sld_annotation_controls(self) -> None:
        """Clear document-specific annotation controls when no SLD document is active."""
        self._sld_annotations_cleared = True
        self._sld_selection_ids = ()
        self._refresh_symbol_variant_review_controls()
        layout = getattr(self, "_annotation_layout", None)
        if layout is None:
            return
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        layout.addRow(QLabel("No active SLD document.", self))
        self._refresh_inspector_tab_order()

    def _refresh_sld_annotation_controls(self) -> None:
        self._refresh_symbol_variant_review_controls()
        layout = getattr(self, "_annotation_layout", None)
        if layout is None:
            return
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        controller = self._sld_controller
        document = getattr(controller, "active_document", None) if controller is not None else None
        node = self._selected_sld_node()
        if document is None:
            layout.addRow(QLabel("Select one SLD object to configure its presentation.", self))
            self._refresh_inspector_tab_order()
            return

        if self._add_terminal_block_layout_controls(layout, controller, document):
            self._refresh_inspector_tab_order()
            return

        if node is None:
            layout.addRow(QLabel("Select one SLD node to configure its data annotation.", self))
            self._refresh_inspector_tab_order()
            return

        blocks = [block.to_dict() for block in document.annotation_blocks if block.node_id == node.node_id]
        if not blocks:
            layout.addRow(QLabel(f"Node: {node.node_id} · no annotation block configured.", self))
        for block in blocks:
            block_id = str(block["block_id"])
            layout.addRow(QLabel(f"Block: {block_id}", self))
            fields_edit = QLineEdit(", ".join(block["fields"]), self)
            visible_check = QCheckBox("Visible", self)
            visible_check.setChecked(bool(block["visible"]))
            offset_x = QDoubleSpinBox(self)
            offset_y = QDoubleSpinBox(self)
            for control, key in ((offset_x, "offset_x"), (offset_y, "offset_y")):
                control.setRange(-1000000.0, 1000000.0)
                control.setDecimals(2)
                control.setValue(float(block[key]))
            layout.addRow("Fields", fields_edit)
            layout.addRow("Offset X", offset_x)
            layout.addRow("Offset Y", offset_y)
            layout.addRow(visible_check)
            save_button = QPushButton("Apply Annotation Changes", self)
            save_button.clicked.connect(
                lambda _checked=False, bid=block_id, fields=fields_edit, visible=visible_check,
                       ox=offset_x, oy=offset_y: self._save_sld_annotation(
                           bid, fields.text(), visible.isChecked(), ox.value(), oy.value()
                       )
            )
            remove_button = QPushButton("Remove Annotation", self)
            remove_button.clicked.connect(
                lambda _checked=False, bid=block_id: self._remove_sld_annotation(bid)
            )
            layout.addRow(save_button, remove_button)

        add_button = QPushButton("Add Data Annotation Block", self)
        add_button.clicked.connect(lambda _checked=False, nid=node.node_id: self._add_sld_annotation(nid))
        layout.addRow(add_button)
        self._refresh_inspector_tab_order()

    def _apply_instrumentation_wiring_result(self, result: Any, action: str) -> None:
        if not bool(getattr(result, "success", False)):
            message = str(getattr(result, "message", "") or f"{action} was rejected.")
            if self._validation_label is not None:
                self._validation_label.setText(message)
            return
        if self._validation_label is not None:
            self._validation_label.setText(f"{action} applied.")
        self._refresh_sld_annotation_controls()

    def _save_terminal_block_record(self, controller: Any, block: Mapping[str, Any],
            tag: str, location: str, terminal_count: str, terminal_type: str,
            manufacturer: str, part_number: str, lifecycle_status: str) -> None:
        try:
            record = TerminalBlock(
                id=str(block["id"]), tag=tag, panel_id=str(block["panel_id"]),
                location=location, terminal_count=int(terminal_count),
                terminal_type=terminal_type or None, manufacturer=manufacturer or None,
                part_number=part_number or None, revision=int(block.get("revision", 1)) + 1,
                lifecycle_status=lifecycle_status,
            )
            result = controller.application.update_instrumentation_wiring_record(record)
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Terminal-block update rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(result, "Terminal-block update")

    def _save_terminal_point_record(self, controller: Any, point: Mapping[str, Any],
            terminal_number: str, designation: str, function: str, side: str,
            manufacturer_designation: str, lifecycle_status: str) -> None:
        try:
            record = TerminalPoint(
                id=str(point["id"]), terminal_block_id=str(point["terminal_block_id"]),
                terminal_number=terminal_number, designation=designation, function=function,
                side=side or None, manufacturer_designation=manufacturer_designation or None,
                lifecycle_status=lifecycle_status, revision=int(point.get("revision", 1)) + 1,
            )
            result = controller.application.update_instrumentation_wiring_record(record)
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Terminal-point update rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(result, "Terminal-point update")

    def _add_terminal_point_record(self, controller: Any, block_id: str,
            terminal_number: str, designation: str, function: str) -> None:
        try:
            if not terminal_number or not designation or not function:
                raise ValueError("Terminal number, designation and function are required.")
            record = TerminalPoint(
                id=f"terminal-point-{uuid4().hex}", terminal_block_id=block_id,
                terminal_number=terminal_number, designation=designation, function=function,
            )
            result = controller.application.add_instrumentation_wiring_record(record)
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Terminal-point creation rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(result, "Terminal point creation")

    def _retire_terminal_point_record(self, controller: Any, point_id: str) -> None:
        try:
            result = controller.application.retire_instrumentation_terminal_point(point_id)
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Terminal-point retirement rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(result, "Terminal-point retirement")

    def _retire_terminal_block_record(self, controller: Any, block_id: str) -> None:
        try:
            result = controller.application.retire_instrumentation_terminal_block(block_id)
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Terminal-block retirement rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(result, "Terminal-block retirement")

    @staticmethod
    def _parse_wiring_terminal_path(raw: str) -> tuple[WiringTerminalReference, ...]:
        """Parse ordered terminal references entered as equipment|role|label|point-id."""
        entries = [part.strip() for part in raw.split(";") if part.strip()]
        if len(entries) < 2:
            raise ValueError("Enter at least two terminal references separated by semicolons.")
        references = []
        for index, entry in enumerate(entries, start=1):
            fields = [value.strip() for value in entry.split("|")]
            if len(fields) not in {3, 4} or any(not value for value in fields[:3]):
                raise ValueError(
                    f"Terminal {index}: use equipment_id|terminal_role|designation|terminal_point_id; "
                    "leave the final field empty for an equipment terminal."
                )
            references.append(WiringTerminalReference(
                equipment_id=fields[0], terminal_role=fields[1], designation=fields[2],
                terminal_point_id=(fields[3] or None) if len(fields) == 4 else None,
            ))
        if len({item.canonical_identity for item in references}) != len(references):
            raise ValueError("A route cannot visit the same physical terminal more than once.")
        return tuple(references)

    def _add_physical_cable_route(
        self, controller: Any, tag: str, service: str, cable_type: str,
        core_specs_text: str, area_text: str, length_text: str,
        from_location: str, to_location: str,
    ) -> None:
        """Create one cable assembly and all declared cores/routes atomically.

        Core rows use: core_tag|role|colour|terminal_path
        Separate core rows with '#'; terminal_path retains the existing
        semicolon-delimited terminal-reference syntax.
        """
        try:
            if not tag.strip() or not service.strip():
                raise ValueError("Cable tag and service are required.")
            rows = [row.strip() for row in core_specs_text.split("#") if row.strip()]
            if not rows:
                raise ValueError("Declare at least one cable core.")
            cable_id = f"cable-{uuid4().hex}"
            cores = []
            hops = []
            core_tags = set()
            for core_number, row in enumerate(rows, start=1):
                fields = [value.strip() for value in row.split("|", 3)]
                if len(fields) != 4 or not fields[1] or not fields[3]:
                    raise ValueError(
                        f"Core {core_number}: use core_tag|role|colour|terminal_path."
                    )
                core_tag, role, core_colour, path_text = fields
                if core_tag and core_tag in core_tags:
                    raise ValueError(f"Duplicate core tag '{core_tag}' in cable bundle.")
                if core_tag:
                    core_tags.add(core_tag)
                path = self._parse_wiring_terminal_path(path_text)
                core_id = f"cable-core-{uuid4().hex}"
                core = CableCore(
                    id=core_id, cable_id=cable_id, core_number=core_number,
                    role=WiringConductorRole(role), terminal_path=path,
                    core_tag=core_tag or None, colour=core_colour or None,
                )
                cores.append(core)
                hops.extend(
                    PhysicalConnectionHop(
                        id=f"physical-hop-{uuid4().hex}",
                        from_terminal=path[index], to_terminal=path[index + 1],
                        carrier_kind=CarrierKind.CABLE_CORE, carrier_id=core_id,
                    )
                    for index in range(len(path) - 1)
                )
            cable = CableAssembly(
                id=cable_id, tag=tag.strip(), service=service.strip(),
                core_count=len(cores), cable_type=cable_type.strip() or None,
                cross_section_mm2=float(area_text) if area_text.strip() else None,
                length_m=float(length_text) if length_text.strip() else None,
                from_location=from_location.strip() or None,
                to_location=to_location.strip() or None,
            )
            result = controller.application.add_instrumentation_wiring_records(
                (cable, *cores, *hops)
            )
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Cable bundle rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Cable {tag.strip()} bundle ({len(cores)} cores)"
        )

    def _add_panel_wire_route(
        self, controller: Any, tag: str, role: str, path_text: str,
        area_text: str, colour: str,
    ) -> None:
        try:
            if not tag.strip():
                raise ValueError("Panel-wire/jumper tag is required.")
            path = self._parse_wiring_terminal_path(path_text)
            wire_id = f"panel-wire-{uuid4().hex}"
            wire = PanelWire(
                id=wire_id, tag=tag.strip(), role=WiringConductorRole(role),
                terminal_path=path,
                cross_section_mm2=float(area_text) if area_text.strip() else None,
                colour=colour.strip() or None,
            )
            hops = tuple(
                PhysicalConnectionHop(
                    id=f"physical-hop-{uuid4().hex}",
                    from_terminal=path[index], to_terminal=path[index + 1],
                    carrier_kind=CarrierKind.PANEL_WIRE, carrier_id=wire_id,
                )
                for index in range(len(path) - 1)
            )
            result = controller.application.add_instrumentation_wiring_records(
                (wire, *hops)
            )
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Panel-wire route rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Panel wire {tag.strip()} route ({len(path)} terminals)"
        )

    def _add_instrumentation_signal_definition(
        self, controller: Any, channel_id: str, description: str,
    ) -> None:
        """Create one logical signal from an explicitly sourced MeasurementChannel."""
        try:
            channel_id = channel_id.strip()
            description = description.strip()
            if not channel_id or not description:
                raise ValueError("MeasurementChannel and signal description are required.")
            application = controller.application
            configurations = tuple(application.read_measurement_channel_configurations())
            matches = tuple(item for item in configurations if item.channel_id == channel_id)
            if len(matches) != 1:
                raise ValueError("Selected MeasurementChannel is missing or ambiguous.")
            channel = matches[0]
            signal_kinds = {
                "CURRENT": SignalKind.CURRENT,
                "VOLTAGE": SignalKind.VOLTAGE,
                "DIGITAL": SignalKind.DIGITAL,
                "TEMPERATURE": SignalKind.TEMPERATURE,
            }
            kind = signal_kinds.get(str(channel.signal_type).strip().upper())
            if kind is None:
                raise ValueError(
                    f"MeasurementChannel type {channel.signal_type!r} has no supported "
                    "instrumentation SignalKind mapping; no signal was created."
                )
            source = channel.source_terminal_reference
            if (
                not isinstance(channel.source_id, str) or not channel.source_id.strip()
                or not isinstance(source, Mapping)
                or str(source.get("kind", "")).casefold() != "terminal"
                or source.get("object_id") != channel.source_id
                or not isinstance(source.get("terminal_role"), str)
                or not str(source.get("terminal_role")).strip()
            ):
                raise ValueError(
                    "MeasurementChannel must declare one canonical source equipment and terminal."
                )
            inventory = application.read_instrumentation_wiring()
            if any(item.get("measurement_channel_id") == channel_id for item in inventory.signals):
                raise ValueError(
                    f"MeasurementChannel {channel_id!r} is already assigned to an instrumentation signal."
                )
            tag, tag_policy_inventory = application.allocate_instrumentation_wiring_tag("SIGNAL")
            record = SignalDefinition(
                id=f"signal-{uuid4().hex}",
                tag=tag,
                description=description,
                kind=kind,
                unit=channel.unit,
                phase=channel.phase,
                measurement_channel_id=channel_id,
            )
            result = application.add_instrumentation_wiring_record(
                record, tag_policy_inventory=tag_policy_inventory,
            )
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Signal creation rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(result, f"Signal {tag} creation")

    def _bind_instrumentation_signal_carrier(
        self, controller: Any, signal_id: str, carrier_kind: str,
        carrier_id: str, direction: str,
    ) -> None:
        """Bind an existing signal to one existing physical carrier by stable IDs."""
        try:
            inventory = controller.application.read_instrumentation_wiring()
            signals = tuple(item for item in inventory.signals if item.get("id") == signal_id)
            if len(signals) != 1:
                raise ValueError("Selected signal is missing or ambiguous.")
            kind = CarrierKind(carrier_kind)
            if kind is CarrierKind.CABLE_CORE:
                carriers = tuple(item for item in inventory.cores if item.get("id") == carrier_id)
            elif kind is CarrierKind.PANEL_WIRE:
                carriers = tuple(item for item in inventory.panel_wires if item.get("id") == carrier_id)
            else:
                raise ValueError("Only physical cable cores and panel wires can carry this route.")
            if len(carriers) != 1:
                raise ValueError("Selected physical carrier is missing or ambiguous.")
            if carriers[0].get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                raise ValueError("Retired or replaced carriers cannot receive new signal bindings.")
            if any(
                item.get("signal_id") == signal_id
                and item.get("carrier_kind") == kind.value
                and item.get("carrier_id") == carrier_id
                for item in inventory.signal_bindings
            ):
                raise ValueError("This signal is already bound to the selected physical carrier.")
            record = SignalCarrierBinding(
                id=f"signal-carrier-binding-{uuid4().hex}",
                signal_id=signal_id,
                carrier_kind=kind,
                carrier_id=carrier_id,
                direction=direction,
            )
            result = controller.application.add_instrumentation_wiring_record(record)
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Signal/carrier binding rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Signal {signal_id} to {carrier_id} binding"
        )

    def _bind_signal_to_protection_input(
        self, controller: Any, signal_id: str, protection_binding_id: str,
        terminal_point_id: str, direction: str,
    ) -> None:
        """Persist an exact Protection RelayInput endpoint and physical sink terminal."""
        try:
            application = controller.application
            inventory = application.read_instrumentation_wiring()
            signals = tuple(item for item in inventory.signals if item.get("id") == signal_id)
            if len(signals) != 1:
                raise ValueError("Selected logical signal is missing or ambiguous.")
            protection_bindings = tuple(
                item for item in application.read_protection_measurement_bindings()
                if item.binding_id == protection_binding_id
            )
            if len(protection_bindings) != 1:
                raise ValueError("Selected Protection measurement binding is missing or ambiguous.")
            protection_binding = protection_bindings[0]
            points = tuple(
                item for item in inventory.terminal_points
                if item.get("id") == terminal_point_id
                and item.get("lifecycle_status", "PLANNED") in {"PLANNED", "INSTALLED"}
            )
            if len(points) != 1:
                raise ValueError("Selected physical sink terminal is missing, ambiguous or inactive.")
            point = points[0]
            blocks = tuple(
                item for item in inventory.terminal_blocks
                if item.get("id") == point.get("terminal_block_id")
                and item.get("lifecycle_status", "PLANNED") in {"PLANNED", "INSTALLED"}
            )
            if len(blocks) != 1:
                raise ValueError("Sink terminal must belong to one active terminal block.")
            terminal = WiringTerminalReference(
                equipment_id=str(point["terminal_block_id"]),
                terminal_role=str(point["terminal_number"]),
                designation=str(point["designation"]),
                terminal_point_id=str(point["id"]),
            )
            endpoint = SignalEndpointReference(
                kind=SignalEndpointKind.PROTECTION_INPUT,
                endpoint_id=str(protection_binding.binding_id),
                owner_id=str(protection_binding.protection_element_id),
                port=str(protection_binding.relay_input_id),
                physical_terminal=terminal,
            )
            if any(
                item.get("endpoint", {}).get("kind") == endpoint.kind.value
                and item.get("endpoint", {}).get("owner_id") == endpoint.owner_id
                and item.get("endpoint", {}).get("port") == endpoint.port
                and (
                    endpoint.kind is SignalEndpointKind.PROTECTION_INPUT
                    or item.get("endpoint", {}).get("endpoint_id") == endpoint.endpoint_id
                )
                for item in inventory.endpoint_bindings
            ):
                raise ValueError("This Protection input already has a persisted logical signal endpoint.")
            record = SignalEndpointBinding(
                id=f"signal-endpoint-binding-{uuid4().hex}",
                signal_id=signal_id,
                endpoint=endpoint,
                direction=direction,
            )
            result = application.add_instrumentation_wiring_record(record)
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Protection endpoint binding rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Signal {signal_id} to Protection input {protection_binding_id} binding"
        )

    def _bind_signal_to_control_input(
        self, controller: Any, signal_id: str, control_id: str,
        component_id: str, input_name: str, terminal_point_id: str,
        direction: str,
    ) -> None:
        """Create the canonical Control mapping and exact physical endpoint binding."""
        try:
            application = controller.application
            inventory = application.read_instrumentation_wiring()
            signals = tuple(item for item in inventory.signals if item.get("id") == signal_id)
            if len(signals) != 1:
                raise ValueError("Selected logical signal is missing or ambiguous.")
            signal = signals[0]
            channel_id = str(signal.get("measurement_channel_id") or "")
            if not channel_id:
                raise ValueError("Logical signal has no canonical MeasurementChannel association.")
            channel_matches = tuple(
                item for item in application.read_measurement_channel_configurations()
                if item.channel_id == channel_id
            )
            if len(channel_matches) != 1:
                raise ValueError("Canonical MeasurementChannel configuration is missing or ambiguous.")
            channel = channel_matches[0]
            signal_unit = signal.get("unit")
            signal_phase = signal.get("phase")
            if (
                not isinstance(signal_unit, str) or not signal_unit.strip()
                or not isinstance(signal_phase, str) or not signal_phase.strip()
            ):
                raise ValueError(
                    "Control binding requires an explicit engineering unit and phase/basis on SignalDefinition."
                )
            if (
                signal.get("kind") is None
                or str(signal.get("kind")).strip().upper() != channel.signal_type.strip().upper()
                or signal_unit.strip().casefold() != channel.unit.strip().casefold()
                or signal_phase.strip().upper() != channel.phase.strip().upper()
            ):
                raise ValueError(
                    "SignalDefinition type, phase and unit must exactly match its canonical MeasurementChannel; "
                    "no scaling or unit conversion is inferred."
                )
            control_read = application.read_control()
            action_matches = tuple(
                item for item in control_read.action_bindings
                if item.control_id == control_id
            )
            if len(action_matches) != 1:
                raise ValueError("Selected Control action identity is missing or ambiguous.")
            components = tuple(
                item for item in control_read.components
                if item.component_id == component_id
            )
            if len(components) != 1 or input_name not in components[0].inputs:
                raise ValueError("Selected Control component/input is missing or ambiguous.")
            component = components[0]
            input_type_name = str(component.input_signal_types.get(input_name, "")).strip()
            signal_kind = str(signal.get("kind", "")).strip().upper()
            source_types = {
                "CURRENT": float, "VOLTAGE": float, "TEMPERATURE": float,
                "DIGITAL": bool,
            }
            source_type = source_types.get(signal_kind)
            if source_type is None:
                raise ValueError(
                    f"Signal kind {signal_kind!r} has no declared Control source value type."
                )
            if input_type_name != source_type.__name__:
                raise TypeError(
                    f"Signal kind {signal_kind!r} resolves to {source_type.__name__}, but "
                    f"Control input {component_id}.{input_name} requires {input_type_name!r}; "
                    "no implicit conversion is allowed."
                )
            expected_signal_types = (channel.signal_type.strip().upper(),)
            expected_phases = (channel.phase.strip().upper(),)
            accepted_units = (channel.unit.strip(),)
            if component.component_type == "undervoltage_comparator":
                configured_pickup = float(component.configuration.get("pickup", 0.0))
                pickup_unit = str(component.configuration.get("pickup_unit", "")).strip()
                if configured_pickup <= 0.0:
                    raise ValueError("Configure a positive undervoltage pickup before binding a source.")
                if expected_signal_types != ("VOLTAGE",):
                    raise ValueError("UndervoltageComparator VALUE accepts VOLTAGE signals only.")
                if not pickup_unit or pickup_unit.casefold() != channel.unit.strip().casefold():
                    raise ValueError(
                        f"Measurement unit {channel.unit!r} must exactly match comparator pickup unit "
                        f"{pickup_unit!r}; no conversion is permitted."
                    )
                accepted_units = (pickup_unit,)
            destination = ControlSignalDestination(
                control_id=control_id,
                component_id=component_id,
                input_name=input_name,
                expected_signal_types=expected_signal_types,
                expected_phases=expected_phases,
                accepted_units=accepted_units,
            )
            source = ControlSignalSource(
                domain="measurement",
                element_type="measurement_channel",
                object_id=channel_id,
                signal="value",
                expected_type=source_type,
            )
            current_mapping = application.control_signal_mapping or ControlSignalMapping()
            if any(item.destination == destination for item in current_mapping.bindings):
                raise ValueError("Selected Control input already has a canonical signal mapping.")
            next_mapping = ControlSignalMapping(
                bindings=current_mapping.bindings + (ControlSignalBinding(source, destination),)
            )
            points = tuple(
                item for item in inventory.terminal_points
                if item.get("id") == terminal_point_id
                and item.get("lifecycle_status", "PLANNED") in {"PLANNED", "INSTALLED"}
            )
            if len(points) != 1:
                raise ValueError("Selected physical sink terminal is missing, ambiguous or inactive.")
            point = points[0]
            blocks = tuple(
                item for item in inventory.terminal_blocks
                if item.get("id") == point.get("terminal_block_id")
                and item.get("lifecycle_status", "PLANNED") in {"PLANNED", "INSTALLED"}
            )
            if len(blocks) != 1:
                raise ValueError("Sink terminal must belong to one active terminal block.")
            endpoint = SignalEndpointReference(
                kind=SignalEndpointKind.CONTROL_INPUT,
                endpoint_id=component_id,
                owner_id=control_id,
                port=input_name,
                physical_terminal=WiringTerminalReference(
                    equipment_id=str(point["terminal_block_id"]),
                    terminal_role=str(point["terminal_number"]),
                    designation=str(point["designation"]),
                    terminal_point_id=str(point["id"]),
                ),
            )
            if any(
                item.get("endpoint", {}).get("kind") == endpoint.kind.value
                and item.get("endpoint", {}).get("owner_id") == endpoint.owner_id
                and item.get("endpoint", {}).get("port") == endpoint.port
                and (
                    endpoint.kind is SignalEndpointKind.PROTECTION_INPUT
                    or item.get("endpoint", {}).get("endpoint_id") == endpoint.endpoint_id
                )
                for item in inventory.endpoint_bindings
            ):
                raise ValueError("This Control input already has a persisted logical signal endpoint.")
            endpoint_record = SignalEndpointBinding(
                id=f"signal-endpoint-binding-{uuid4().hex}",
                signal_id=signal_id,
                endpoint=endpoint,
                direction=direction,
            )
            endpoint_result = application.add_control_signal_endpoint_binding(
                next_mapping, endpoint_record,
            )
            if not bool(getattr(endpoint_result, "success", False)):
                raise RuntimeError(
                    str(getattr(endpoint_result, "message", "Atomic Control endpoint binding was rejected."))
                )
        except (AttributeError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Control endpoint binding rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            endpoint_result, f"Signal {signal_id} to Control input {component_id}.{input_name} binding"
        )

    def _revise_control_signal_endpoint_binding(
        self, controller: Any, binding_id: str, terminal_point_id: str, direction: str,
    ) -> None:
        """Revise a Control endpoint's physical sink/direction through Application."""
        try:
            result = controller.application.revise_control_signal_endpoint_binding(
                binding_id.strip(), terminal_point_id.strip(), direction,
            )
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Control endpoint revision rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Revised Control endpoint binding {binding_id.strip()}"
        )

    def _remove_control_signal_endpoint_binding(self, controller: Any, binding_id: str) -> None:
        """Remove a Control endpoint and its matching canonical mapping atomically."""
        try:
            result = controller.application.remove_control_signal_endpoint_binding(
                binding_id.strip(),
            )
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Control endpoint removal rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Removed Control endpoint and mapping {binding_id.strip()}"
        )

    def _revise_protection_signal_endpoint_binding(
        self, controller: Any, binding_id: str, terminal_point_id: str, direction: str,
    ) -> None:
        """Revise only the physical sink of an exact Protection endpoint."""
        try:
            result = controller.application.revise_protection_signal_endpoint_binding(
                binding_id.strip(), terminal_point_id.strip(), direction,
            )
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Protection endpoint revision rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Revised Protection endpoint binding {binding_id.strip()}"
        )

    def _remove_protection_signal_endpoint_binding(self, controller: Any, binding_id: str) -> None:
        """Remove a physical Protection endpoint while retaining its source binding."""
        try:
            result = controller.application.remove_protection_signal_endpoint_binding(
                binding_id.strip(),
            )
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Protection endpoint removal rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Removed Protection physical endpoint {binding_id.strip()}"
        )

    def _remove_signal_carrier_binding(self, controller: Any, binding_id: str) -> None:
        """Remove a selected carrier binding only by explicit user action."""
        try:
            result = controller.application.remove_instrumentation_signal_carrier_binding(
                binding_id.strip(),
            )
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Signal carrier binding removal rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Removed signal carrier binding {binding_id.strip()}"
        )

    def _retire_physical_carrier(self, controller: Any, carrier_kind: str, carrier_id: str) -> None:
        """Retire a selected physical carrier through the canonical Application API."""
        try:
            result = controller.application.retire_instrumentation_carrier(
                CarrierKind(carrier_kind), carrier_id.strip(),
            )
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Physical carrier retirement rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Retired physical carrier {carrier_id.strip()}"
        )

    def _revise_physical_carrier_route(
        self, controller: Any, carrier_kind: str, carrier_id: str, path_text: str,
    ) -> None:
        try:
            path = self._parse_wiring_terminal_path(path_text)
            result = controller.application.revise_instrumentation_carrier_route(
                CarrierKind(carrier_kind), carrier_id.strip(), path,
            )
        except (AttributeError, RuntimeError, TypeError, ValueError, KeyError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Physical route revision rejected: {exc}")
            return
        self._apply_instrumentation_wiring_result(
            result, f"Revised {carrier_kind} route {carrier_id.strip()}"
        )

    def _add_terminal_block_layout_controls(self, layout: Any, controller: Any, document: Any) -> bool:
        """Expose canonical terminal record editing and persisted SLD layout controls."""
        if len(self._sld_selection_ids) != 1:
            return False
        selected_id = self._sld_selection_ids[0]
        block_id = None
        selected_point_id = None
        if selected_id.startswith("__gf_terminal_block__:"):
            block_id = selected_id.split(":", 1)[1]
        elif selected_id.startswith("__gf_terminal_point__:"):
            selected_point_id = selected_id.split(":", 1)[1]
            try:
                read_model = controller.application.read_instrumentation_wiring()
            except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
                layout.addRow(QLabel(f"Terminal editor unavailable: {exc}", self))
                return True
            matches = tuple(p for p in read_model.terminal_points if str(p.get("id", "")) == selected_point_id)
            if len(matches) != 1:
                layout.addRow(QLabel("Selected terminal point is missing or ambiguous.", self))
                return True
            block_id = str(matches[0].get("terminal_block_id", ""))
            if not block_id:
                layout.addRow(QLabel("Selected terminal point has no terminal-block identity.", self))
                return True
        if not block_id:
            return False
        try:
            read_model = controller.application.read_instrumentation_wiring()
            blocks = tuple(b for b in read_model.terminal_blocks if str(b.get("id", "")) == block_id)
            if len(blocks) != 1:
                raise ValueError("Selected terminal block is missing or ambiguous.")
            block = blocks[0]
            points = tuple(p for p in read_model.terminal_points if str(p.get("terminal_block_id", "")) == block_id)
            values = document.instrumentation_terminal_block_layouts().get(
                block_id, {"offset_x": 70.0, "offset_y": 60.0, "visible": True}
            )
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            layout.addRow(QLabel(f"Terminal editor unavailable: {exc}", self))
            return True

        layout.addRow(QLabel(f"Terminal block: {block.get('tag', block_id)} · {block_id}", self))
        layout.addRow(QLabel(f"Panel: {block.get('panel_id', '')} · Location: {block.get('location', '')}", self))
        tag = QLineEdit(str(block.get("tag", "")), self)
        location = QLineEdit(str(block.get("location", "")), self)
        count = QLineEdit(str(block.get("terminal_count", "")), self)
        count.setValidator(QIntValidator(1, 1000000, count))
        terminal_type = QLineEdit(str(block.get("terminal_type") or ""), self)
        manufacturer = QLineEdit(str(block.get("manufacturer") or ""), self)
        part_number = QLineEdit(str(block.get("part_number") or ""), self)
        block_status = QComboBox(self)
        block_status.addItems(["PLANNED", "INSTALLED"])
        current_block_status = str(block.get("lifecycle_status", "PLANNED"))
        block_editable = current_block_status in {"PLANNED", "INSTALLED"}
        if not block_editable:
            block_status.addItem(current_block_status)
            block_status.setEnabled(False)
        block_status.setCurrentText(current_block_status)
        for control in (tag, location, count, terminal_type, manufacturer, part_number):
            control.setEnabled(block_editable)
        layout.addRow(QLabel("Canonical terminal-block properties", self))
        for label, control in (("Tag", tag), ("Location", location), ("Terminal count", count),
                               ("Terminal type", terminal_type), ("Manufacturer", manufacturer),
                               ("Part number", part_number), ("Lifecycle", block_status)):
            layout.addRow(label, control)
        save_block = QPushButton("Apply Terminal Block Changes", self)
        save_block.setObjectName("ApplyTerminalBlockRecord")
        save_block.setEnabled(block_editable)
        save_block.clicked.connect(lambda _=False, b=block, t=tag, loc=location, c=count,
            typ=terminal_type, maker=manufacturer, part=part_number, status=block_status:
            self._save_terminal_block_record(controller, b, t.text().strip(), loc.text().strip(),
                c.text(), typ.text().strip(), maker.text().strip(), part.text().strip(), status.currentText()))
        layout.addRow(save_block)

        if selected_point_id is not None:
            selected_points = tuple(p for p in points if str(p.get("id", "")) == selected_point_id)
            if len(selected_points) != 1:
                layout.addRow(QLabel("Selected terminal point is missing or ambiguous.", self))
                return True
            point = selected_points[0]
            number = QLineEdit(str(point.get("terminal_number", "")), self)
            designation = QLineEdit(str(point.get("designation", "")), self)
            function = QLineEdit(str(point.get("function", "")), self)
            side = QLineEdit(str(point.get("side") or ""), self)
            manufacturer_designation = QLineEdit(str(point.get("manufacturer_designation") or ""), self)
            point_status = QComboBox(self)
            point_status.addItems(["PLANNED", "INSTALLED"])
            current_point_status = str(point.get("lifecycle_status", "PLANNED"))
            point_editable = current_point_status in {"PLANNED", "INSTALLED"}
            if not point_editable:
                point_status.addItem(current_point_status)
                point_status.setEnabled(False)
            point_status.setCurrentText(current_point_status)
            for control in (number, designation, function, side, manufacturer_designation):
                control.setEnabled(point_editable)
            layout.addRow(QLabel(f"Terminal point: {number.text()} · {selected_point_id}", self))
            for label, control in (("Terminal number", number), ("Designation", designation),
                ("Function", function), ("Side", side),
                ("Manufacturer designation", manufacturer_designation), ("Lifecycle", point_status)):
                layout.addRow(label, control)
            save_point = QPushButton("Apply Terminal Point Changes", self)
            save_point.setObjectName("ApplyTerminalPointRecord")
            save_point.setEnabled(point_editable)
            save_point.clicked.connect(lambda _=False, p=point, n=number, d=designation, fn=function,
                sd=side, md=manufacturer_designation, st=point_status:
                self._save_terminal_point_record(controller, p, n.text().strip(), d.text().strip(),
                    fn.text().strip(), sd.text().strip(), md.text().strip(), st.currentText()))
            layout.addRow(save_point)
            retire_point = QPushButton("Retire Terminal Point", self)
            retire_point.setObjectName("RetireTerminalPoint")
            retire_point.setEnabled(point_editable)
            retire_point.clicked.connect(lambda _=False, pid=selected_point_id:
                self._retire_terminal_point_record(controller, pid))
            layout.addRow(retire_point)
        else:
            layout.addRow(QLabel(f"Terminal points in block: {len(points)}", self))
            new_number, new_designation = QLineEdit("", self), QLineEdit("", self)
            new_function = QLineEdit("FEED_THROUGH", self)
            for control in (new_number, new_designation, new_function):
                control.setEnabled(block_editable)
            layout.addRow(QLabel("Add terminal point", self))
            layout.addRow("Terminal number", new_number)
            layout.addRow("Designation", new_designation)
            layout.addRow("Function", new_function)
            add_point = QPushButton("Add Terminal Point", self)
            add_point.setObjectName("AddTerminalPoint")
            add_point.setEnabled(block_editable)
            add_point.clicked.connect(lambda _=False, bid=block_id, n=new_number, d=new_designation, fn=new_function:
                self._add_terminal_point_record(controller, bid, n.text().strip(), d.text().strip(), fn.text().strip()))
            layout.addRow(add_point)
            retire_block = QPushButton("Retire Terminal Block and Active Points", self)
            retire_block.setObjectName("RetireTerminalBlock")
            retire_block.setEnabled(block_editable)
            retire_block.clicked.connect(lambda _=False, bid=block_id:
                self._retire_terminal_block_record(controller, bid))
            layout.addRow(retire_block)

        # Physical route authoring uses the canonical Core terminal identity
        # contract. Each semicolon-delimited hop path is committed atomically.
        layout.addRow(QLabel("Physical cable / core route", self))
        cable_tag, cable_service = QLineEdit("", self), QLineEdit("INSTRUMENTATION", self)
        cable_type, core_specs = QLineEdit("", self), QLineEdit("", self)
        core_specs.setPlaceholderText(
            "C1|SIGNAL|RED|equipment|role|label|; TB|terminal|label|point#"
            "C2|RETURN|BLACK|equipment|role|label|; TB|terminal|label|point"
        )
        core_specs.setToolTip(
            "One row per core, separated by '#'. Each row: core_tag|role|colour|"
            "terminal_path. Terminal path uses semicolon-separated "
            "equipment_id|terminal_role|designation|point_id references."
        )
        cable_area, cable_length = QLineEdit("", self), QLineEdit("", self)
        from_location, to_location = QLineEdit("", self), QLineEdit("", self)
        for label, control in (
            ("Cable tag", cable_tag), ("Service", cable_service),
            ("Cable type", cable_type), ("Cable cross-section mm²", cable_area),
            ("Cable length m", cable_length), ("From location", from_location),
            ("To location", to_location), ("Core definitions: tag|role|colour|terminal_path (# separated)", core_specs),
        ):
            layout.addRow(label, control)
        add_cable = QPushButton("Create Multi-Core Cable Bundle + Routes", self)
        add_cable.setObjectName("AddPhysicalCableRoute")
        add_cable.clicked.connect(
            lambda _=False, tag=cable_tag, service=cable_service, typ=cable_type,
            specs=core_specs, area=cable_area, length=cable_length,
            src=from_location, dst=to_location:
            self._add_physical_cable_route(
                controller, tag.text(), service.text(), typ.text(), specs.text(),
                area.text(), length.text(), src.text(), dst.text(),
            )
        )
        layout.addRow(add_cable)

        layout.addRow(QLabel("Panel wire / terminal jumper", self))
        jumper_tag, jumper_area, jumper_colour = QLineEdit("", self), QLineEdit("", self), QLineEdit("", self)
        jumper_role = QComboBox(self)
        jumper_role.addItems([item.value for item in WiringConductorRole])
        jumper_path = QLineEdit("", self)
        jumper_path.setPlaceholderText(
            "TB-ID|terminal-no|designation|point-ID; TB-ID|terminal-no|designation|point-ID"
        )
        layout.addRow("Jumper tag", jumper_tag)
        layout.addRow("Conductor role", jumper_role)
        layout.addRow("Cross-section mm²", jumper_area)
        layout.addRow("Colour", jumper_colour)
        layout.addRow("Ordered terminal path", jumper_path)
        add_jumper = QPushButton("Create Panel Wire / Jumper + Route Hops", self)
        add_jumper.setObjectName("AddPanelWireRoute")
        add_jumper.clicked.connect(
            lambda _=False, tag=jumper_tag, role=jumper_role, area=jumper_area,
            colour=jumper_colour, path=jumper_path:
            self._add_panel_wire_route(
                controller, tag.text(), role.currentText(), path.text(), area.text(), colour.text(),
            )
        )
        layout.addRow(add_jumper)

        # Logical signal identity is created only from an existing configured
        # MeasurementChannel. The physical source terminal and channel type,
        # phase and unit are copied exactly; no ratio or unit conversion occurs.
        layout.addRow(QLabel("Create logical signal from MeasurementChannel", self))
        channel_selector = QComboBox(self)
        channel_selector.setObjectName("InstrumentationSignalChannelSelector")
        channel_description = QLineEdit("", self)
        try:
            channel_configurations = controller.application.read_measurement_channel_configurations()
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            channel_configurations = ()
            channel_selector.addItem(f"MeasurementChannel configuration unavailable: {exc}", None)
        for channel in channel_configurations:
            source_label = str(channel.source_id or "source not configured")
            channel_selector.addItem(
                f"{channel.name or channel.channel_id} / {channel.channel_id} — "
                f"{channel.signal_type} · {channel.phase} · {channel.unit} · {source_label}",
                channel.channel_id,
            )
        if channel_selector.count() == 0:
            channel_selector.addItem("No configured MeasurementChannels", None)
        layout.addRow("MeasurementChannel", channel_selector)
        layout.addRow(QLabel("Signal tag is allocated by the active project tag policy.", self))
        layout.addRow("Signal description", channel_description)
        add_signal = QPushButton("Create Signal Definition", self)
        add_signal.setObjectName("CreateInstrumentationSignalDefinition")
        add_signal.setEnabled(channel_selector.currentData() is not None)
        add_signal.clicked.connect(
            lambda _=False, ch=channel_selector, desc=channel_description:
            self._add_instrumentation_signal_definition(
                controller, str(ch.currentData() or ""), desc.text(),
            )
        )
        layout.addRow(add_signal)


        layout.addRow(QLabel("Revise an existing physical carrier route", self))
        revise_kind = QComboBox(self)
        revise_kind.addItem("Cable core", CarrierKind.CABLE_CORE.value)
        revise_kind.addItem("Panel wire / jumper", CarrierKind.PANEL_WIRE.value)
        revise_id, revise_path = QComboBox(self), QLineEdit("", self)
        revise_id.setObjectName("ExistingPhysicalCarrierSelector")
        revise_id.setMinimumContentsLength(28)
        try:
            route_inventory = controller.application.read_instrumentation_wiring()
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            route_inventory = None
            revise_id.addItem(f"Carrier inventory unavailable: {exc}", None)

        def populate_carrier_choices(_index: int = 0) -> None:
            revise_id.clear()
            if route_inventory is None:
                revise_id.addItem("Carrier inventory unavailable", None)
                return
            if revise_kind.currentData() == CarrierKind.CABLE_CORE.value:
                for record in route_inventory.cores:
                    if record.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                        continue
                    cable = next(
                        (item for item in route_inventory.cables if item.get("id") == record.get("cable_id")),
                        {},
                    )
                    label = (
                        f"{cable.get('tag', record.get('cable_id', 'Cable'))} / "
                        f"Core {record.get('core_number', '?')} / "
                        f"{record.get('core_tag') or record.get('id')} "
                        f"[{record.get('lifecycle_status', 'PLANNED')}]"
                    )
                    revise_id.addItem(label, record.get("id"))
            else:
                for record in route_inventory.panel_wires:
                    if record.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                        continue
                    revise_id.addItem(
                        f"Panel wire {record.get('tag', record.get('id'))} / {record.get('id')} "
                        f"[{record.get('lifecycle_status', 'PLANNED')}]",
                        record.get("id"),
                    )

        revise_kind.currentIndexChanged.connect(populate_carrier_choices)
        populate_carrier_choices()
        revise_path.setPlaceholderText(
            "equipment_id|role|designation|point_id; intermediate; destination"
        )
        revise_path.setToolTip(
            "Enter the complete ordered route. Existing stable carrier identity is selected above; "
            "unchanged physical segments retain their hop IDs."
        )
        layout.addRow("Carrier type", revise_kind)
        layout.addRow("Existing carrier", revise_id)
        layout.addRow("Revised ordered terminal path", revise_path)
        revise_route = QPushButton("Revise Existing Route", self)
        revise_route.setObjectName("RevisePhysicalCarrierRoute")
        revise_route.setEnabled(revise_id.count() > 0 and revise_id.currentData() is not None)
        revise_id.currentIndexChanged.connect(
            lambda _=0: revise_route.setEnabled(revise_id.currentData() is not None)
        )
        revise_kind.currentIndexChanged.connect(
            lambda _=0: revise_route.setEnabled(revise_id.currentData() is not None)
        )
        revise_route.clicked.connect(
            lambda _=False, kind=revise_kind, cid=revise_id, path=revise_path:
            self._revise_physical_carrier_route(
                controller, str(kind.currentData()), str(cid.currentData() or ""), path.text(),
            )
        )
        layout.addRow(revise_route)

        retire_carrier = QPushButton("Retire Selected Physical Carrier", self)
        retire_carrier.setObjectName("RetirePhysicalCarrier")
        retire_carrier.setEnabled(revise_id.currentData() is not None)
        revise_id.currentIndexChanged.connect(
            lambda _=0: retire_carrier.setEnabled(revise_id.currentData() is not None)
        )
        revise_kind.currentIndexChanged.connect(
            lambda _=0: retire_carrier.setEnabled(revise_id.currentData() is not None)
        )
        retire_carrier.setToolTip(
            "Retirement preserves carrier and hop history. Active signal bindings must be "
            "explicitly reconciled before retirement can proceed."
        )
        retire_carrier.clicked.connect(
            lambda _=False, kind=revise_kind, cid=revise_id:
            self._retire_physical_carrier(
                controller, str(kind.currentData()), str(cid.currentData() or ""),
            )
        )
        layout.addRow(retire_carrier)

        binding_selector = QComboBox(self)
        binding_selector.setObjectName("SignalCarrierBindingSelector")

        def populate_binding_choices(_index: int = 0) -> None:
            binding_selector.clear()
            try:
                current_inventory = controller.application.read_instrumentation_wiring()
            except (AttributeError, RuntimeError, TypeError, ValueError):
                return
            selected_kind = revise_kind.currentData()
            selected_carrier = revise_id.currentData()
            for binding in current_inventory.signal_bindings:
                if (binding.get("carrier_kind") == selected_kind
                        and binding.get("carrier_id") == selected_carrier):
                    binding_selector.addItem(
                        f"{binding.get('signal_id', 'Signal')} / {binding.get('id')}",
                        binding.get("id"),
                    )

        revise_id.currentIndexChanged.connect(populate_binding_choices)
        revise_kind.currentIndexChanged.connect(populate_binding_choices)
        populate_binding_choices()
        remove_binding = QPushButton("Remove Selected Signal-to-Carrier Binding", self)
        remove_binding.setObjectName("RemoveSignalCarrierBinding")
        remove_binding.setEnabled(binding_selector.currentData() is not None)
        binding_selector.currentIndexChanged.connect(
            lambda _=0: remove_binding.setEnabled(binding_selector.currentData() is not None)
        )
        def remove_selected_binding(_checked: bool = False) -> None:
            binding_id = str(binding_selector.currentData() or "")
            if not binding_id:
                return
            self._remove_signal_carrier_binding(controller, binding_id)
            populate_binding_choices()

        remove_binding.clicked.connect(remove_selected_binding)
        layout.addRow("Signal carrier bindings (explicit reconciliation)", binding_selector)
        layout.addRow(remove_binding)

        signal_to_carrier = QComboBox(self)
        signal_to_carrier.setObjectName("InstrumentationSignalForCarrierSelector")
        try:
            signal_inventory = controller.application.read_instrumentation_wiring()
        except (AttributeError, RuntimeError, TypeError, ValueError):
            signal_inventory = None
        if signal_inventory is not None:
            for signal in signal_inventory.signals:
                signal_to_carrier.addItem(
                    f"{signal.get('tag', signal.get('id'))} / {signal.get('id')} — "
                    f"{signal.get('description', '')}", signal.get("id")
                )
        if signal_to_carrier.count() == 0:
            signal_to_carrier.addItem("No logical signal definitions", None)
        carrier_direction = QComboBox(self)
        carrier_direction.setObjectName("InstrumentationCarrierDirection")
        for direction in ("SOURCE_TO_SINK", "SINK_TO_SOURCE", "BIDIRECTIONAL"):
            carrier_direction.addItem(direction, direction)
        bind_signal = QPushButton("Bind Signal to Selected Physical Carrier", self)
        bind_signal.setObjectName("BindInstrumentationSignalCarrier")
        bind_signal.setEnabled(
            signal_to_carrier.currentData() is not None and revise_id.currentData() is not None
        )
        def refresh_signal_binding_enabled(_index: int = 0) -> None:
            bind_signal.setEnabled(
                signal_to_carrier.currentData() is not None
                and revise_id.currentData() is not None
            )
        signal_to_carrier.currentIndexChanged.connect(refresh_signal_binding_enabled)
        revise_id.currentIndexChanged.connect(refresh_signal_binding_enabled)
        revise_kind.currentIndexChanged.connect(refresh_signal_binding_enabled)
        bind_signal.clicked.connect(
            lambda _=False, signal=signal_to_carrier, kind=revise_kind,
            carrier=revise_id, direction=carrier_direction:
            self._bind_instrumentation_signal_carrier(
                controller, str(signal.currentData() or ""),
                str(kind.currentData() or ""), str(carrier.currentData() or ""),
                str(direction.currentData() or ""),
            )
        )
        layout.addRow("Logical signal", signal_to_carrier)
        layout.addRow("Carrier direction", carrier_direction)
        layout.addRow(bind_signal)

        # A Protection consumer is selected from the active project binding
        # authority; the physical sink is independently selected from the
        # canonical terminal-point inventory.
        layout.addRow(QLabel("Bind logical signal to Protection input", self))
        protection_signal = QComboBox(self)
        protection_signal.setObjectName("ProtectionEndpointSignalSelector")
        for signal in (() if signal_inventory is None else signal_inventory.signals):
            protection_signal.addItem(
                f"{signal.get('tag', signal.get('id'))} / {signal.get('id')}",
                signal.get("id"),
            )
        if protection_signal.count() == 0:
            protection_signal.addItem("No logical signal definitions", None)
        protection_input = QComboBox(self)
        protection_input.setObjectName("ProtectionMeasurementBindingSelector")
        try:
            protection_bindings = controller.application.read_protection_measurement_bindings()
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            protection_bindings = ()
            protection_input.addItem(f"Protection input inventory unavailable: {exc}", None)
        for item in protection_bindings:
            protection_input.addItem(
                f"{item.protection_element_id} / {item.relay_input_id} "
                f"· channel {item.channel_id} · binding {item.binding_id}",
                item.binding_id,
            )
        if protection_input.count() == 0:
            protection_input.addItem("No configured Protection measurement inputs", None)
        protection_sink = QComboBox(self)
        protection_sink.setObjectName("ProtectionPhysicalSinkTerminalSelector")
        if signal_inventory is not None:
            blocks_by_id = {str(item.get("id")): item for item in signal_inventory.terminal_blocks}
            for point in signal_inventory.terminal_points:
                if point.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                    continue
                block = blocks_by_id.get(str(point.get("terminal_block_id")), {})
                if block.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                    continue
                protection_sink.addItem(
                    f"{block.get('tag', block.get('id'))} / {point.get('terminal_number')} "
                    f"({point.get('designation')}) · {point.get('id')}",
                    point.get("id"),
                )
        if protection_sink.count() == 0:
            protection_sink.addItem("No active terminal points", None)
        protection_direction = QComboBox(self)
        protection_direction.setObjectName("ProtectionEndpointDirection")
        for direction in ("SOURCE_TO_SINK", "SINK_TO_SOURCE", "BIDIRECTIONAL"):
            protection_direction.addItem(direction, direction)
        bind_protection_endpoint = QPushButton("Create Protection Signal Endpoint Binding", self)
        bind_protection_endpoint.setObjectName("CreateProtectionSignalEndpointBinding")
        bind_protection_endpoint.setEnabled(
            protection_signal.currentData() is not None
            and protection_input.currentData() is not None
            and protection_sink.currentData() is not None
        )
        def refresh_protection_endpoint_enabled(_index: int = 0) -> None:
            bind_protection_endpoint.setEnabled(
                protection_signal.currentData() is not None
                and protection_input.currentData() is not None
                and protection_sink.currentData() is not None
            )
        protection_signal.currentIndexChanged.connect(refresh_protection_endpoint_enabled)
        protection_input.currentIndexChanged.connect(refresh_protection_endpoint_enabled)
        protection_sink.currentIndexChanged.connect(refresh_protection_endpoint_enabled)
        bind_protection_endpoint.clicked.connect(
            lambda _=False, signal=protection_signal, consumer=protection_input,
            sink=protection_sink, direction=protection_direction:
            self._bind_signal_to_protection_input(
                controller, str(signal.currentData() or ""),
                str(consumer.currentData() or ""), str(sink.currentData() or ""),
                str(direction.currentData() or ""),
            )
        )
        layout.addRow("Logical signal", protection_signal)
        layout.addRow("Configured Protection input", protection_input)
        layout.addRow("Physical sink terminal", protection_sink)
        layout.addRow("Signal direction", protection_direction)
        layout.addRow(bind_protection_endpoint)

        # Control destinations come only from the active Control read model:
        # action identity, component identity and declared input name.
        layout.addRow(QLabel("Bind logical signal to Control input", self))
        control_signal = QComboBox(self)
        control_signal.setObjectName("ControlEndpointSignalSelector")
        for signal in (() if signal_inventory is None else signal_inventory.signals):
            control_signal.addItem(
                f"{signal.get('tag', signal.get('id'))} / {signal.get('id')}",
                signal.get("id"),
            )
        if control_signal.count() == 0:
            control_signal.addItem("No logical signal definitions", None)
        control_action = QComboBox(self)
        control_action.setObjectName("ControlEndpointActionSelector")
        control_component = QComboBox(self)
        control_component.setObjectName("ControlEndpointComponentSelector")
        control_input = QComboBox(self)
        control_input.setObjectName("ControlEndpointInputSelector")
        control_control_read = None
        try:
            control_control_read = controller.application.read_control()
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            control_action.addItem(f"Control read model unavailable: {exc}", None)
        if control_control_read is not None:
            for action in control_control_read.action_bindings:
                control_action.addItem(
                    f"{action.control_id} · {action.target_type}/{action.target_id} · {action.action}",
                    action.control_id,
                )
        if control_action.count() == 0:
            control_action.addItem("No configured Control action bindings", None)
        control_components = () if control_control_read is None else control_control_read.components
        for component in control_components:
            control_component.addItem(
                f"{component.component_type} / {component.component_id}",
                component.component_id,
            )
        if control_component.count() == 0:
            control_component.addItem("No Control components", None)
        def populate_control_inputs(_index: int = 0) -> None:
            control_input.clear()
            selected_component = str(control_component.currentData() or "")
            selected = tuple(item for item in control_components if item.component_id == selected_component)
            if len(selected) == 1:
                for name in selected[0].inputs:
                    value_type = selected[0].input_signal_types.get(name, "unknown")
                    control_input.addItem(f"{name} · {value_type}", name)
            if control_input.count() == 0:
                control_input.addItem("No declared inputs for selected component", None)
        control_component.currentIndexChanged.connect(populate_control_inputs)
        populate_control_inputs()
        control_sink = QComboBox(self)
        control_sink.setObjectName("ControlPhysicalSinkTerminalSelector")
        if signal_inventory is not None:
            blocks_by_id = {str(item.get("id")): item for item in signal_inventory.terminal_blocks}
            for point in signal_inventory.terminal_points:
                if point.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                    continue
                block = blocks_by_id.get(str(point.get("terminal_block_id")), {})
                if block.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                    continue
                control_sink.addItem(
                    f"{block.get('tag', block.get('id'))} / {point.get('terminal_number')} "
                    f"({point.get('designation')}) · {point.get('id')}",
                    point.get("id"),
                )
        if control_sink.count() == 0:
            control_sink.addItem("No active terminal points", None)
        control_direction = QComboBox(self)
        control_direction.setObjectName("ControlEndpointDirection")
        for direction in ("SOURCE_TO_SINK", "SINK_TO_SOURCE", "BIDIRECTIONAL"):
            control_direction.addItem(direction, direction)
        bind_control_endpoint = QPushButton("Create Control Signal Endpoint Binding", self)
        bind_control_endpoint.setObjectName("CreateControlSignalEndpointBinding")
        def refresh_control_endpoint_enabled(_index: int = 0) -> None:
            bind_control_endpoint.setEnabled(
                control_signal.currentData() is not None
                and control_action.currentData() is not None
                and control_component.currentData() is not None
                and control_input.currentData() is not None
                and control_sink.currentData() is not None
            )
        for selector in (control_signal, control_action, control_component, control_input, control_sink):
            selector.currentIndexChanged.connect(refresh_control_endpoint_enabled)
        refresh_control_endpoint_enabled()
        bind_control_endpoint.clicked.connect(
            lambda _=False, signal=control_signal, action=control_action,
            component=control_component, input_selector=control_input,
            sink=control_sink, direction=control_direction:
            self._bind_signal_to_control_input(
                controller, str(signal.currentData() or ""),
                str(action.currentData() or ""), str(component.currentData() or ""),
                str(input_selector.currentData() or ""), str(sink.currentData() or ""),
                str(direction.currentData() or ""),
            )
        )
        layout.addRow("Logical signal", control_signal)
        layout.addRow("Control action identity", control_action)
        layout.addRow("Control component", control_component)
        layout.addRow("Declared component input", control_input)
        layout.addRow("Physical sink terminal", control_sink)
        layout.addRow("Signal direction", control_direction)
        layout.addRow(bind_control_endpoint)

        # Removal is available only for a persisted Control endpoint. The
        # Application removes its exact mapping and endpoint in one transaction.
        control_endpoint_remove = QComboBox(self)
        control_endpoint_remove.setObjectName("ControlEndpointRemovalSelector")
        if signal_inventory is not None:
            for binding in signal_inventory.endpoint_bindings:
                endpoint_data = binding.get("endpoint", {})
                if endpoint_data.get("kind") != SignalEndpointKind.CONTROL_INPUT.value:
                    continue
                control_endpoint_remove.addItem(
                    f"{endpoint_data.get('owner_id')} / {endpoint_data.get('endpoint_id')}."
                    f"{endpoint_data.get('port')} · signal {binding.get('signal_id')} · {binding.get('id')}",
                    binding.get("id"),
                )
        if control_endpoint_remove.count() == 0:
            control_endpoint_remove.addItem("No persisted Control endpoint bindings", None)
        remove_control_endpoint = QPushButton("Remove Control Endpoint and Mapping Atomically", self)
        remove_control_endpoint.setObjectName("RemoveControlSignalEndpointBinding")
        remove_control_endpoint.setEnabled(control_endpoint_remove.currentData() is not None)
        control_endpoint_remove.currentIndexChanged.connect(
            lambda _index=0: remove_control_endpoint.setEnabled(
                control_endpoint_remove.currentData() is not None
            )
        )
        def remove_selected_control_endpoint(_checked: bool = False) -> None:
            binding_id = str(control_endpoint_remove.currentData() or "")
            if not binding_id:
                return
            self._remove_control_signal_endpoint_binding(controller, binding_id)
            control_endpoint_remove.clear()
            try:
                refreshed = controller.application.read_instrumentation_wiring()
            except (AttributeError, RuntimeError, TypeError, ValueError):
                refreshed = None
            if refreshed is not None:
                for binding in refreshed.endpoint_bindings:
                    endpoint_data = binding.get("endpoint", {})
                    if endpoint_data.get("kind") == SignalEndpointKind.CONTROL_INPUT.value:
                        control_endpoint_remove.addItem(
                            f"{endpoint_data.get('owner_id')} / {endpoint_data.get('endpoint_id')}."
                            f"{endpoint_data.get('port')} · signal {binding.get('signal_id')} · {binding.get('id')}",
                            binding.get("id"),
                        )
            if control_endpoint_remove.count() == 0:
                control_endpoint_remove.addItem("No persisted Control endpoint bindings", None)
            remove_control_endpoint.setEnabled(control_endpoint_remove.currentData() is not None)
        remove_control_endpoint.clicked.connect(remove_selected_control_endpoint)
        layout.addRow("Persisted Control endpoints", control_endpoint_remove)
        layout.addRow(remove_control_endpoint)

        control_endpoint_revision = QComboBox(self)
        control_endpoint_revision.setObjectName("ControlEndpointRevisionSelector")
        if signal_inventory is not None:
            for binding in signal_inventory.endpoint_bindings:
                endpoint_data = binding.get("endpoint", {})
                if endpoint_data.get("kind") == SignalEndpointKind.CONTROL_INPUT.value:
                    control_endpoint_revision.addItem(
                        f"{endpoint_data.get('owner_id')} / {endpoint_data.get('endpoint_id')}."
                        f"{endpoint_data.get('port')} · {binding.get('id')}",
                        binding.get("id"),
                    )
        if control_endpoint_revision.count() == 0:
            control_endpoint_revision.addItem("No Control endpoints available to revise", None)
        replacement_sink = QComboBox(self)
        replacement_sink.setObjectName("ControlEndpointReplacementTerminalSelector")
        if signal_inventory is not None:
            blocks_by_id = {str(item.get("id")): item for item in signal_inventory.terminal_blocks}
            for point in signal_inventory.terminal_points:
                if point.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                    continue
                block = blocks_by_id.get(str(point.get("terminal_block_id")))
                if block is None or block.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                    continue
                replacement_sink.addItem(
                    f"{block.get('tag', block.get('id'))} / {point.get('terminal_number')} "
                    f"({point.get('designation')})",
                    point.get("id"),
                )
        if replacement_sink.count() == 0:
            replacement_sink.addItem("No active terminal points", None)
        revised_direction = QComboBox(self)
        revised_direction.setObjectName("ControlEndpointRevisedDirection")
        for direction in ("SOURCE_TO_SINK", "SINK_TO_SOURCE", "BIDIRECTIONAL"):
            revised_direction.addItem(direction, direction)
        revise_control_endpoint = QPushButton("Revise Control Endpoint Sink / Direction", self)
        revise_control_endpoint.setObjectName("ReviseControlSignalEndpointBinding")
        revise_control_endpoint.setEnabled(
            control_endpoint_revision.currentData() is not None
            and replacement_sink.currentData() is not None
        )
        def refresh_control_endpoint_revision(_index: int = 0) -> None:
            revise_control_endpoint.setEnabled(
                control_endpoint_revision.currentData() is not None
                and replacement_sink.currentData() is not None
            )
        control_endpoint_revision.currentIndexChanged.connect(refresh_control_endpoint_revision)
        replacement_sink.currentIndexChanged.connect(refresh_control_endpoint_revision)
        revise_control_endpoint.clicked.connect(
            lambda _=False, binding=control_endpoint_revision, sink=replacement_sink,
            direction=revised_direction:
            self._revise_control_signal_endpoint_binding(
                controller, str(binding.currentData() or ""),
                str(sink.currentData() or ""), str(direction.currentData() or ""),
            )
        )
        layout.addRow("Control endpoint to revise", control_endpoint_revision)
        layout.addRow("Replacement physical sink terminal", replacement_sink)
        layout.addRow("Revised signal direction", revised_direction)
        layout.addRow(revise_control_endpoint)

        # Protection endpoint lifecycle controls are backed by exact active
        # ProtectionMeasurementBinding identities; endpoint ID is never free text.
        protection_endpoint_rows = []
        try:
            active_protection_bindings = controller.application.read_protection_measurement_bindings()
        except (AttributeError, RuntimeError, TypeError, ValueError):
            active_protection_bindings = ()
        active_protection_keys = {
            (item.protection_element_id, item.binding_id, item.relay_input_id)
            for item in active_protection_bindings
        }
        if signal_inventory is not None:
            for binding in signal_inventory.endpoint_bindings:
                endpoint_data = binding.get("endpoint", {})
                if endpoint_data.get("kind") != SignalEndpointKind.PROTECTION_INPUT.value:
                    continue
                key = (
                    str(endpoint_data.get("owner_id", "")),
                    str(endpoint_data.get("endpoint_id", "")),
                    str(endpoint_data.get("port", "")),
                )
                if key in active_protection_keys:
                    protection_endpoint_rows.append((binding, endpoint_data))

        protection_endpoint_remove = QComboBox(self)
        protection_endpoint_remove.setObjectName("ProtectionEndpointRemovalSelector")
        for binding, endpoint_data in protection_endpoint_rows:
            protection_endpoint_remove.addItem(
                f"{endpoint_data.get('owner_id')} / {endpoint_data.get('port')} "
                f"· binding {endpoint_data.get('endpoint_id')} · {binding.get('id')}",
                binding.get("id"),
            )
        if protection_endpoint_remove.count() == 0:
            protection_endpoint_remove.addItem("No reconciled Protection endpoint bindings", None)
        remove_protection_endpoint = QPushButton("Remove Protection Physical Endpoint", self)
        remove_protection_endpoint.setObjectName("RemoveProtectionSignalEndpointBinding")
        remove_protection_endpoint.setEnabled(protection_endpoint_remove.currentData() is not None)
        protection_endpoint_remove.currentIndexChanged.connect(
            lambda _index=0: remove_protection_endpoint.setEnabled(
                protection_endpoint_remove.currentData() is not None
            )
        )
        remove_protection_endpoint.clicked.connect(
            lambda _=False, selector=protection_endpoint_remove:
            self._remove_protection_signal_endpoint_binding(
                controller, str(selector.currentData() or "")
            )
        )
        layout.addRow("Reconciled Protection endpoints", protection_endpoint_remove)
        layout.addRow(remove_protection_endpoint)

        protection_endpoint_revision = QComboBox(self)
        protection_endpoint_revision.setObjectName("ProtectionEndpointRevisionSelector")
        for binding, endpoint_data in protection_endpoint_rows:
            protection_endpoint_revision.addItem(
                f"{endpoint_data.get('owner_id')} / {endpoint_data.get('port')} "
                f"· binding {endpoint_data.get('endpoint_id')} · {binding.get('id')}",
                binding.get("id"),
            )
        if protection_endpoint_revision.count() == 0:
            protection_endpoint_revision.addItem("No reconciled Protection endpoints to revise", None)
        protection_replacement_sink = QComboBox(self)
        protection_replacement_sink.setObjectName("ProtectionEndpointReplacementTerminalSelector")
        if signal_inventory is not None:
            blocks_by_id = {str(item.get("id")): item for item in signal_inventory.terminal_blocks}
            for point in signal_inventory.terminal_points:
                if point.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                    continue
                block = blocks_by_id.get(str(point.get("terminal_block_id")))
                if block is None or block.get("lifecycle_status", "PLANNED") not in {"PLANNED", "INSTALLED"}:
                    continue
                protection_replacement_sink.addItem(
                    f"{block.get('tag', block.get('id'))} / {point.get('terminal_number')} "
                    f"({point.get('designation')})", point.get("id"),
                )
        if protection_replacement_sink.count() == 0:
            protection_replacement_sink.addItem("No active terminal points", None)
        protection_revised_direction = QComboBox(self)
        protection_revised_direction.setObjectName("ProtectionEndpointRevisedDirection")
        for direction in ("SOURCE_TO_SINK", "SINK_TO_SOURCE", "BIDIRECTIONAL"):
            protection_revised_direction.addItem(direction, direction)
        revise_protection_endpoint = QPushButton("Revise Protection Endpoint Sink / Direction", self)
        revise_protection_endpoint.setObjectName("ReviseProtectionSignalEndpointBinding")
        revise_protection_endpoint.setEnabled(
            protection_endpoint_revision.currentData() is not None
            and protection_replacement_sink.currentData() is not None
        )
        def refresh_protection_endpoint_revision(_index: int = 0) -> None:
            revise_protection_endpoint.setEnabled(
                protection_endpoint_revision.currentData() is not None
                and protection_replacement_sink.currentData() is not None
            )
        protection_endpoint_revision.currentIndexChanged.connect(refresh_protection_endpoint_revision)
        protection_replacement_sink.currentIndexChanged.connect(refresh_protection_endpoint_revision)
        revise_protection_endpoint.clicked.connect(
            lambda _=False, binding=protection_endpoint_revision,
            sink=protection_replacement_sink, direction=protection_revised_direction:
            self._revise_protection_signal_endpoint_binding(
                controller, str(binding.currentData() or ""),
                str(sink.currentData() or ""), str(direction.currentData() or ""),
            )
        )
        layout.addRow("Protection endpoint to revise", protection_endpoint_revision)
        layout.addRow("Replacement physical sink terminal", protection_replacement_sink)
        layout.addRow("Revised signal direction", protection_revised_direction)
        layout.addRow(revise_protection_endpoint)

        # Retired/replaced physical carriers remain visible as immutable history.
        # This selector is intentionally read-only: route and binding mutations
        # are available only for active carriers above.
        history_selector = QComboBox(self)
        history_selector.setObjectName("PhysicalCarrierHistorySelector")
        try:
            history_inventory = controller.application.read_instrumentation_wiring()
        except (AttributeError, RuntimeError, TypeError, ValueError):
            history_inventory = None
        if history_inventory is not None:
            for kind, records in (
                (CarrierKind.CABLE_CORE.value, history_inventory.cores),
                (CarrierKind.PANEL_WIRE.value, history_inventory.panel_wires),
            ):
                for record in records:
                    status = record.get("lifecycle_status", "PLANNED")
                    if status not in {"RETIRED", "REPLACED"}:
                        continue
                    carrier_id = record.get("id", "")
                    hop_count = sum(
                        1 for hop in history_inventory.connection_hops
                        if hop.get("carrier_kind") == kind
                        and hop.get("carrier_id") == carrier_id
                    )
                    revision = record.get("revision", "?")
                    history_selector.addItem(
                        f"{kind} / {carrier_id} [{status}] rev {revision} / {hop_count} hops",
                        carrier_id,
                    )
        if history_selector.count() == 0:
            history_selector.addItem("No retired/replaced physical carriers", None)
        history_selector.setEnabled(False)
        layout.addRow("Physical carrier history (read-only)", history_selector)

        # Read-only projection of actual Control/Protection receivers validated
        # against the active project's canonical MeasurementChannel identities.
        receiver_selector = QComboBox(self)
        receiver_selector.setObjectName("InstrumentationReceiverReconciliation")
        try:
            receiver_rows = controller.application.read_instrumentation_receiver_reconciliation()
        except (AttributeError, RuntimeError, TypeError, ValueError):
            receiver_rows = ()
        for receiver in receiver_rows:
            status = "COMPATIBLE" if receiver.compatible else "INCOMPATIBLE"
            diagnostic = "; ".join(receiver.diagnostics)
            label = (
                f"{receiver.receiver_kind} / {receiver.receiver_id} / "
                f"{receiver.input_id} [{status}]"
            )
            if diagnostic:
                label += f" — {diagnostic}"
            receiver_selector.addItem(label, receiver.receiver_id)
        if receiver_selector.count() == 0:
            receiver_selector.addItem(
                "No mapped Control/Protection consumers for instrumentation signals",
                None,
            )
        receiver_selector.setEnabled(False)
        layout.addRow("Control/Protection compatibility (read-only)", receiver_selector)

        # Logical endpoint bindings remain visible even when their physical
        # carrier route is unresolved, retired or intentionally unbound. This
        # list is informational only; route navigation remains resolved-only.
        endpoint_selector = QComboBox(self)
        endpoint_selector.setObjectName("InstrumentationLogicalEndpointReconciliation")
        endpoint_targets: tuple[dict[str, Any], ...] = ()
        navigator = self._instrumentation_wiring_navigator
        if navigator is not None:
            try:
                endpoint_targets = tuple(navigator.endpoint_reconciliation_targets())
            except (AttributeError, RuntimeError, TypeError, ValueError):
                endpoint_targets = ()
        for target in endpoint_targets:
            status = str(target.get("route_status", "UNRESOLVED")).upper()
            label = (
                f"{target.get('consumer_kind')} / {target.get('consumer_identity')} / "
                f"{target.get('port')} — Signal {target.get('signal_id')} [{status}]"
            )
            endpoint_selector.addItem(label, target)
            diagnostic = "; ".join(target.get("diagnostics", ()))
            endpoint_selector.setItemData(
                endpoint_selector.count() - 1,
                f"Logical endpoint binding {target.get('binding_id')} is retained. "
                f"Physical route: {status}. {diagnostic}".strip(),
                Qt.ItemDataRole.ToolTipRole,
            )
        if endpoint_selector.count() == 0:
            endpoint_selector.addItem("No persisted Control/Protection endpoint bindings", None)
        endpoint_selector.setEnabled(False)
        layout.addRow("Logical consumer endpoints (read-only)", endpoint_selector)

        # Navigation targets come from the same exact endpoint resolver used by
        # SLD route provenance. They are revalidated again on activation.
        navigator = self._instrumentation_wiring_navigator
        navigation_selector = QComboBox(self)
        navigation_selector.setObjectName("InstrumentationConsumerNavigation")
        navigation_targets: list[dict[str, Any]] = []
        if navigator is not None:
            try:
                provenance = navigator.provenance_targets()
                navigation_targets = [
                    dict(target)
                    for entries in provenance.values()
                    for target in entries
                    if isinstance(target, dict)
                ]
            except (AttributeError, RuntimeError, TypeError, ValueError):
                navigation_targets = []
        navigation_targets.sort(key=lambda target: (
            str(target.get("target_editor", "")),
            str(target.get("owner_id", "")),
            str(target.get("port", "")),
            str(target.get("signal_id", "")),
            str(target.get("binding_id", "")),
        ))
        for target in navigation_targets:
            label = str(target.get("label") or "Resolved instrumentation consumer")
            signal_id = str(target.get("signal_id") or "")
            navigation_selector.addItem(f"{label} — Signal {signal_id}", target)
            navigation_selector.setItemData(
                navigation_selector.count() - 1,
                str(target.get("detail") or ""),
                Qt.ItemDataRole.ToolTipRole,
            )
        if navigation_selector.count() == 0:
            navigation_selector.addItem("No resolved physical consumers available", None)
        navigation_selector.setEnabled(bool(navigation_targets))
        layout.addRow("Open resolved consumer", navigation_selector)
        navigate_button = QPushButton("Open Control / Protection Consumer", self)
        navigate_button.setObjectName("NavigateInstrumentationConsumer")
        navigate_button.setEnabled(bool(navigation_targets) and navigator is not None)
        navigation_status = QLabel(
            "Select a resolved consumer and open its owning workspace." if navigation_targets
            else "Navigation requires a current, resolved physical signal path.",
            self,
        )
        navigation_status.setWordWrap(True)
        navigate_button.clicked.connect(
            lambda _=False, combo=navigation_selector, status=navigation_status:
                self._navigate_to_instrumentation_consumer(combo, status)
        )
        layout.addRow(navigate_button)
        layout.addRow(navigation_status)

        offset_x, offset_y = QDoubleSpinBox(self), QDoubleSpinBox(self)
        for control, key in ((offset_x, "offset_x"), (offset_y, "offset_y")):
            control.setRange(-1000000.0, 1000000.0)
            control.setDecimals(2)
            control.setValue(float(values[key]))
        visible = QCheckBox("Show terminal block and point labels", self)
        visible.setChecked(bool(values["visible"]))
        layout.addRow("Offset X", offset_x)
        layout.addRow("Offset Y", offset_y)
        layout.addRow(visible)
        apply_button = QPushButton("Apply Terminal Layout", self)
        apply_button.setObjectName("ApplyTerminalBlockLayout")
        apply_button.clicked.connect(lambda _=False, bid=block_id, ox=offset_x, oy=offset_y, vis=visible:
            self._save_terminal_block_layout(bid, ox.value(), oy.value(), vis.isChecked()))
        reset_button = QPushButton("Reset Terminal Layout", self)
        reset_button.setObjectName("ResetTerminalBlockLayout")
        reset_button.clicked.connect(lambda _=False, bid=block_id: self._reset_terminal_block_layout(bid))
        layout.addRow(apply_button, reset_button)
        return True

    def _navigate_to_instrumentation_consumer(self, selector: QComboBox, status: QLabel) -> None:
        """Revalidate and navigate to the selected canonical Control/Protection consumer."""
        navigator = self._instrumentation_wiring_navigator
        target = selector.currentData()
        if navigator is None or not isinstance(target, dict):
            status.setText("No canonical resolved consumer is selected.")
            return
        try:
            result = navigator.navigate_to_consumer(dict(target))
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            status.setText(f"Consumer navigation failed: {exc}")
            return
        status.setText(str(getattr(result, "message", "Consumer navigation did not return a result.")))
        status.setProperty("role", "validationSuccess" if getattr(result, "success", False) else "validationError")
        try:
            status.style().unpolish(status)
            status.style().polish(status)
        except RuntimeError:
            pass

    def _save_terminal_block_layout(
        self, block_id: str, offset_x: float, offset_y: float, visible: bool,
    ) -> None:
        controller = self._sld_controller
        if controller is None:
            return
        try:
            controller.set_instrumentation_terminal_block_layout(
                block_id, offset_x=offset_x, offset_y=offset_y, visible=visible,
            )
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Terminal layout update rejected: {exc}")
            return
        self._refresh_sld_annotation_controls()

    def _reset_terminal_block_layout(self, block_id: str) -> None:
        controller = self._sld_controller
        if controller is None:
            return
        try:
            controller.clear_instrumentation_terminal_block_layout(block_id)
        except (AttributeError, RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Terminal layout reset rejected: {exc}")
            return
        self._refresh_sld_annotation_controls()

    def _save_sld_annotation(
        self, block_id: str, fields_text: str, visible: bool, offset_x: float, offset_y: float
    ) -> None:
        controller = self._sld_controller
        document = getattr(controller, "active_document", None) if controller is not None else None
        if document is None:
            return
        fields = [value.strip() for value in fields_text.split(",") if value.strip()]
        blocks = [block.to_dict() for block in document.annotation_blocks]
        found = False
        for block in blocks:
            if block["block_id"] == block_id:
                block.update(fields=fields, visible=visible, offset_x=offset_x, offset_y=offset_y)
                found = True
                break
        if not found:
            return
        try:
            controller.set_annotation_blocks(blocks)
        except (RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Annotation update rejected: {exc}")
            return
        self._refresh_sld_annotation_controls()

    def _add_sld_annotation(self, node_id: str) -> None:
        controller = self._sld_controller
        document = getattr(controller, "active_document", None) if controller is not None else None
        if document is None or document.model.get_node_optional(node_id) is None:
            return
        blocks = [block.to_dict() for block in document.annotation_blocks]
        blocks.append({
            "block_id": "annotation-" + uuid4().hex,
            "node_id": node_id,
            "visible": True,
            "fields": ["identity", "type"],
            "offset_x": 70.0,
            "offset_y": -20.0,
        })
        try:
            controller.set_annotation_blocks(blocks)
        except (RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Annotation creation rejected: {exc}")
            return
        self._refresh_sld_annotation_controls()

    def _remove_sld_annotation(self, block_id: str) -> None:
        controller = self._sld_controller
        document = getattr(controller, "active_document", None) if controller is not None else None
        if document is None:
            return
        blocks = [block.to_dict() for block in document.annotation_blocks if block.block_id != block_id]
        try:
            controller.set_annotation_blocks(blocks)
        except (RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Annotation removal rejected: {exc}")
            return
        self._refresh_sld_annotation_controls()

    def configure_parameter(self, parameter_id: str, value: Any) -> Any:
        if self._engineering_editor is None:
            raise RuntimeError("Properties configuration runtime is not bound.")
        target = self.logical_panel.target
        if target is None:
            raise RuntimeError("No projected element is selected.")
        intent = self._engineering_editor.intent_from_projection(target, {parameter_id: value})
        return self._engineering_editor.submit(intent)

    @property
    def target(self) -> Any | None:
        return self.logical_panel.target

    def set_target(self, target: Any | None) -> None:
        self._creation_mode = False
        self._batch_targets = ()
        self._batch_parameters = ()
        if self._batch_table is not None:
            self._batch_table.hide()
        if self._batch_status_label is not None:
            self._batch_status_label.hide()
        if self._batch_apply_button is not None:
            self._batch_apply_button.hide()
        self._scroll_area.show()
        self._action_footer.show()
        self.logical_panel.set_target(target)
        self._ct_secondary_channel_editor.set_target(target)
        self._ct_secondary_circuit_panel.set_target(target)
        self._voltage_transformer_secondary_circuit_panel.set_target(target)
        self._render_projection(target)

    def set_batch_targets(self, targets: tuple[ProjectionState, ...] | list[ProjectionState]) -> None:
        """Render compatible committed equipment as a keyboard-traversable parameter grid."""
        values = tuple(targets)
        if len(values) < 2 or any(not isinstance(item, ProjectionState) for item in values):
            raise ValueError("Batch Inspector requires at least two valid equipment projections.")
        if any(item.identity_kind != "element" for item in values):
            raise ValueError("Batch Inspector supports committed equipment only.")
        if len({item.display_type.strip().lower() for item in values}) != 1:
            raise ValueError("Batch Inspector requires compatible equipment types.")
        self._batch_targets = values
        self._batch_parameters = self._common_batch_parameters(values)
        self.logical_panel.clear_target()
        self._scroll_area.hide()
        self._action_footer.hide()
        if self._batch_status_label is not None:
            mixed = []
            for parameter in self._batch_parameters:
                distinct = {repr(self._parameter_value_for(target, parameter.parameter_id)) for target in values}
                if len(distinct) > 1:
                    mixed.append(parameter.display_name or parameter.parameter_id)
            summary = (
                "Mixed values across selection: " + ", ".join(mixed) + ". Each row retains its own value."
                if mixed else "Selected equipment values are consistent. Edit cells directly; Tab and Shift+Tab move between cells."
            )
            if not self._batch_parameters:
                summary = "No common editable non-topology parameters are available for this selection."
            self._batch_status_label.setText(summary)
            self._batch_status_label.show()
        table = self._batch_table
        if table is None:
            return
        table.clear()
        table.setTabKeyNavigation(True)
        table.setRowCount(len(values))
        table.setColumnCount(1 + len(self._batch_parameters))
        headers = ["Equipment"] + [
            f"{item.display_name or item.parameter_id}" + (f" ({item.unit})" if item.unit else "")
            for item in self._batch_parameters
        ]
        table.setHorizontalHeaderLabels(headers)
        for row, target in enumerate(values):
            display_name = target.labels[0] if target.labels else target.object_id
            identity = QTableWidgetItem(f"{display_name} · {target.object_id}")
            identity.setFlags(identity.flags() & ~Qt.ItemFlag.ItemIsEditable)
            table.setItem(row, 0, identity)
            parameters = {item.parameter_id: item for item in target.engineering_parameters}
            for column, common in enumerate(self._batch_parameters, start=1):
                parameter = parameters[common.parameter_id]
                value = parameter.value
                item = QTableWidgetItem("" if value is None else str(value))
                item.setToolTip(
                    f"{common.display_name or common.parameter_id} · {target.object_id}\n"
                    + ("Mixed values are represented per equipment row." if len({
                        repr(self._parameter_value_for(candidate, common.parameter_id)) for candidate in values
                    }) > 1 else "Tab / Shift+Tab traverses editable cells.")
                )
                table.setItem(row, column, item)
        table.resizeColumnsToContents()
        table.show()
        if self._batch_parameters:
            table.setCurrentCell(0, 1)
            table.setFocus()
        if self._batch_apply_button is not None:
            self._batch_apply_button.setEnabled(bool(self._batch_parameters))
            self._batch_apply_button.show()

    @staticmethod
    def _parameter_value_for(target: ProjectionState, parameter_id: str) -> Any:
        parameter = next((item for item in target.engineering_parameters if item.parameter_id == parameter_id), None)
        return None if parameter is None else parameter.value

    @staticmethod
    def _common_batch_parameters(targets: tuple[ProjectionState, ...]) -> tuple[EngineeringParameterState, ...]:
        first = targets[0]
        common: list[EngineeringParameterState] = []
        for parameter in first.engineering_parameters:
            if not parameter.editable or parameter.derived or not parameter.inspectable or parameter.topology_impact:
                continue
            compatible = True
            for target in targets[1:]:
                candidate = next((item for item in target.engineering_parameters if item.parameter_id == parameter.parameter_id), None)
                if (
                    candidate is None or not candidate.editable or candidate.derived or not candidate.inspectable
                    or candidate.topology_impact or candidate.datatype != parameter.datatype
                    or candidate.choices != parameter.choices
                ):
                    compatible = False
                    break
            if compatible:
                common.append(parameter)
        return tuple(common)

    def _apply_batch_changes(self) -> None:
        if self._engineering_editor is None or self._batch_table is None:
            raise RuntimeError("Batch engineering editor is not bound.")
        changes_by_target: list[dict[str, Any]] = []
        try:
            for row, target in enumerate(self._batch_targets):
                parameter_states = {item.parameter_id: item for item in target.engineering_parameters}
                changes: dict[str, Any] = {}
                for column, common in enumerate(self._batch_parameters, start=1):
                    cell = self._batch_table.item(row, column)
                    raw = "" if cell is None else cell.text().strip()
                    parameter = parameter_states[common.parameter_id]
                    original = "" if parameter.value is None else str(parameter.value)
                    if raw == original:
                        continue
                    if parameter.datatype.lower() in {"bool", "boolean"}:
                        normalized = raw.lower()
                        if normalized not in {"true", "false"}:
                            raise ValueError(f"{target.object_id}: {common.parameter_id} must be true or false.")
                        value = normalized == "true"
                    elif raw == "" and parameter.validation.get("nullable") is True:
                        value = None
                    elif parameter.datatype.lower() == "complex":
                        try:
                            value = complex(raw)
                        except (TypeError, ValueError, OverflowError) as exc:
                            raise ValueError(f"{target.object_id}: {common.parameter_id} must be a complex value.") from exc
                    else:
                        value = EngineeringParameterEditor._coerce_typed_value(
                            parameter.datatype, raw, common.parameter_id, parameter.validation
                        )
                    if value != parameter.value:
                        changes[common.parameter_id] = value
                changes_by_target.append(changes)
            if not any(changes_by_target):
                if self._batch_status_label is not None:
                    self._batch_status_label.setText("No engineering changes to commit.")
                return
            changed_equipment_count = sum(bool(changes) for changes in changes_by_target)
            result = self._engineering_editor.submit_batch_per_target(
                self._batch_targets, tuple(changes_by_target)
            )
        except (ExecutionError, RuntimeError, TypeError, ValueError, KeyError, OverflowError) as exc:
            if self._batch_status_label is not None:
                detail = getattr(exc, "cause", None) or getattr(exc, "__cause__", None) or exc
                self._batch_status_label.setText(
                    f"Batch update rejected; no changes committed: {detail}"
                )
            return
        if not getattr(result, "success", False):
            message = getattr(result, "message", None) or "Batch engineering update was rejected."
            if self._batch_status_label is not None:
                self._batch_status_label.setText(f"Batch update rejected; no changes committed: {message}")
            return
        if self._batch_status_label is not None:
            if changed_equipment_count > 1:
                message = f"Accepted: {changed_equipment_count} equipment updates committed in one atomic batch."
            else:
                message = "Accepted: one equipment update committed."
            self._batch_status_label.setText(message)
        if self._batch_apply_button is not None:
            self._batch_apply_button.setEnabled(False)

    def set_creation_draft(self, draft: CreationDraft | None) -> None:
        if draft is None:
            self._creation_mode = False
            if self.logical_panel.target is None:
                self._render_projection(None)
            return
        self._creation_mode = True
        self.logical_panel.clear_target()
        self._render_creation_draft(draft)


    def clear_target(self) -> None:
        self._batch_targets = ()
        self._batch_parameters = ()
        if self._batch_table is not None:
            self._batch_table.hide()
        if self._batch_status_label is not None:
            self._batch_status_label.hide()
        self._scroll_area.show()
        self._action_footer.show()
        self.logical_panel.clear_target()
        if self._creation_context is not None and self._creation_context.draft is not None:
            self._creation_mode = True
            self._render_creation_draft(self._creation_context.draft)
        else:
            self._creation_mode = False
            self._render_projection(None)


    def _render_projection(self, target: ProjectionState | None) -> None:
        self._transformer_configuration_editor.set_target(target)
        self._ct_secondary_channel_editor.set_target(target)
        self._voltage_transformer_secondary_circuit_panel.set_target(target)
        self._clear_parameter_controls()
        if target is None:
            if self._validation_label is not None:
                self._validation_label.setText("Select an element to inspect.")
                self._validation_label.setProperty("role", "validationInfo")
            if self._apply_button is not None:
                if not self._apply_changes_connected:
                    try:
                        self._apply_button.clicked.disconnect(self._place_draft)
                    except (RuntimeError, TypeError):
                        pass
                    self._place_draft_connected = False
                    self._apply_button.clicked.connect(self._apply_changes)
                    self._apply_changes_connected = True
                self._apply_button.setText("Apply / Commit")
                self._apply_button.setProperty("role", "primaryAction")
                self._apply_button.setEnabled(False)
            self._refresh_inspector_tab_order()
            return
        self._parameter_states = {item.parameter_id: item for item in target.engineering_parameters}
        assert self._form_layout is not None
        self._form_layout.addRow(QLabel("Identity", self), QLabel(str(target.object_id), self))
        self._form_layout.addRow(QLabel("Type", self), QLabel(str(target.display_type), self))
        if target.identity_kind in {"terminal_block", "terminal_point", "equipment_terminal", "draft_terminal", "draft_bus_attachment"}:
            status_text = "Read-only canonical inventory"
        else:
            status_text = "Draft" if target.identity_kind == "draft" else str(target.status or "Unknown")
        self._form_layout.addRow(QLabel("Status", self), QLabel(status_text, self))
        if target.identity_kind == "terminal_block":
            terminal_details = (
                ("Tag", target.attributes.get("tag")),
                ("Panel", target.attributes.get("panel_id")),
                ("Location", target.attributes.get("location")),
                ("Declared terminals", target.attributes.get("terminal_count")),
                ("Terminal point IDs", target.attributes.get("terminal_point_ids")),
            )
        elif target.identity_kind == "terminal_point":
            terminal_details = (
                ("Terminal block", target.attributes.get("terminal_block_id")),
                ("Terminal number", target.attributes.get("terminal_number")),
                ("System designation", target.attributes.get("designation")),
                ("Manufacturer designation", target.attributes.get("manufacturer_designation")),
                ("Function", target.attributes.get("function")),
                ("Side", target.attributes.get("side")),
            )
        elif target.identity_kind == "equipment_terminal":
            terminal_details = (
                ("Equipment", target.attributes.get("equipment_name")),
                ("Equipment type", target.attributes.get("equipment_type")),
                ("Terminal role", target.attributes.get("terminal_role")),
                ("Canonical terminal ID", target.attributes.get("terminal_id")),
                ("Phase", target.attributes.get("phase")),
                ("Phase ID", target.attributes.get("phase_id")),
                ("Conductor", target.attributes.get("conductor")),
                ("Conductor ID", target.attributes.get("conductor_id")),
                ("Attached endpoint", target.attributes.get("endpoint_id")),
            )
        elif target.identity_kind == "draft_terminal":
            terminal_details = (
                ("Draft ID", target.attributes.get("draft_id")),
                ("Equipment type", target.attributes.get("equipment_type")),
                ("Terminal role", target.attributes.get("terminal_role")),
                ("Draft terminal reference", target.attributes.get("draft_terminal_reference")),
            )
        elif target.identity_kind == "draft_bus_attachment":
            terminal_details = (
                ("Draft Bus ID", target.attributes.get("draft_id")),
                ("Equipment type", target.attributes.get("equipment_type")),
                ("Bus attachment", target.attributes.get("attachment_id")),
            )
        else:
            terminal_details = ()
        if terminal_details:
            self._form_layout.addRow(QLabel("Terminal Details", self), QLabel("", self))
            for label, value in terminal_details:
                if value is None:
                    continue
                if isinstance(value, (tuple, list)):
                    value = ", ".join(str(item) for item in value)
                self._form_layout.addRow(QLabel(label, self), QLabel(str(value), self))
        if target.identity_kind == "draft":
            self._form_layout.addRow(QLabel("Placement", self), QLabel(str(target.placement), self))
            self._form_layout.addRow(QLabel("Terminals", self), QLabel(", ".join(target.terminal_contract), self))
            if target.endpoint_references:
                self._form_layout.addRow(
                    QLabel("Acquired Endpoints", self),
                    QLabel(", ".join(f"{key}: {value}" for key, value in target.endpoint_references.items()), self),
                )
        if target.connectivity_refs:
            self._form_layout.addRow(QLabel("Connections", self), QLabel(", ".join(map(str, target.connectivity_refs)), self))
        if target.identity_kind not in {"terminal_block", "terminal_point", "equipment_terminal", "draft_terminal", "draft_bus_attachment"}:
            unavailable_count = sum(not item.inspectable for item in target.engineering_parameters)
            self._form_layout.addRow(QLabel("Engineering Parameters", self), QLabel(
                f"{len(target.engineering_parameters)} catalogue parameter(s); "
                f"{unavailable_count} unavailable in the committed read model. Core validation remains authoritative.",
                self,
            ))
            for parameter in target.engineering_parameters:
                control = self._create_parameter_control(parameter)
                self._parameter_controls[parameter.parameter_id] = control
                assert self._form_layout is not None
                self._form_layout.addRow(self._parameter_label(parameter), control)
        if self._validation_label is not None:
            if target.identity_kind in {"terminal_block", "terminal_point", "equipment_terminal"}:
                self._validation_label.setText(
                    "Canonical terminal inventory · read-only projection. "
                    "Core remains authoritative for terminal identity and connectivity."
                )
            else:
                prefix = "Draft" if target.identity_kind == "draft" else target.display_type
                self._validation_label.setText(
                    f"{prefix} {target.object_id} · "
                    + ("DraftNetwork validation is authoritative until Commit Network." if target.identity_kind == "draft"
                       else "Core validation is authoritative on commit.")
                )
        if self._apply_button is not None:
            if self._place_draft_connected:
                try:
                    self._apply_button.clicked.disconnect(self._place_draft)
                except (RuntimeError, TypeError):
                    pass
                self._place_draft_connected = False
            if not self._apply_changes_connected:
                self._apply_button.clicked.connect(self._apply_changes)
                self._apply_changes_connected = True
            terminal_read_only = target.identity_kind in {"terminal_block", "terminal_point", "equipment_terminal"}
            self._apply_button.setText(
                "Read-only" if terminal_read_only
                else "Apply Draft Changes" if target.identity_kind == "draft"
                else "Apply / Commit"
            )
            self._apply_button.setProperty("role", "primaryAction")
            self._apply_button.setEnabled(
                not terminal_read_only
                and any(item.editable and not item.derived for item in target.engineering_parameters)
            )
        self._refresh_inspector_tab_order()

    @staticmethod
    def _draft_required_connection_errors(draft: Any) -> tuple[dict[str, str], ...]:
        """Return identity-bearing commit blockers from a serialized DraftNetwork snapshot."""
        if not isinstance(draft, dict):
            return ()
        equipment = draft.get("equipment", ())
        connections = draft.get("connections", ())
        errors: list[dict[str, str]] = []
        for item in equipment:
            if not isinstance(item, dict):
                continue
            draft_id = str(item.get("draft_id", "")).strip()
            equipment_type = str(item.get("equipment_type", "")).strip().lower()
            display_name = str(item.get("display_name") or equipment_type or draft_id)
            for role in item.get("required_connection_terminals", ()):
                matches = 0
                for connection in connections:
                    if not isinstance(connection, dict):
                        continue
                    for endpoint_name in ("source", "target"):
                        endpoint = connection.get(endpoint_name, {})
                        if (
                            isinstance(endpoint, dict)
                            and endpoint.get("kind") == "terminal"
                            and endpoint.get("scope", "draft") == "draft"
                            and endpoint.get("object_id") == draft_id
                            and str(endpoint.get("equipment_type", "")).strip().lower() == equipment_type
                            and endpoint.get("terminal_role") == role
                        ):
                            matches += 1
                if matches in (0, 1):
                    message = (
                        f"{display_name} — terminal {role!r} is not connected"
                        if matches == 0
                        else ""
                    )
                else:
                    message = f"{display_name} — terminal {role!r} has multiple connections"
                if message:
                    errors.append({
                        "message": message,
                        "object_id": draft_id,
                        "domain": "terminal",
                        "terminal_role": str(role),
                    })
        return tuple(errors)

    def _show_commit_diagnostics(self, diagnostics: Any) -> None:
        widget = getattr(self, "_commit_diagnostics", None)
        if widget is None:
            return
        widget.clear()
        for diagnostic in diagnostics or ():
            if not isinstance(diagnostic, dict):
                continue
            message = str(diagnostic.get("message", "")).strip()
            object_id = str(diagnostic.get("object_id", "")).strip()
            terminal_role = str(diagnostic.get("terminal_role", "")).strip()
            if not message:
                continue
            item = QListWidgetItem(message)
            if object_id and terminal_role and diagnostic.get("domain") == "terminal":
                item.setData(33, (object_id, "DRAFT_TERMINAL", terminal_role))
                item.setData(34, "terminal")
                item.setToolTip("Select to locate this exact draft equipment terminal.")
            else:
                item.setData(33, "")
                item.setData(34, "default")
                item.setToolTip("This diagnostic has no unambiguous navigation target.")
            widget.addItem(item)
        widget.setVisible(widget.count() > 0)

    def _navigate_commit_diagnostic(self, item: Any) -> None:
        if item is None:
            return
        identity = item.data(33)
        if not identity:
            if self._validation_label is not None:
                self._validation_label.setText(
                    "This validation message has no unambiguous draft object to navigate to."
                )
                self._validation_label.setProperty("role", "validationInfo")
            return
        manager = self._sld_selection_manager
        select = getattr(manager, "select_single", None) if manager is not None else None
        if not callable(select):
            if self._validation_label is not None:
                self._validation_label.setText("SLD selection navigation is not currently bound.")
                self._validation_label.setProperty("role", "validationError")
            return
        select(identity, domain=str(item.data(34) or "default"))

    def _refresh_commit_network_action(self, *args: Any) -> None:
        del args
        button = self._commit_network_button
        if button is None or self._engineering_editor is None:
            return
        application = self._application
        try:
            draft = application.read_draft_network() if application is not None else None
        except (RuntimeError, TypeError, ValueError):
            draft = None
        has_draft = bool(draft and (draft.get("equipment") or draft.get("connections")))
        topology_errors = self._draft_required_connection_errors(draft) if has_draft else ()
        button.setEnabled(has_draft and not topology_errors)
        self._show_commit_diagnostics(topology_errors)
        if topology_errors and self._validation_label is not None:
            self._validation_label.setText(
                "Connect required terminals before committing. Select a diagnostic to locate the affected terminal."
            )
            self._validation_label.setProperty("role", "validationError")

    def _commit_network(self) -> None:
        controller = self._creation_controller
        commit = getattr(controller, "commit_network_async", None) if controller is not None else None
        if not callable(commit):
            if self._validation_label is not None:
                self._validation_label.setText("Non-blocking Commit Network action is not bound.")
                self._validation_label.setProperty("role", "validationError")
            return
        try:
            future = commit()
        except (RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(str(exc))
                self._validation_label.setProperty("role", "validationError")
            return
        if self._commit_network_button is not None:
            self._commit_network_button.setEnabled(False)
            self._commit_network_button.setText("Committing Network…")
        if self._validation_label is not None:
            self._validation_label.setText("Validating and committing network in the background…")
            self._validation_label.setProperty("role", "validationInfo")
        future.add_done_callback(self._commit_future_completed.emit)

    def _on_commit_future_completed(self, future: Any) -> None:
        """Present worker completion on the Qt object's owning thread."""
        try:
            result = future.result()
        except ExecutionError as exc:
            self._abort_async_commit()
            cause = exc.cause or exc.__cause__
            reason = str(cause).strip() if cause is not None else ""
            normalized_reason = reason.lower()
            is_expected_draft_validation = (
                exc.code == "COMMAND_EXECUTION_FAILED"
                and isinstance(cause, ValueError)
                and (
                    "draft validation failed:" in normalized_reason
                    or ("empty" in normalized_reason and ("draft" in normalized_reason or "network" in normalized_reason))
                )
            )
            if not is_expected_draft_validation:
                logging.getLogger(__name__).error(
                    "Unexpected DraftNetwork commit execution failure",
                    exc_info=(type(exc), exc, exc.__traceback__),
                )
                message = str(exc)
            else:
                message = reason or "Draft network is not ready to commit. Complete the required connections first."
            if self._validation_label is not None:
                self._validation_label.setText(message)
                self._validation_label.setProperty("role", "validationError")
        except (RuntimeError, TypeError, ValueError) as exc:
            self._abort_async_commit()
            if self._validation_label is not None:
                self._validation_label.setText(str(exc))
                self._validation_label.setProperty("role", "validationError")
        except BaseException as exc:
            self._abort_async_commit()
            logging.getLogger(__name__).exception("DraftNetwork background commit failed")
            if self._validation_label is not None:
                self._validation_label.setText(f"Network commit failed: {exc}")
                self._validation_label.setProperty("role", "validationError")
        else:
            controller = self._creation_controller
            complete = getattr(controller, "complete_network_commit", None) if controller is not None else None
            if callable(complete):
                try:
                    complete(result)
                except BaseException as exc:
                    self._abort_async_commit()
                    if self._validation_label is not None:
                        self._validation_label.setText(f"Network committed, but UI refresh failed: {exc}")
                        self._validation_label.setProperty("role", "validationError")
                    return
            if self._validation_label is not None:
                self._validation_label.setText(
                    getattr(result, "message", "Network commit completed.")
                )
                self._validation_label.setProperty("role", "validationSuccess")
        finally:
            if self._commit_network_button is not None:
                self._commit_network_button.setText("Commit Network")
            self._refresh_commit_network_action()

    def _abort_async_commit(self) -> None:
        controller = self._creation_controller
        abort = getattr(controller, "abort_network_commit", None) if controller is not None else None
        if callable(abort):
            try:
                abort()
            except Exception:
                logging.getLogger(__name__).exception("Failed to release asynchronous commit state")

    def _render_creation_draft(self, draft: CreationDraft) -> None:
        self._transformer_configuration_editor.set_target(None)
        self._ct_secondary_channel_editor.set_target(None)
        self._voltage_transformer_secondary_circuit_panel.set_target(None)
        self._clear_parameter_controls()
        assert self._form_layout is not None
        for definition in draft.parameter_schema:
            control = self._create_creation_control(definition, draft.values.get(definition.parameter_id))
            self._parameter_controls[definition.parameter_id] = control
            self._form_layout.addRow(
                QLabel(
                    (f"{definition.display_name} *" if definition.required_before_create else definition.display_name) + (f" ({definition.unit})" if definition.unit else ""),
                    self,
                ),
                control,
            )
        errors = draft.validation_state.get("configuration", ())
        if self._validation_label is not None:
            self._validation_label.setText(
                f"Creating {draft.equipment_type}: " +
                ("Configuration complete." if draft.configuration_complete else "; ".join(errors))
            )
            self._validation_label.setProperty(
                "role",
                "validationSuccess" if draft.configuration_complete else "validationError",
            )
            try:
                self._validation_label.style().unpolish(self._validation_label)
                self._validation_label.style().polish(self._validation_label)
            except Exception:
                pass
        if self._apply_button is not None:
            self._apply_button.setText("Place Draft Equipment")
            self._apply_button.setProperty("role", "draftPlacementAction")
            # DraftNetwork accepts valid position-first authoring state.
            # Engineering completeness is validated at the explicit Commit
            # Network boundary, not as a prerequisite for draft placement.
            self._apply_button.setEnabled(draft.placement_position is not None)
            if self._apply_changes_connected:
                try:
                    self._apply_button.clicked.disconnect(self._apply_changes)
                except (RuntimeError, TypeError):
                    pass
                self._apply_changes_connected = False
            if not self._place_draft_connected:
                self._apply_button.clicked.connect(self._place_draft)
                self._place_draft_connected = True
        self._refresh_inspector_tab_order()

    def _place_draft(self) -> None:
        if not self._creation_mode or self._creation_context is None:
            return
        controller = self._creation_controller
        commit = getattr(controller, "place_creation_draft", None) if controller is not None else None
        if not callable(commit):
            if self._validation_label is not None:
                self._validation_label.setText("Draft placement runtime is not bound.")
            return
        try:
            committed = bool(commit())
        except (RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(str(exc))
            return
        if committed:
            self._creation_mode = False
            if self._apply_button is not None:
                if self._place_draft_connected:
                    try:
                        self._apply_button.clicked.disconnect(self._place_draft)
                    except (RuntimeError, TypeError):
                        pass
                    self._place_draft_connected = False
                if not self._apply_changes_connected:
                    self._apply_button.clicked.connect(self._apply_changes)
                    self._apply_changes_connected = True
                self._apply_button.setEnabled(False)
                self._apply_button.setText("Apply Draft Changes")
            target = self.logical_panel.target
            if target is not None:
                self._render_projection(target)

    def _create_creation_control(self, definition: Any, value: Any) -> QWidget:
        datatype = str(definition.datatype).strip().lower()
        if definition.derived or not definition.editable:
            return QLabel(self._display_value(value), self)
        if datatype in {"float", "number"}:
            control = QDoubleSpinBox(self)
            control.setDecimals(6)
            control.setRange(
                float(definition.minimum if definition.minimum is not None else -1.0e15),
                float(definition.maximum if definition.maximum is not None else 1.0e15),
            )
            if value is not None:
                control.setValue(float(value))
            control.valueChanged.connect(lambda new_value, pid=definition.parameter_id: self._update_creation_value(pid, float(new_value)))
            return control
        if datatype in {"bool", "boolean"}:
            control = QCheckBox(self)
            control.setChecked(bool(value))
            control.toggled.connect(lambda new_value, pid=definition.parameter_id: self._update_creation_value(pid, bool(new_value)))
            return control
        if datatype == "enum":
            control = QComboBox(self)
            choices = tuple(str(choice) for choice in definition.choices)
            control.addItems(choices)
            if value is not None and str(value) in choices:
                control.setCurrentText(str(value))
            control.currentTextChanged.connect(lambda new_value, pid=definition.parameter_id: self._update_creation_value(pid, str(new_value)))
            return control
        control = QLineEdit(self)
        control.setText("" if value is None else str(value))
        control.textChanged.connect(lambda new_value, pid=definition.parameter_id: self._update_creation_value(pid, new_value))
        return control

    def _update_creation_value(self, parameter_id: str, value: Any) -> None:
        if not self._creation_mode or self._creation_context is None:
            return
        try:
            draft = self._creation_context.update(parameter_id, value)
        except (TypeError, ValueError, KeyError):
            return
        errors = draft.validation_state.get("configuration", ())
        if self._validation_label is not None:
            self._validation_label.setText(
                f"Creating {draft.equipment_type}: " +
                ("Configuration complete." if draft.configuration_complete else "; ".join(errors))
            )

    def _on_tool_changed(self, current_tool_id: Any, previous_tool_id: Any) -> None:
        del current_tool_id, previous_tool_id
        if self._creation_context is None:
            return
        draft = self._creation_context.draft
        if draft is None:
            self._creation_mode = False
            if self.logical_panel.target is None:
                self._render_projection(None)
        else:
            self.set_creation_draft(draft)

    def _clear_parameter_controls(self) -> None:
        self._parameter_controls.clear()
        self._parameter_states.clear()
        if self._form_layout is None:
            return
        while self._form_layout.count():
            item = self._form_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _create_parameter_control(self, parameter: EngineeringParameterState) -> QWidget:
        value = parameter.value
        tooltip = self._parameter_tooltip(parameter)
        if not parameter.inspectable:
            control = QLabel("Not available in the Application read model", self)
            control.setToolTip("This canonical creation parameter is not exposed by the committed equipment read model.")
            return control
        if parameter.derived or not parameter.editable:
            control = QLabel(self._display_value(value), self)
            control.setToolTip(tooltip)
            return control
        datatype = str(parameter.datatype).strip().lower()
        if datatype in {"float", "number", "int", "integer"}:
            # An unset numeric value remains visibly unset; the validator
            # constrains edits without coercing an empty value to zero.
            control = QLineEdit(self)
            control.setText("" if value is None else str(value))
            if datatype in {"int", "integer"}:
                validator = QIntValidator(
                    int(parameter.minimum if parameter.minimum is not None else -2147483647),
                    int(parameter.maximum if parameter.maximum is not None else 2147483647),
                    control,
                )
            else:
                validator = QDoubleValidator(control)
                validator.setBottom(float(parameter.minimum if parameter.minimum is not None else -1.0e15))
                validator.setTop(float(parameter.maximum if parameter.maximum is not None else 1.0e15))
            control.setValidator(validator)
            control.setToolTip(tooltip)
            return control
        if datatype in {"bool", "boolean"}:
            control = QCheckBox(self)
            control.setChecked(bool(value))
            control.setToolTip(tooltip)
            return control
        if datatype == "enum":
            control = QComboBox(self)
            choices = tuple(str(choice) for choice in parameter.choices)
            control.addItems(choices)
            if value is not None and str(value) in choices:
                control.setCurrentText(str(value))
            else:
                control.setCurrentIndex(-1)
            control.setToolTip(tooltip)
            return control
        control = QLineEdit(self)
        control.setText("" if value is None else str(value))
        control.setToolTip(tooltip)
        return control

    def _parameter_label(self, parameter: EngineeringParameterState) -> QLabel:
        suffix: list[str] = []
        if parameter.unit:
            suffix.append(str(parameter.unit))
        if parameter.required_before_create:
            suffix.append("required")
        if parameter.derived:
            suffix.append("derived / read-only")
        elif not parameter.editable:
            suffix.append("read-only")
        text = str(parameter.display_name or parameter.parameter_id)
        if suffix:
            text += " (" + ", ".join(suffix) + ")"
        return QLabel(text, self)

    @classmethod
    def _parameter_tooltip(cls, parameter: EngineeringParameterState) -> str:
        details = [cls._validation_text(parameter)]
        if parameter.minimum is not None or parameter.maximum is not None:
            lower = "-∞" if parameter.minimum is None else str(parameter.minimum)
            upper = "∞" if parameter.maximum is None else str(parameter.maximum)
            details.append(f"Allowed range: {lower} to {upper}.")
        if parameter.default_value is not None:
            details.append(f"Catalogue default: {cls._display_value(parameter.default_value)}.")
        if parameter.required_before_create:
            details.append("Required by the canonical creation contract.")
        return " ".join(details)

    @staticmethod
    def _display_value(value: Any) -> str:
        if isinstance(value, bool):
            return "True" if value else "False"
        return "" if value is None else str(value)

    @staticmethod
    def _validation_text(parameter: EngineeringParameterState) -> str:
        if parameter.validation.get("authoritative") == "Core":
            return "Core validation is authoritative."
        return "Presentation metadata only; Core remains authoritative."

    @staticmethod
    def _current_value(parameter: EngineeringParameterState, control: QWidget) -> Any:
        datatype = str(parameter.datatype).strip().lower()
        if datatype in {"float", "number"}:
            if isinstance(control, QLineEdit):
                text = control.text().strip()
                return None if not text else float(text)
            return float(control.value())  # type: ignore[attr-defined]
        if datatype in {"int", "integer"}:
            text = control.text().strip()  # type: ignore[attr-defined]
            return None if not text else int(text)
        if datatype in {"bool", "boolean"}:
            return bool(control.isChecked())  # type: ignore[attr-defined]
        if datatype == "enum":
            return None if control.currentIndex() < 0 else str(control.currentText())  # type: ignore[attr-defined]
        return str(control.text())  # type: ignore[attr-defined]

    def _apply_changes(self) -> None:
        if self._batch_targets:
            self._apply_batch_changes()
            return
        if self._engineering_editor is None:
            raise RuntimeError("Properties configuration runtime is not bound.")
        target = self.logical_panel.target
        if target is None:
            raise RuntimeError("No projected element is selected.")
        changes: dict[str, Any] = {}
        try:
            for parameter_id, parameter in self._parameter_states.items():
                if parameter.derived or not parameter.editable or not parameter.inspectable:
                    continue
                value = self._current_value(parameter, self._parameter_controls[parameter_id])
                if value != parameter.value:
                    changes[parameter_id] = value
        except (TypeError, ValueError, OverflowError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Invalid engineering value: {exc}")
            return
        if not changes:
            if self._validation_label is not None:
                self._validation_label.setText("No engineering changes to commit.")
            return
        try:
            intent = self._engineering_editor.intent_from_projection(target, changes)
            result = self._engineering_editor.submit(intent)
        except (RuntimeError, TypeError, ValueError) as exc:
            if self._validation_label is not None:
                self._validation_label.setText(f"Engineering update rejected: {exc}")
            # Rebuild from the panel's current projection, not the target
            # captured before submission: selection may have changed while the
            # Application command was being handled.
            self._render_projection(self.logical_panel.target)
            return

        if not getattr(result, "success", False):
            message = getattr(result, "message", None) or "Engineering update was rejected."
            if self._validation_label is not None:
                self._validation_label.setText(f"Engineering update rejected: {message}")
            # The command failed, so DraftChanged is not authoritative evidence
            # of a mutation. Restore the currently selected projection; never
            # resurrect a previous target after a selection transition.
            self._render_projection(self.logical_panel.target)
            return

        if self._apply_button is not None:
            self._apply_button.setEnabled(False)
        if self._validation_label is not None:
            # Application events are published synchronously by execute(); the
            # projection coordinator may already have refreshed this panel.
            # Do not overwrite that completed refresh with a misleading
            # "waiting" status after control returns from the command path.
            self._validation_label.setText("Engineering update accepted.")


PROJECT_PANEL = PanelSpec(panel_id="project", title="Project Explorer", metadata={"minimum_width": 230})
EQUIPMENT_PANEL = PanelSpec(panel_id="equipment", title="Equipment Browser", metadata={"minimum_width": 230})
PROPERTIES_PANEL = PanelSpec(panel_id="properties", title="Properties", metadata={"minimum_width": 300})
ELEMENT_LIST_PANEL = PanelSpec(panel_id="element_list", title="Element List", metadata={"minimum_height": 180})
MESSAGES_PANEL = PanelSpec(panel_id="messages", title="Messages / Events", metadata={"minimum_height": 150})
STUDY_CASES_PANEL = PanelSpec(panel_id="study_cases", title="Study Cases", metadata={"minimum_height": 150})

DEFAULT_PANEL_SPECS: tuple[PanelSpec, ...] = (
    PROJECT_PANEL,
    EQUIPMENT_PANEL,
    PROPERTIES_PANEL,
    ELEMENT_LIST_PANEL,
    MESSAGES_PANEL,
    STUDY_CASES_PANEL,
)

_PANEL_WIDGET_FACTORIES: dict[str, Callable[[QWidget | None], QWidget]] = {
    "project": ProjectPanelWidget,
    "equipment": EquipmentPanelWidget,
    "properties": PropertiesPanelWidget,
    "element_list": ElementListPanelWidget,
    "messages": MessagesPanelWidget,
    "study_cases": StudyCasesPanelWidget,
}


def create_panel_widget(panel_id: str, parent: QWidget | None = None) -> QWidget:
    factory = _PANEL_WIDGET_FACTORIES.get(panel_id)
    if factory is None:
        raise KeyError(f"Unknown default panel ID: {panel_id!r}")
    return factory(parent)


def panel_spec_with_widget(spec: PanelSpec) -> PanelSpec:
    return PanelSpec(
        panel_id=spec.panel_id,
        title=spec.title,
        widget=create_panel_widget(spec.panel_id),
        closable=spec.closable,
        movable=spec.movable,
        floatable=spec.floatable,
        metadata=dict(spec.metadata),
    )


def default_panel_specs() -> tuple[PanelSpec, ...]:
    return DEFAULT_PANEL_SPECS


def default_panel_ids() -> tuple[str, ...]:
    return tuple(spec.panel_id for spec in DEFAULT_PANEL_SPECS)


def compose_default_panel_specs() -> tuple[PanelSpec, ...]:
    return tuple(panel_spec_with_widget(spec) for spec in DEFAULT_PANEL_SPECS)


def validate_default_panel_ids() -> tuple[str, ...]:
    ids = default_panel_ids()
    if len(ids) != 6 or len(set(ids)) != 6:
        raise RuntimeError("Default panel IDs must be unique and complete.")
    return ids


__all__ = [
    "ProjectPanelWidget",
    "EquipmentPanelWidget",
    "PropertiesPanelWidget",
    "TransformerConfigurationEditor",
    "CTSecondaryChannelEditor",
    "VoltageTransformerSecondaryCircuitPanel",
    "ElementListPanelWidget",
    "MessagesPanelWidget",
    "StudyCasesPanelWidget",
    "PROJECT_PANEL",
    "EQUIPMENT_PANEL",
    "PROPERTIES_PANEL",
    "ELEMENT_LIST_PANEL",
    "MESSAGES_PANEL",
    "STUDY_CASES_PANEL",
    "DEFAULT_PANEL_SPECS",
    "create_panel_widget",
    "panel_spec_with_widget",
    "default_panel_specs",
    "default_panel_ids",
    "compose_default_panel_specs",
    "validate_default_panel_ids",
]
