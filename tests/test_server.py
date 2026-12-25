"""Tests for ignition-mcp-server."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ignition_mcp_server.parsers import alarms, named_queries, scripts, tags, udts, views
from ignition_mcp_server.project_source import (
    DirectoryProjectSource,
    ZipProjectSource,
    open_project,
)

FIXTURES = Path(__file__).parent / "fixtures"
DIR_PROJECT = FIXTURES / "sample-project"
ZIP_PROJECT = FIXTURES / "sample-project.zip"


@pytest.fixture(autouse=True)
def _clear_cache():
    """Clear the open_project LRU cache between tests."""
    open_project.cache_clear()


# ── Project Source ──────────────────────────────────────────


class TestProjectSource:
    def test_open_directory(self):
        src = open_project(str(DIR_PROJECT))
        assert isinstance(src, DirectoryProjectSource)

    def test_open_zip(self):
        src = open_project(str(ZIP_PROJECT))
        assert isinstance(src, ZipProjectSource)

    def test_project_info_matches(self):
        dir_info = open_project(str(DIR_PROJECT)).project_info()
        zip_info = open_project(str(ZIP_PROJECT)).project_info()
        assert dir_info == zip_info
        assert dir_info["title"] == "Sample Project"

    def test_list_resources_views(self):
        for path in (DIR_PROJECT, ZIP_PROJECT):
            src = open_project(str(path))
            result = src.list_resources("com.inductiveautomation.perspective", "views")
            assert "Overview" in result
            assert "Screens/MotorDetail" in result

    def test_list_resources_scripts(self):
        for path in (DIR_PROJECT, ZIP_PROJECT):
            src = open_project(str(path))
            result = src.list_resources("ignition", "script-python")
            assert "utils" in result
            assert "alarmHandler" in result

    def test_not_found(self):
        with pytest.raises(FileNotFoundError):
            open_project("/nonexistent/path")

    def test_no_project_json(self, tmp_path):
        (tmp_path / "empty").mkdir()
        with pytest.raises(FileNotFoundError):
            open_project(str(tmp_path / "empty"))

    def test_cache_returns_same_instance(self):
        a = open_project(str(DIR_PROJECT))
        b = open_project(str(DIR_PROJECT))
        assert a is b

    def test_zip_context_manager(self):
        with ZipProjectSource(ZIP_PROJECT) as src:
            info = src.project_info()
            assert info["title"] == "Sample Project"


# ── Tags ────────────────────────────────────────────────────


class TestTags:
    @pytest.fixture
    def source(self):
        return open_project(str(DIR_PROJECT))

    def test_root_tags(self, source):
        result = tags.parse_tags(source)
        names = [t["name"] for t in result]
        assert "Conveyors" in names
        assert "SystemClock" in names
        assert "Motor_UDT" in names

    def test_folder_has_child_count(self, source):
        result = tags.parse_tags(source)
        conveyors = next(t for t in result if t["name"] == "Conveyors")
        assert conveyors["tagType"] == "Folder"
        assert conveyors["childCount"] == 2

    def test_path_filter(self, source):
        result = tags.parse_tags(source, "Conveyors/Line1")
        names = [t["name"] for t in result]
        assert "Running" in names
        assert "Speed" in names
        assert "Faulted" in names
        assert len(result) == 3

    def test_path_filter_nonexistent(self, source):
        result = tags.parse_tags(source, "Nonexistent/Path")
        assert result == []

    def test_atomic_tag_fields(self, source):
        result = tags.parse_tags(source, "Conveyors/Line1")
        running = next(t for t in result if t["name"] == "Running")
        assert running["dataType"] == "Boolean"
        assert running["valueSource"] == "opc"

    def test_udt_instance_has_type_id(self, source):
        result = tags.parse_tags(source, "Conveyors")
        instance = next(t for t in result if t["name"] == "Line2_Motor")
        assert instance["typeId"] == "Motor_UDT"

    def test_zip_returns_same(self):
        dir_result = tags.parse_tags(open_project(str(DIR_PROJECT)))
        zip_result = tags.parse_tags(open_project(str(ZIP_PROJECT)))
        assert dir_result == zip_result

    def test_list_tag_providers(self, source):
        result = tags.list_tag_providers(source)
        assert "default" in result
        assert "edge" in result
        assert len(result) == 2

    def test_edge_provider(self, source):
        result = tags.parse_tags(source, provider="edge")
        names = [t["name"] for t in result]
        assert "EdgeTemp" in names

    def test_nonexistent_provider(self, source):
        result = tags.parse_tags(source, provider="nonexistent")
        assert result == []

    def test_opc_item_path_in_summary(self, source):
        result = tags.parse_tags(source, "Conveyors/Line1")
        running = next(t for t in result if t["name"] == "Running")
        assert running["opcItemPath"] == "ns=1;s=[SampleController]Motor_1.Running"
        assert running["opcServer"] == "Rockwell/Allen-Bradley OPC"

    def test_zip_list_tag_providers(self):
        source = open_project(str(ZIP_PROJECT))
        result = tags.list_tag_providers(source)
        assert "default" in result
        assert "edge" in result


# ── Views ───────────────────────────────────────────────────


class TestViews:
    @pytest.fixture
    def source(self):
        return open_project(str(DIR_PROJECT))

    def test_list_views(self, source):
        result = views.list_views(source)
        assert "Overview" in result
        assert "Screens/MotorDetail" in result

    def test_get_view_structure(self, source):
        result = views.get_view(source, "Overview")
        assert result["path"] == "Overview"
        root = result["root"]
        assert root["type"] == "ia.container.flex"
        assert len(root["children"]) == 3

    def test_view_bindings(self, source):
        result = views.get_view(source, "Overview")
        children = result["root"]["children"]
        label = children[0]
        assert len(label["bindings"]) == 1
        assert label["bindings"][0]["type"] == "property"

    def test_view_events(self, source):
        result = views.get_view(source, "Overview")
        button = result["root"]["children"][2]
        assert button["eventCount"] == 1

    def test_zip_returns_same(self):
        dir_result = views.list_views(open_project(str(DIR_PROJECT)))
        zip_result = views.list_views(open_project(str(ZIP_PROJECT)))
        assert dir_result == zip_result


# ── Scripts ─────────────────────────────────────────────────


class TestScripts:
    @pytest.fixture
    def source(self):
        return open_project(str(DIR_PROJECT))

    def test_list_scripts(self, source):
        result = scripts.list_scripts(source)
        names = [s["name"] for s in result]
        assert "utils" in names
        assert "alarmHandler" in names

    def test_script_scope(self, source):
        result = scripts.list_scripts(source)
        alarm = next(s for s in result if s["name"] == "alarmHandler")
        assert alarm["scope"] == "gateway"

    def test_get_script_code(self, source):
        result = scripts.get_script(source, "ignition/script-python/utils")
        assert "def format_tag_path" in result["code"]
        assert "def read_motor_status" in result["code"]

    def test_get_gateway_script(self, source):
        result = scripts.get_script(source, "ignition/script-python/alarmHandler")
        assert "def handleAlarm" in result["code"]

    def test_zip_returns_same(self):
        dir_result = scripts.list_scripts(open_project(str(DIR_PROJECT)))
        zip_result = scripts.list_scripts(open_project(str(ZIP_PROJECT)))
        assert dir_result == zip_result


# ── UDTs ────────────────────────────────────────────────────


class TestUDTs:
    @pytest.fixture
    def source(self):
        return open_project(str(DIR_PROJECT))

    def test_list_udts(self, source):
        result = udts.list_udts(source)
        assert "Motor_UDT" in result
        assert "Valve_UDT" in result
        assert len(result) == 2

    def test_get_all_udts(self, source):
        result = udts.get_udt(source)
        assert len(result) == 2

    def test_get_specific_udt(self, source):
        result = udts.get_udt(source, "Motor_UDT")
        assert len(result) == 1
        motor = result[0]
        assert motor["name"] == "Motor_UDT"
        assert len(motor["members"]) == 3
        member_names = [m["name"] for m in motor["members"]]
        assert "Running" in member_names
        assert "Faulted" in member_names
        assert "Speed_RPM" in member_names

    def test_udt_has_parameters(self, source):
        result = udts.get_udt(source, "Motor_UDT")
        assert "parameters" in result[0]
        assert "MotorName" in result[0]["parameters"]

    def test_udt_has_documentation(self, source):
        result = udts.get_udt(source, "Motor_UDT")
        assert "documentation" in result[0]

    def test_nonexistent_udt(self, source):
        result = udts.get_udt(source, "Nonexistent_UDT")
        assert result == []

    def test_zip_returns_same(self):
        dir_result = udts.get_udt(open_project(str(DIR_PROJECT)))
        zip_result = udts.get_udt(open_project(str(ZIP_PROJECT)))
        assert dir_result == zip_result


# ── Alarms ──────────────────────────────────────────────────


class TestAlarms:
    @pytest.fixture
    def source(self):
        return open_project(str(DIR_PROJECT))

    def test_list_alarms(self, source):
        result = alarms.list_alarms(source)
        assert "MainAlarmPipeline" in result
        assert "EscalationPipeline" in result
        assert len(result) == 2

    def test_get_alarm_structure(self, source):
        result = alarms.get_alarm(source, "MainAlarmPipeline")
        assert result["name"] == "MainAlarmPipeline"
        assert result["enabled"] is True
        assert len(result["stages"]) == 3

    def test_alarm_stage_types(self, source):
        result = alarms.get_alarm(source, "MainAlarmPipeline")
        types = [s["type"] for s in result["stages"]]
        assert types == ["delay", "notification", "notification"]

    def test_alarm_stage_config(self, source):
        result = alarms.get_alarm(source, "MainAlarmPipeline")
        delay = result["stages"][0]
        assert delay["name"] == "Delay"
        assert delay["delaySeconds"] == 30

    def test_alarm_notification_profile(self, source):
        result = alarms.get_alarm(source, "MainAlarmPipeline")
        email = result["stages"][1]
        assert email["notificationProfileName"] == "PlantEmail"

    def test_disabled_pipeline(self, source):
        result = alarms.get_alarm(source, "EscalationPipeline")
        assert result["enabled"] is False
        assert len(result["stages"]) == 1

    def test_zip_returns_same(self):
        dir_result = alarms.list_alarms(open_project(str(DIR_PROJECT)))
        zip_result = alarms.list_alarms(open_project(str(ZIP_PROJECT)))
        assert dir_result == zip_result


# ── Named Queries ───────────────────────────────────────────


class TestNamedQueries:
    @pytest.fixture
    def source(self):
        return open_project(str(DIR_PROJECT))

    def test_list_named_queries(self, source):
        result = named_queries.list_named_queries(source)
        assert "GetActiveFaults" in result
        assert "LogFault" in result
        assert "GetMotorHistory" in result
        assert len(result) == 3

    def test_get_query_structure(self, source):
        result = named_queries.get_named_query(source, "GetActiveFaults")
        assert result["name"] == "GetActiveFaults"
        assert result["database"] == "PlantHistorian"
        assert result["queryType"] == "Query"
        assert "SELECT" in result["query"]

    def test_query_parameters(self, source):
        result = named_queries.get_named_query(source, "GetActiveFaults")
        assert "area" in result["parameters"]
        assert result["parameters"]["area"]["dataType"] == "String"

    def test_update_query_type(self, source):
        result = named_queries.get_named_query(source, "LogFault")
        assert result["queryType"] == "Update"
        assert "INSERT" in result["query"]

    def test_multiple_parameters(self, source):
        result = named_queries.get_named_query(source, "GetMotorHistory")
        params = result["parameters"]
        assert len(params) == 3
        assert "motorName" in params
        assert "startTime" in params
        assert "endTime" in params

    def test_query_description(self, source):
        result = named_queries.get_named_query(source, "GetActiveFaults")
        assert "active faults" in result["description"].lower()

    def test_zip_returns_same(self):
        dir_result = named_queries.list_named_queries(open_project(str(DIR_PROJECT)))
        zip_result = named_queries.list_named_queries(open_project(str(ZIP_PROJECT)))
        assert dir_result == zip_result


# ── Error Handling ──────────────────────────────────────────


class TestErrorHandling:
    def test_get_tags_bad_project(self):
        from ignition_mcp_server.server import get_tags
        result = json.loads(get_tags("/nonexistent/project"))
        assert "error" in result

    def test_get_view_bad_path(self):
        from ignition_mcp_server.server import get_view
        result = json.loads(get_view(str(DIR_PROJECT), "NonexistentView"))
        assert "error" in result

    def test_get_script_bad_path(self):
        from ignition_mcp_server.server import get_script
        result = json.loads(get_script(str(DIR_PROJECT), "nonexistent/path"))
        # Should return empty code, not crash
        assert isinstance(result, dict)

    def test_read_tag_no_gateway(self):
        from ignition_mcp_server import server
        server._gateway = None
        result = json.loads(server.read_tag("[default]test"))
        assert "error" in result
        assert "No gateway configured" in result["error"]

    def test_write_tag_no_gateway(self):
        from ignition_mcp_server import server
        server._gateway = None
        result = json.loads(server.write_tag("[default]test", "123"))
        assert "error" in result

    def test_execute_script_no_gateway(self):
        from ignition_mcp_server import server
        server._gateway = None
        result = json.loads(server.execute_script("x = 1"))
        assert "error" in result

    def test_get_history_no_gateway(self):
        from ignition_mcp_server import server
        server._gateway = None
        result = json.loads(server.get_history("[default]test", "2026-01-01", "2026-01-02"))
        assert "error" in result


# ── Separate Tag Exports ────────────────────────────────────


TAG_EXPORT = {
    "name": "",
    "tagType": "Provider",
    "tags": [
        {"name": "Pumps", "tagType": "Folder", "tags": [
            {"name": "Speed", "tagType": "AtomicTag", "valueSource": "opc",
             "opcItemPath": "ns=1;s=[PLC]P101.Speed"},
        ]},
        {"name": "_types_", "tagType": "Folder", "tags": [
            {"name": "Valve", "tagType": "UdtType", "tags": []},
            {"name": "Motors", "tagType": "Folder", "tags": [
                {"name": "VFD", "tagType": "UdtType", "tags": [
                    {"name": "Hz", "tagType": "AtomicTag", "dataType": "Float4"}]},
            ]},
        ]},
    ],
}


class TestSeparateTagExport:
    """A real project export has no tags folder; tags come from the Tag Browser."""

    @pytest.fixture
    def project(self, tmp_path):
        root = tmp_path / "Plant"
        root.mkdir()
        (root / "project.json").write_text('{"title": "Plant"}')
        return root

    @pytest.fixture
    def export(self, tmp_path):
        f = tmp_path / "elsewhere" / "export.json"
        f.parent.mkdir()
        f.write_text(json.dumps(TAG_EXPORT), encoding="utf-8")
        return f

    def test_no_tags_explains_how_to_export(self, project):
        from ignition_mcp_server.server import get_tags, get_udt, list_udts
        for tool in (get_tags, list_udts, get_udt):
            assert "tags_file" in json.loads(tool(str(project)))["error"]

    def test_explicit_file(self, project, export):
        from ignition_mcp_server.server import get_tags
        result = json.loads(get_tags(str(project), "Pumps", tags_file=str(export)))
        assert [t["name"] for t in result] == ["Speed"]

    def test_nested_udts(self, project, export):
        source = open_project(str(project))
        assert udts.list_udts(source, str(export)) == ["Motors/VFD", "Valve"]
        for name in ("VFD", "Motors/VFD"):
            assert udts.get_udt(source, name, str(export))[0]["members"][0]["name"] == "Hz"

    @pytest.mark.parametrize("name", ["tags.json", "Plant-tags.json", "Plant_tags.json"])
    def test_file_next_to_project(self, project, name):
        (project.parent / name).write_text(json.dumps(TAG_EXPORT), encoding="utf-8")
        source = open_project(str(project))
        assert tags.list_tag_providers(source) == ["default"]
        assert tags.parse_tags(source, "Pumps")[0]["name"] == "Speed"
        assert tags.parse_tags(source, provider="edge") == []

    def test_file_next_to_zip(self, project):
        import zipfile
        z = project.parent / "Site.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.write(project / "project.json", "project.json")
        (project.parent / "Site-tags.json").write_text(json.dumps(TAG_EXPORT), encoding="utf-8")
        assert tags.parse_tags(open_project(str(z)), "Pumps")[0]["name"] == "Speed"

    def test_unrelated_file_is_not_guessed(self, project):
        (project.parent / "other-plant-tags.json").write_text(json.dumps(TAG_EXPORT))
        assert tags.parse_tags(open_project(str(project))) == []

    def test_tags_inside_project_win(self, tmp_path):
        import shutil
        shutil.copytree(DIR_PROJECT, tmp_path / "p")
        (tmp_path / "tags.json").write_text(json.dumps(TAG_EXPORT))
        names = {t["name"] for t in tags.parse_tags(open_project(str(tmp_path / "p")))}
        assert "SystemClock" in names and "Pumps" not in names

    def test_single_folder_export_keeps_its_name(self, project, tmp_path):
        f = tmp_path / "folder.json"
        f.write_text("\ufeff" + json.dumps(TAG_EXPORT["tags"][0]), encoding="utf-8")
        assert tags.parse_tags(open_project(str(project)), "Pumps", tags_file=str(f))

    @pytest.mark.parametrize("content", ["<Tags/>", "{}", "[1, 2]"])
    def test_wrong_file_is_an_error(self, project, tmp_path, content):
        from ignition_mcp_server.server import get_tags
        f = tmp_path / "bad.json"
        f.write_text(content)
        assert "error" in json.loads(get_tags(str(project), tags_file=str(f)))


def test_zip_exported_again_is_reopened(tmp_path):
    import zipfile
    z = tmp_path / "p.zip"
    for title in ("Old", "New project"):
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("project.json", json.dumps({"title": title}))
        assert open_project(str(z)).project_info()["title"] == title
    assert open_project(str(z)) is open_project(str(z))


def test_view_binding_includes_tag_path():
    view = json.dumps(views.get_view(open_project(str(DIR_PROJECT)), "Overview"))
    assert "[default]Conveyors/Line1/Speed" in json.loads(json.dumps(view))


def test_gateway_url_credentials_are_not_leaked():
    from ignition_mcp_server.gateway_client import GatewayClient
    client = GatewayClient("http://admin:p%40ss@127.0.0.1:1/")
    assert client.base_url == "http://127.0.0.1:1"
    assert client._auth == ("admin", "p@ss")
