"""Basic functional tests for pipen-board's Python modules.

These complement the hypothesis property tests under tests/property/ and focus
on exercising the core helpers and HTTP API handlers end to end, offline.
"""

from __future__ import annotations

import asyncio
import base64
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from panpath import PanPath
from slugify import slugify


class _ArgInfo:
    def __init__(self, attrs=None, help="", terms=None):
        self.attrs = dict(attrs or {})
        self.help = help
        self.terms = dict(terms or {})


class _FakeWS:
    def __init__(self):
        self.sent = []
        self.closed = False

    def send(self, msg):
        self.sent.append(msg)

    def close(self):
        self.closed = True


class _AsyncWS:
    def __init__(self, error=None):
        self.sent = []
        self.error = error

    async def send(self, msg):
        if self.error is not None:
            raise self.error
        self.sent.append(msg)


def _args(tmp_path, dev=False, pipeline="pipeline.py:Pipe"):
    return SimpleNamespace(
        port=18521,
        dev=dev,
        workdir=str(tmp_path / "work"),
        schema_dir=PanPath(tmp_path / "schema"),
        pipeline=pipeline,
        pipeline_args=[],
        additional=None,
        loglevel="info",
    )


def _call(app, method, path, **kwargs):
    async def go():
        async with app.test_client() as client:
            resp = await getattr(client, method)(path, **kwargs)
            body = await resp.get_data()
            return resp, body

    return asyncio.run(go())


def _call_json(app, method, path, **kwargs):
    resp, body = _call(app, method, path, **kwargs)
    return resp, json.loads(body)


def _saved_config():
    return {
        "PIPELINE_OPTIONS": {"name": {"value": "PipeName", "default": "PipeName"}},
        "RUNNING_OPTIONS": {
            "Local": {
                "value": {
                    "configfile": {
                        "value": "",
                        "placeholder": "PipeName.config.toml",
                        "changed": False,
                    }
                }
            }
        },
    }


# Package and defaults basics


def test_package_lazy_exports():
    import pipen_board

    assert isinstance(pipen_board.__version__, str)
    assert pipen_board.PipenBoardPlugin is pipen_board.plugin.PipenBoardPlugin
    assert pipen_board.PipenCliBoardPlugin is pipen_board.cli.PipenCliBoardPlugin
    assert isinstance(pipen_board.pipen_board_plugin, pipen_board.PipenBoardPlugin)
    assert pipen_board.defaults.__name__ == "pipen_board.defaults"
    assert pipen_board.quart_app.__name__ == "pipen_board.quart_app"
    try:
        getattr(pipen_board, "does_not_exist")
    except AttributeError as exc:
        assert "does_not_exist" in str(exc)
    else:
        raise AssertionError("expected AttributeError for unknown attribute")


def test_defaults_lazy_quart_types_and_job_status():
    from pipen_board import defaults
    from quart import Quart as PlainQuart

    assert issubclass(defaults.Quart, PlainQuart)
    assert defaults.Quart.json_provider_class is defaults.UnsortedJSONProvider
    assert defaults.UnsortedJSONProvider.sort_keys is False
    assert defaults.JOB_STATUS["0"] == "INIT"
    assert defaults.JOB_STATUS["6"] == "FINISHED"
    assert defaults.JOB_STATUS["7"] == "FAILED"


# data_manager helpers


def test_anno_to_argspec_infers_types():
    import pipen_board.data_manager as dm

    assert dm._anno_to_argspec(None) == {}
    terms = {"a": _ArgInfo(help="first.\nmore"), "b": _ArgInfo()}
    anno = {
        "flag": _ArgInfo({"action": "store_true", "default": False}, "flag.\nhelp"),
        "txt": _ArgInfo({"mline": True, "default": ""}, "text"),
        "num": _ArgInfo({"btype": "int", "default": 5}, "num"),
        "ns": _ArgInfo(
            {"btype": "ns"},
            "ns",
            {"a": _ArgInfo({"btype": "str", "default": "x"})},
        ),
        "lst": _ArgInfo({"action": "append", "default": [1, 2]}, "list"),
        "one": _ArgInfo({"bitype": "int", "action": "append", "default": 3}, "one"),
        "choice": _ArgInfo({"choices": ["a", "b"], "default": "a"}, "choice", terms),
        "mchoice": _ArgInfo({"mchoice": True, "default": ["a"]}, "mchoice", terms),
        "<meta>": _ArgInfo({"btype": "str", "default": "m"}, "meta"),
    }
    spec = dm._anno_to_argspec(anno)

    assert spec["flag"]["type"] == "bool"
    assert spec["flag"]["desc"] == "flag.<br />\nhelp"
    assert spec["flag"]["value"] is False
    assert spec["txt"]["type"] == "text"
    assert spec["num"]["type"] == "int"
    assert spec["num"]["value"] == 5
    assert spec["num"]["default"] == 5
    assert spec["ns"]["type"] == "ns"
    assert spec["ns"]["value"]["a"]["type"] == "str"
    assert spec["ns"]["value"]["a"]["value"] == "x"
    assert spec["lst"]["type"] == "list"
    assert spec["lst"]["itype"] == "int"
    assert spec["one"]["value"] == [3]
    assert spec["one"]["itype"] == "int"
    assert "bitype" not in spec["one"]
    assert spec["choice"]["type"] == "choice"
    assert spec["choice"]["choices"] == ["a", "b"]
    assert spec["mchoice"]["type"] == "mchoice"
    assert spec["mchoice"]["choices_desc"] == ["first.", ""]
    assert "- `a`: first.<br />\nmore" in spec["mchoice"]["desc"]
    assert spec["<meta>"]["order"] == 999


def test_get_default_flattens_namespaces_and_skips_placeholders():
    import pipen_board.data_manager as dm

    plain = {"value": 7}
    assert dm._get_default(plain) == 7
    assert plain["default"] == 7

    placeholder = {"type": "ns", "value": {"<option>": {"value": 1}}}
    assert dm._get_default(placeholder, force_ns=True) == {}

    ns = {
        "type": "ns",
        "value": {"a": {"type": "int", "value": 3}, "<x>": {"value": 1}},
    }
    assert dm._get_default(ns, force_ns=True) == {"a": 3}
    assert ns["value"]["a"]["default"] == 3

    empty = {"type": "ns", "value": None}
    assert dm._get_default(empty, force_ns=True) == {}


def test_proc_to_argspec_hidden_and_start(monkeypatch):
    import pipen_board.data_manager as dm

    anno = {
        "Summary": {"short": "P", "long": "Proc desc"},
        "Input": {"infile": _ArgInfo({"btype": "str", "default": "x"}, "input")},
        "Envs": {"E": _ArgInfo({"btype": "str", "default": "1"}, "env")},
    }
    monkeypatch.setattr(dm, "annotate", lambda cls: anno)
    monkeypatch.setattr(dm, "PIPELINE_OPTIONS", dm.deepcopy(dm.PIPELINE_OPTIONS))

    proc = SimpleNamespace(name="P1", lang="python")
    hidden = dm._proc_to_argspec(proc, is_start=True, hidden=True, order=2)
    assert hidden["hidden"] is True
    assert hidden["is_start"] is True
    assert hidden["order"] == 2
    assert hidden["value"] == {}
    assert "# P\n\nProc desc" in hidden["desc"]

    start = dm._proc_to_argspec(proc, is_start=True, hidden=False, order=1)
    assert start["is_start"] is True
    assert start["value"]["in"]["type"] == "ns"
    assert start["value"]["in"]["value"]["infile"]["value"] == "x"
    assert start["value"]["envs"]["value"]["E"]["value"] == "1"
    assert start["value"]["lang"]["placeholder"] == "python"
    assert start["value"]["lang"]["value"] is None
    assert "plugin_opts" in start["value"]
    assert "scheduler_opts" in start["value"]

    non_start = dm._proc_to_argspec(proc, is_start=False)
    assert "in" not in non_start["value"]


def test_load_additional_local_file_and_template(tmp_path, monkeypatch):
    import pipen_board.data_manager as dm

    base = tmp_path / "addl"
    base.mkdir()
    monkeypatch.setattr(dm, "gettempdir", lambda: str(tmp_path / "tmp"))

    assert asyncio.run(dm._load_additional("")) == {}
    assert asyncio.run(dm._load_additional(None)) == {}

    f = base / "additional.toml"
    f.write_text('[ADDITIONAL_OPTIONS.foo]\ntype = "int"\nvalue = 3\n')
    loaded = asyncio.run(dm._load_additional(str(f)))
    assert loaded["ADDITIONAL_OPTIONS"]["foo"]["value"] == 3
    assert loaded["ADDITIONAL_OPTIONS"]["foo"]["default"] == 3

    tpl = base / "template.toml"
    tpl.write_text('[ADDITIONAL_OPTIONS.bar]\nvalue = "{{ name }}"\n')
    rendered = asyncio.run(dm._load_additional(str(tpl), name="PipeName"))
    assert rendered["ADDITIONAL_OPTIONS"]["bar"]["value"] == "PipeName"
    assert rendered["ADDITIONAL_OPTIONS"]["bar"]["default"] == "PipeName"


# DataManager methods


def test_data_manager_get_config_data_reads_existing_files(tmp_path):
    import pipen_board.data_manager as dm

    workdir = tmp_path / "work"
    workdir.mkdir()
    schema = tmp_path / "schema"
    schema.mkdir()
    cfg = {"PIPELINE_OPTIONS": {"name": {"value": "W"}}}
    (workdir / "cfg.json").write_text(json.dumps(cfg))
    schema_cfg = {"PIPELINE_OPTIONS": {"name": {"value": "S", "default": "D"}}}
    (schema / "schema.json").write_text(json.dumps(schema_cfg))

    manager = dm.DataManager()
    args = SimpleNamespace(workdir=str(workdir), schema_dir=PanPath(schema), dev=False)
    asyncio.run(manager._get_config_data(args, "cfg.json"))
    assert manager._config_data == cfg

    args.dev = True
    asyncio.run(manager._get_config_data(args, "schema.json"))
    assert manager._config_data["PIPELINE_OPTIONS"]["name"]["value"] == "S"
    assert manager._config_data["PIPELINE_OPTIONS"]["name"]["default"] == "D"


def test_data_manager_get_prev_run_process_states(tmp_path, monkeypatch):
    import pipen_board.data_manager as dm

    workdir = tmp_path / "work"
    pipeline_name = "Pipe-Name"
    pdir = workdir / pipeline_name
    for job, rc in ((0, "0"), (1, "1")):
        (pdir / "P1" / str(job)).mkdir(parents=True)
        (pdir / "P1" / str(job) / "job.rc").write_text(rc)
    (pdir / "P2" / "0").mkdir(parents=True)
    (pdir / "P2" / "0" / "job.rc").write_text("0")
    (pdir / "P3").mkdir(parents=True)
    (pdir / "P4" / "0").mkdir(parents=True)
    (pdir / "P4" / "0" / "job.rc").write_text("0")
    (pdir / "run-latest.log").write_text("log text")

    outdir = tmp_path / "out"
    (outdir / "REPORTS" / "pages").mkdir(parents=True)
    (outdir / "REPORTS" / "pages" / "main.js").write_text("")
    (outdir / "diagram.svg").write_text("<svg/>")

    config = {
        "PIPELINE_OPTIONS": {
            "name": {"value": pipeline_name, "default": pipeline_name},
            "outdir": {"value": str(outdir)},
        },
        "PROCESSES": {"P1": {}, "P2": {}, "P3": {}},
        "PROCGROUPS": {"G1": {"PROCESSES": {"P4": {}}}},
    }

    manager = dm.DataManager()

    async def _fake_config(args, configfile):
        manager._config_data = config

    manager._get_config_data = _fake_config
    args = SimpleNamespace(workdir=str(workdir), dev=False)
    asyncio.run(manager._get_prev_run(args, "cfg.json"))

    run = manager._run_data
    assert run["FINISHED"] is True
    assert run[dm.SECTION_LOG] == "log text"
    assert run[dm.SECTION_REPORTS] == str(outdir)
    assert run[dm.SECTION_DIAGRAM] == "<svg/>"
    assert run[dm.SECTION_PROCESSES]["P1"]["status"] == "failed"
    assert run[dm.SECTION_PROCESSES]["P1"]["jobs"] == ["succeeded", "failed"]
    assert run[dm.SECTION_PROCESSES]["P2"]["status"] == "succeeded"
    assert run[dm.SECTION_PROCESSES]["P3"]["status"] == "init"
    assert run[dm.SECTION_PROCGROUPS]["G1"]["P4"]["status"] == "succeeded"


def test_data_manager_get_prev_run_missing_dir_and_logs_fallback(
    tmp_path, monkeypatch
):
    import pipen_board.data_manager as dm

    workdir = tmp_path / "work"
    workdir.mkdir()
    manager = dm.DataManager()

    async def _fake_config(args, configfile):
        manager._config_data = {
            "PIPELINE_OPTIONS": {"name": {"value": "Pipe", "default": "Pipe"}},
            "PROCESSES": {},
            "PROCGROUPS": {},
        }

    manager._get_config_data = _fake_config
    args = SimpleNamespace(workdir=PanPath(workdir), dev=False)

    # No pipeline directory -> defaults
    asyncio.run(manager._get_prev_run(args, "cfg.json"))
    assert manager._run_data == dm.DEFAULT_RUN_DATA

    # Broken/missing run-latest.log with .logs fallback
    pdir = workdir / "Pipe"
    logsdir = pdir / ".logs"
    logsdir.mkdir(parents=True)
    (logsdir / "2024-01-01.log").write_text("old log")
    asyncio.run(manager._get_prev_run(args, "cfg.json"))
    assert manager._run_data[dm.SECTION_LOG] == "old log"
    assert manager._run_data[dm.SECTION_PROCESSES] == {}
    assert manager._run_data[dm.SECTION_PROCGROUPS] == {}


def test_update_config_by_preset():
    import pipen_board.data_manager as dm

    manager = dm.DataManager()
    manager._config_data = {
        dm.SECTION_PIPELINE_OPTIONS: {
            "name": {"type": "str", "value": "orig"},
            "forks": {"type": "int", "value": None},
            "plugin_opts": {
                "type": "ns",
                "value": {"a": {"type": "int", "value": 1}},
            },
        },
        dm.SECTION_ADDITIONAL_OPTIONS: {"x": {"value": 1}},
        dm.SECTION_PROCESSES: {
            "P1": {
                "value": {
                    "forks": {"type": "int", "value": None},
                    "envs": {
                        "type": "ns",
                        "value": {"E": {"type": "str", "value": "0"}},
                    },
                }
            }
        },
        dm.SECTION_PROCGROUPS: {
            "G1": {
                "ARGUMENTS": {
                    "a": {"type": "int", "value": 0, "pgarg": True},
                    "skip": {"type": "int", "value": 9},
                },
                "PROCESSES": {
                    "P2": {"value": {"envs": {"type": "ns", "value": {}}}}
                },
            }
        },
    }
    manager._update_config_by_preset(None)
    assert manager._config_data[dm.SECTION_PIPELINE_OPTIONS]["name"]["value"] == "orig"

    manager._update_config_by_preset(
        {
            "name": "new",
            "forks": 4,
            "plugin_opts": {"a": 2, "new": 3},
            "x": "xval",
            "P1": {"forks": 5, "envs": {"E": "1", "F": "2"}},
            "G1": {"a": 7},
            "P2": {"envs": {"Z": "9"}},
        }
    )
    cfg = manager._config_data
    assert cfg[dm.SECTION_PIPELINE_OPTIONS]["name"]["value"] == "new"
    assert cfg[dm.SECTION_PIPELINE_OPTIONS]["forks"]["value"] == 4
    popts = cfg[dm.SECTION_PIPELINE_OPTIONS]["plugin_opts"]["value"]
    assert popts["a"]["value"] == 2
    assert popts["new"]["value"] == 3
    assert cfg[dm.SECTION_ADDITIONAL_OPTIONS]["x"]["value"] == "xval"
    p1 = cfg[dm.SECTION_PROCESSES]["P1"]["value"]
    assert p1["forks"]["value"] == 5
    assert p1["envs"]["value"]["E"]["value"] == "1"
    assert p1["envs"]["value"]["F"]["value"] == "2"
    g1 = cfg[dm.SECTION_PROCGROUPS]["G1"]
    assert g1["ARGUMENTS"]["a"]["value"] == 7
    assert g1["ARGUMENTS"]["a"]["changed"] is True
    assert g1["ARGUMENTS"]["skip"]["value"] == 9
    assert "changed" not in g1["ARGUMENTS"]["skip"]
    assert g1["PROCESSES"]["P2"]["value"]["envs"]["value"]["Z"]["value"] == "9"


def test_data_manager_state_machine():
    import pipen_board.data_manager as dm

    manager = dm.DataManager()
    manager._run_data = dm.deepcopy(dm.DEFAULT_RUN_DATA)
    ws = _AsyncWS()

    asyncio.run(
        manager.on_start(
            {
                "PROCESSES": ["P1", "P2"],
                "PROCGROUPS": {"G1": ["P3"]},
                "DIAGRAM": "<svg/>",
            },
            ws,
        )
    )
    rd = manager._run_data
    assert rd[dm.SECTION_DIAGRAM] == "<svg/>"
    assert rd[dm.SECTION_PROCESSES]["P1"] == {
        "order": 0,
        "status": "init",
        "jobs": [],
    }
    assert rd[dm.SECTION_PROCGROUPS]["G1"]["P3"]["order"] == 0
    assert len(ws.sent) == 1

    asyncio.run(
        manager.on_proc_start(
            {"proc": "P1", "procgroup": None, "njobs": 3}, ws
        )
    )
    assert rd[dm.SECTION_PROCESSES]["P1"]["status"] == "running"
    assert rd[dm.SECTION_PROCESSES]["P1"]["jobs"] == ["init"] * 3

    asyncio.run(
        manager.on_proc_start(
            {"proc": "P3", "procgroup": "G1", "njobs": 2}, ws
        )
    )
    assert rd[dm.SECTION_PROCGROUPS]["G1"]["P3"]["status"] == "running"
    assert rd[dm.SECTION_PROCGROUPS]["G1"]["P3"]["jobs"] == ["init"] * 2

    asyncio.run(
        manager.on_job_queued({"proc": "P1", "procgroup": None, "job": 0}, ws)
    )
    asyncio.run(
        manager.on_job_submitted({"proc": "P1", "procgroup": None, "job": 1}, ws)
    )
    asyncio.run(
        manager.on_job_running({"proc": "P1", "procgroup": None, "job": 2}, ws)
    )
    assert rd[dm.SECTION_PROCESSES]["P1"]["jobs"] == ["queued", "submitted", "running"]

    asyncio.run(
        manager.on_job_cached(
            {"proc": "P3", "procgroup": "G1", "job": 0}, ws
        )
    )
    asyncio.run(
        manager.on_job_failed({"proc": "P3", "procgroup": "G1", "job": 1}, ws)
    )
    assert rd[dm.SECTION_PROCGROUPS]["G1"]["P3"]["jobs"] == ["succeeded", "failed"]

    asyncio.run(
        manager.on_proc_done(
            {"proc": "P1", "procgroup": None, "succeeded": True}, ws
        )
    )
    asyncio.run(
        manager.on_proc_done(
            {"proc": "P3", "procgroup": "G1", "succeeded": False}, ws
        )
    )
    assert rd[dm.SECTION_PROCESSES]["P1"]["status"] == "succeeded"
    assert rd[dm.SECTION_PROCGROUPS]["G1"]["P3"]["status"] == "failed"


def test_send_run_data_throttle_force_and_errors():
    import pipen_board.data_manager as dm

    manager = dm.DataManager()
    manager._run_data = {"x": 1}

    asyncio.run(manager.send_run_data(None, force=True))  # no-op

    ws = _AsyncWS()
    manager._timer = None
    asyncio.run(manager.send_run_data(ws, force=True))
    assert json.loads(ws.sent[0]) == {"x": 1}
    assert manager._timer is not None

    # Within INTERVAL, non-forced sends are skipped
    asyncio.run(manager.send_run_data(ws))
    assert len(ws.sent) == 1

    # Forced sends always go through
    asyncio.run(manager.send_run_data(ws, force=True))
    assert len(ws.sent) == 2

    # BrokenPipeError is swallowed
    broken = _AsyncWS(error=BrokenPipeError())
    asyncio.run(manager.send_run_data(broken, force=True))


def test_clear_run_data_keep_log():
    import pipen_board.data_manager as dm

    manager = dm.DataManager()
    manager._run_data = dm.deepcopy(dm.DEFAULT_RUN_DATA)
    manager._run_data[dm.SECTION_LOG] = "log content"
    manager._run_data[dm.SECTION_PROCESSES]["P"] = {}
    manager.clear_run_data(keep_log=True)
    assert manager._run_data[dm.SECTION_LOG] == "log content"
    assert manager._run_data[dm.SECTION_PROCESSES] == {}
    manager.clear_run_data()
    assert manager._run_data == dm.DEFAULT_RUN_DATA


# Plugin basics


def test_plugin_send_disconnect_and_no_ws():
    import pipen_board.plugin as plugin_mod

    plugin = plugin_mod.PipenBoardPlugin()
    plugin._send({"type": "on_start", "data": {}})  # no ws, no-op
    plugin._disconnect()  # no ws, no-op

    ws = _FakeWS()
    plugin.ws = ws
    logs = []
    plugin._send(
        {"type": "x", "data": {"k": "v"}},
        log=lambda *args, **kwargs: logs.append((args, kwargs)),
    )
    sent = json.loads(ws.sent[0])
    assert sent["client"] == "pipeline"
    assert sent["type"] == "x"
    assert logs and logs[0][0][0] == "debug"

    # BrokenPipeError and over-long log messages
    class _BrokenWS:
        def send(self, msg):
            raise BrokenPipeError()

    plugin.ws = _BrokenWS()
    logs.clear()
    plugin._send(
        {"type": "x", "data": {"k": "v" * 200}},
        log=lambda *a, **k: logs.append(a),
    )
    assert logs and logs[0][1].endswith("...")

    ws = _FakeWS()
    plugin.ws = ws
    plugin._disconnect()
    assert plugin.ws is None
    assert ws.closed is True


def test_plugin_on_start_builds_data(tmp_path):
    import pipen_board.plugin as plugin_mod

    outdir = tmp_path / "out"
    outdir.mkdir()
    (outdir / "diagram.svg").write_text("<svg/>")

    ws = _FakeWS()
    plugin = plugin_mod.PipenBoardPlugin()
    plugin._connect = lambda: None
    plugin.ws = ws

    proc1 = SimpleNamespace(name="P1", log=lambda *a, **k: None)
    proc1.__meta__ = {"procgroup": None}
    proc2 = SimpleNamespace(name="P2", log=lambda *a, **k: None)
    proc2.__meta__ = {"procgroup": SimpleNamespace(name="G1")}
    pipen = SimpleNamespace(
        outdir=outdir,
        procs=[proc1, proc2],
        config={"loglevel": "warning"},
    )
    asyncio.run(plugin.on_start(pipen))

    sent = json.loads(ws.sent[0])["data"]
    assert sent["DIAGRAM"] == "<svg/>"
    assert sent["PROCESSES"] == ["P1"]
    assert sent["PROCGROUPS"] == {"G1": ["P2"]}

    # Without a websocket connection, on_start is a no-op
    plugin2 = plugin_mod.PipenBoardPlugin()
    plugin2._connect = lambda: None
    asyncio.run(plugin2.on_start(pipen))
    assert plugin2.ws is None
    assert len(ws.sent) == 1


def test_plugin_proc_and_job_events():
    import pipen_board.plugin as plugin_mod

    ws = _FakeWS()
    plugin = plugin_mod.PipenBoardPlugin()
    plugin.ws = ws
    logfn = lambda *a, **k: None  # noqa: E731

    proc = SimpleNamespace(name="P2", log=logfn)
    proc.__meta__ = {"procgroup": SimpleNamespace(name="G1")}
    plain = SimpleNamespace(name="P1", log=logfn)
    plain.__meta__ = {"procgroup": None}

    asyncio.run(plugin.on_proc_done(proc, True))
    msg = json.loads(ws.sent[-1])
    assert msg["type"] == "on_proc_done"
    assert msg["data"] == {"proc": "P2", "procgroup": "G1", "succeeded": True}
    asyncio.run(plugin.on_proc_done(plain, False))
    msg = json.loads(ws.sent[-1])
    assert msg["data"] == {"proc": "P1", "procgroup": None, "succeeded": False}

    job = SimpleNamespace(proc=proc, index=3, log=logfn)
    expected = {
        "on_job_queued": "on_job_queued",
        "on_job_submitted": "on_job_submitted",
        "on_job_started": "on_job_running",
        "on_job_killed": "on_job_killed",
        "on_job_succeeded": "on_job_succeeded",
        "on_job_failed": "on_job_failed",
        "on_job_cached": "on_job_cached",
    }
    for handler, msg_type in expected.items():
        asyncio.run(getattr(plugin, handler)(job))
        msg = json.loads(ws.sent[-1])
        assert msg["type"] == msg_type
        assert msg["data"] == {"proc": "P2", "procgroup": "G1", "job": 3}


# API handlers through a real Quart app


def test_index_version_and_dev_cache_headers(tmp_path):
    import pipen_board
    import pipen_board.quart_app as qa

    app = qa.get_app(_args(tmp_path, dev=False))
    resp, _ = _call(app, "get", "/")
    assert resp.status_code == 302
    assert resp.headers["Location"] == "index.html"
    assert "Pragma" not in resp.headers

    resp, body = _call(app, "get", "/api/version")
    assert resp.status_code == 200
    assert body.decode() == pipen_board.__version__

    dev_app = qa.get_app(_args(tmp_path, dev=True))
    resp, _ = _call(dev_app, "get", "/")
    assert resp.status_code == 302
    assert resp.headers["Location"] == "index.html?dev=1"
    assert resp.headers["Pragma"] == "no-cache"
    assert resp.headers["Expires"] == "0"
    assert resp.headers["Cache-Control"] == "public, max-age=0"


def test_pipeline_data_and_stop_endpoints(tmp_path, monkeypatch):
    import pipen_board.quart_app as qa
    from pipen_board.data_manager import data_manager

    args = _args(tmp_path)
    app = qa.get_app(args)

    data_calls = []

    async def _fake_get_data(cli_args, configfile, preset):
        data_calls.append((cli_args, configfile, preset))
        return {"runStarted": False, "config": {"c": 1}, "run": {}}

    monkeypatch.setattr(data_manager, "get_data", _fake_get_data)
    resp, body = _call_json(
        app,
        "post",
        "/api/pipeline",
        json={"configfile": "cfg.json", "preset": {"a": 2}},
    )
    assert resp.status_code == 200
    assert body == {"runStarted": False, "config": {"c": 1}, "run": {}}
    assert data_calls == [(args, "cfg.json", {"a": 2})]

    async def _fake_stop():
        return {"ok": True, "msg": "Pipeline killed"}

    monkeypatch.setattr(data_manager, "stop_pipeline", _fake_stop)
    resp, body = _call_json(app, "post", "/api/pipeline/stop", json={})
    assert body == {"ok": True, "msg": "Pipeline killed"}


def test_config_save_history_saveas_download_and_delete(tmp_path):
    import pipen_board.quart_app as qa

    args = _args(tmp_path)
    app = qa.get_app(args)
    schema = Path(args.schema_dir)

    resp, saved = _call_json(
        app,
        "post",
        "/api/config/save",
        json={"configfile": None, "data": json.dumps(_saved_config())},
    )
    assert resp.status_code == 200
    assert saved["name"] == "PipeName"
    assert saved["is_current"] is True
    assert saved["workdir"] == args.workdir
    expected_name = (
        f"{slugify(args.pipeline)}.PipeName."
        f"{base64.b64encode(args.workdir.encode()).decode().rstrip('=')}.json"
    )
    assert saved["configfile"] == expected_name
    assert (schema / expected_name).is_file()

    # New config with explicit name; placeholder configfile gets updated
    new_cfg = _saved_config()
    resp, created = _call_json(
        app,
        "post",
        "/api/config/save",
        json={"configfile": "new:Other", "data": json.dumps(new_cfg)},
    )
    assert created["name"] == "Other"
    assert created["configfile"].endswith(f".Other.{expected_name.split('.')[-2]}.json")
    written = json.loads((schema / created["configfile"]).read_text())
    assert written["PIPELINE_OPTIONS"]["name"]["value"] == "Other"
    local = written["RUNNING_OPTIONS"]["Local"]["value"]["configfile"]
    assert local["value"] == "Other.config.toml"
    assert local["placeholder"] == "Other.config.toml"

    # Existing new: name is rejected
    resp, dup = _call_json(
        app,
        "post",
        "/api/config/save",
        json={"configfile": "new:Other", "data": json.dumps(_saved_config())},
    )
    assert dup == {"ok": False, "error": "File already exists."}

    # History listing decodes the workdir
    resp, hist = _call_json(app, "get", "/api/history")
    assert hist["pipeline"] == args.pipeline
    names = {h["name"] for h in hist["histories"]}
    assert names == {"PipeName", "Other"}
    current = [h for h in hist["histories"] if h["configfile"] == expected_name][0]
    assert current["is_current"] is True
    assert current["workdir"] == args.workdir
    datetime.strptime(current["ctime"], "%Y-%m-%d %H:%M:%S")
    datetime.strptime(current["mtime"], "%Y-%m-%d %H:%M:%S")

    # Get raw history content
    resp, got = _call_json(
        app,
        "post",
        "/api/history/get",
        json={"configfile": expected_name},
    )
    assert got["ok"] is True
    assert json.loads(got["data"])["PIPELINE_OPTIONS"]["name"]["value"] == "PipeName"

    # Save-as updates name and configfile placeholder in RUNNING_OPTIONS
    resp, copy = _call_json(
        app,
        "post",
        "/api/history/saveas",
        json={"configfile": expected_name, "new_name": "Copy"},
    )
    assert "error" not in copy
    assert copy["name"] == "Copy"
    copy_data = json.loads((schema / copy["configfile"]).read_text())
    assert copy_data["PIPELINE_OPTIONS"]["name"]["value"] == "Copy"
    local = copy_data["RUNNING_OPTIONS"]["Local"]["value"]["configfile"]
    assert local["value"] == "Copy.config.toml"
    assert local["placeholder"] == "Copy.config.toml"

    resp, dup = _call_json(
        app,
        "post",
        "/api/history/saveas",
        json={"configfile": expected_name, "new_name": "Copy"},
    )
    assert dup == {"ok": False, "error": "File already exists."}

    # fromurl local path
    resp, fromurl = _call_json(
        app,
        "post",
        "/api/history/fromurl",
        json={"url": str(schema / expected_name)},
    )
    assert fromurl["ok"] is True
    assert fromurl["content"] == (schema / expected_name).read_text()
    resp, miss = _call_json(
        app, "post", "/api/history/fromurl", json={"url": str(schema / "nope")}
    )
    assert miss["ok"] is False and miss["error"]

    # download returns attachment with file bytes
    resp, body = _call(
        app,
        "post",
        "/api/history/download",
        json={"configfile": expected_name},
    )
    assert resp.status_code == 200
    assert body == (schema / expected_name).read_bytes()
    assert "attachment" in resp.headers["Content-Disposition"]

    # delete
    resp, deleted = _call_json(
        app,
        "post",
        "/api/history/del",
        json={"configfile": expected_name},
    )
    assert deleted == {"ok": True}
    assert not (schema / expected_name).exists()
    resp, hist = _call_json(app, "get", "/api/history")
    assert expected_name not in {h["configfile"] for h in hist["histories"]}


def test_save_existing_configfile_overwrites_in_place(tmp_path):
    import pipen_board.quart_app as qa

    args = _args(tmp_path)
    app = qa.get_app(args)
    schema = Path(args.schema_dir)
    schema.mkdir(parents=True)
    target = schema / "existing.json"
    target.write_text("{}")

    cfg = _saved_config()
    resp, out = _call_json(
        app,
        "post",
        "/api/config/save",
        json={"configfile": "existing.json", "data": json.dumps(cfg)},
    )
    assert out["name"] == "PipeName"
    assert out["configfile"] == "existing.json"
    assert json.loads(target.read_text()) == cfg


def test_run_endpoint_config_write_and_overwrite_checks(tmp_path, monkeypatch):
    import pipen_board.quart_app as qa
    from pipen_board.data_manager import data_manager

    args = _args(tmp_path)
    app = qa.get_app(args)
    run_calls = []

    async def _fake_run_pipeline(command, port, ws_clients):
        run_calls.append((command, port))

    monkeypatch.setattr(data_manager, "run_pipeline", _fake_run_pipeline)
    monkeypatch.setattr(data_manager, "running", False)

    tomlfile = tmp_path / "out.toml"
    tomlfile.write_text("old = 1")

    payload = {
        "command": "run-it",
        "overwriteConfig": False,
        "config": "new = 2",
        "tomlfile": str(tomlfile),
    }
    resp, body = _call_json(app, "post", "/api/run", json=payload)
    assert body["ok"] is False
    assert "already exists" in body["msg"]
    assert tomlfile.read_text() == "old = 1"

    payload["overwriteConfig"] = True
    payload["config"] = "new = 2"
    resp, body = _call_json(app, "post", "/api/run", json=payload)
    assert body == {"ok": True, "msg": ""}
    assert tomlfile.read_text() == "new = 2"

    # Writing the config fails (target is a directory)
    payload["tomlfile"] = str(tmp_path)
    resp, body = _call_json(app, "post", "/api/run", json=payload)
    assert body["ok"] is False
    assert "Failed to write" in body["msg"]


def test_reports_and_report_building_log_endpoints(tmp_path):
    import pipen_board.quart_app as qa

    args = _args(tmp_path)
    app = qa.get_app(args)

    outdir = tmp_path / "out"
    outdir.mkdir()
    (outdir / "index.html").write_text("<html>report</html>")
    report_path = "|" + str(outdir).lstrip("/")

    resp, body = _call(app, "get", f"/reports/{report_path}")
    assert resp.status_code == 200
    assert body == b"<html>report</html>"

    resp, _ = _call(app, "get", f"/reports/{report_path}/missing.html")
    assert resp.status_code == 404

    # Report building log: ANSI escape codes are stripped
    workdir = Path(args.workdir)
    logfile = workdir / "Rep1" / ".report-workdir" / "pipen-report.log"
    logfile.parent.mkdir(parents=True)
    logfile.write_text("\x1b[32m[INFO]\x1b[0m building report")

    resp, body = _call(
        app,
        "get",
        "/api/report_building_log",
        query_string={"name": "Rep1"},
    )
    payload = json.loads(body)
    assert payload == {"ok": True, "content": "[INFO] building report"}

    resp, body = _call(
        app,
        "get",
        "/api/report_building_log",
        query_string={"name": "Missing"},
    )
    assert json.loads(body) == {
        "ok": False,
        "content": "No report building log file found.",
    }


def test_job_get_file_and_metadata_endpoints(tmp_path):
    import pipen_board.quart_app as qa

    args = _args(tmp_path)
    app = qa.get_app(args)

    jobdir = Path(args.workdir) / "Pipe" / "P1" / "0"
    jobdir.mkdir(parents=True)
    (jobdir / "job.script").write_text("echo hi")
    (jobdir / "job.status").write_text("4\n")
    (jobdir / "unknown.status").write_text("99")
    (jobdir / "image.png").write_bytes(b"\x89PNG fake")
    (jobdir / "binary.bin").write_bytes(b"\xff\xfe\x00")
    (jobdir / "lines.txt").write_text("a\nb\nc\nd")
    text_file = jobdir / "small.txt"
    text_file.write_text("hello")

    def get_file(path, how=None):
        payload = {"path": str(path), "proc": "P1", "job": 0}
        if how is not None:
            payload["how"] = how
        _, body = _call_json(app, "post", "/api/job/get_file", json=payload)
        return body

    assert get_file(jobdir / "job.script") == {"type": "text", "content": "echo hi"}
    assert get_file(jobdir / "job.status") == {"type": "text", "content": "4 (RUNNING)"}

    (jobdir / "job.status").write_text("99")
    assert get_file(jobdir / "job.status") == {
        "type": "text",
        "content": "99 (UNKNOWN)",
    }

    image = get_file(jobdir / "image.png")
    assert image["type"] == "image"
    expected_b64 = base64.b64encode(b"\x89PNG fake").decode()
    assert image["content"] == f"data:image/png;base64,{expected_b64}"

    assert get_file(jobdir / "binary.bin") == {"type": "binary"}
    assert get_file(text_file) == {"type": "text", "content": "hello"}
    assert get_file(jobdir / "lines.txt", "Head 2") == {
        "type": "bigtext-part",
        "content": "a\nb",
    }
    assert get_file(jobdir / "lines.txt", "Tail 2") == {
        "type": "bigtext-part",
        "content": "c\nd",
    }

    resp, meta = _call_json(
        app,
        "post",
        "/api/job/get_file_metadata",
        json={"path": str(text_file), "proc": "P1", "job": 0},
    )
    assert meta["name"] == "small.txt"
    assert meta["size"] == 5
    assert meta["size_human"] == "5.00 B"
    datetime.fromisoformat(meta["ctime"])
    datetime.fromisoformat(meta["mtime"])

    medium = jobdir / "medium.bin"
    medium.write_bytes(b"x" * 2048)
    _, meta = _call_json(
        app,
        "post",
        "/api/job/get_file_metadata",
        json={"path": str(medium), "proc": "P1", "job": 0},
    )
    assert meta["size"] == 2048
    assert meta["size_human"] == "2.00 KB"


def test_websocket_handler_dispatch(tmp_path, monkeypatch):
    import pipen_board.apis as apis
    from pipen_board.data_manager import data_manager

    calls = []

    async def _fake_handle(data, ws):
        calls.append((data, ws))

    handlers = (
        "on_start",
        "on_complete",
        "on_proc_start",
        "on_proc_done",
        "on_job_queued",
        "on_job_submitted",
        "on_job_running",
        "on_job_killed",
        "on_job_failed",
        "on_job_succeeded",
        "on_job_cached",
    )
    for name in handlers:
        monkeypatch.setattr(data_manager, name, _fake_handle, raising=False)

    marker = object()
    asyncio.run(
        apis.ws_pipeline(
            {"type": "on_job_running", "data": {"proc": "P"}},
            {"web": marker},
        )
    )
    assert calls == [({"proc": "P"}, marker)]

    asyncio.run(apis.ws_pipeline({"type": "on_unknown", "data": {}}, {}))
    asyncio.run(apis.ws_pipeline({"type": "not_a_handler", "data": {}}, {}))
    assert len(calls) == 1

    # pipeline disconnect clears running
    monkeypatch.setattr(data_manager, "running", 1234)
    asyncio.run(apis.ws_pipeline_disconn({}))
    assert data_manager.running is False

    # web connection pushes current run data
    send_calls = []

    async def _fake_send(ws, force=False):
        send_calls.append((ws, force))

    monkeypatch.setattr(data_manager, "send_run_data", _fake_send)
    web_ws = object()
    asyncio.run(apis.ws_web_conn({"web": web_ws}))
    assert send_calls == [(web_ws, True)]

    # Other ws handlers are simple no-ops/log handlers
    asyncio.run(apis.ws_web({"type": "x"}, {}))
    asyncio.run(apis.ws_pipeline_conn({}))
    asyncio.run(apis.ws_web_disconn({}))


@pytest.mark.xfail(
    reason="apis.job_get_file uses `async for i, line in enumerate(f)` on an "
    "AsyncTextIOWrapper, raising TypeError for text files > 1MB",
    strict=True,
)
def test_job_get_file_bigtext(tmp_path):
    import pipen_board.quart_app as qa

    app = qa.get_app(_args(tmp_path))
    jobdir = Path(tmp_path) / "job"
    jobdir.mkdir()
    big_file = jobdir / "big.txt"
    big_file.write_text(("a" * 2000 + "\n") * 600)
    _, body = _call_json(
        app,
        "post",
        "/api/job/get_file",
        json={"path": str(big_file), "proc": "P1", "job": 0},
    )
    assert body["type"] == "bigtext"
    assert len(body["content"].splitlines()) == 102
