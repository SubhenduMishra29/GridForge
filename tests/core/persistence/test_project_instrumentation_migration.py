from core.persistence.migration import ProjectPersistenceMigration


def test_project_schema_11_migrates_to_empty_physical_instrumentation_collection():
    migration = ProjectPersistenceMigration()
    payload = {
        "schema": 11,
        "project": {"project_id": "project-01", "name": "Existing project"},
    }

    migrated = migration._project_steps[11].migrate(payload)

    assert migrated["schema"] == 12
    assert migrated["instrumentation"] == {
        "schema": 1,
        "project_id": "project-01",
        "sources": [],
        "installations": [],
    }
    assert payload["schema"] == 11
    assert "instrumentation" not in payload


def test_project_schema_11_preserves_an_explicit_instrumentation_payload():
    migration = ProjectPersistenceMigration()
    instrumentation = {
        "schema": 1,
        "project_id": "project-01",
        "sources": [],
        "installations": [],
    }
    payload = {
        "schema": 11,
        "project": {"project_id": "project-01", "name": "Existing project"},
        "instrumentation": instrumentation,
    }

    migrated = migration._project_steps[11].migrate(payload)

    assert migrated["instrumentation"] == instrumentation
