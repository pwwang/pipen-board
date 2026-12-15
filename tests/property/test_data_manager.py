from __future__ import annotations

import asyncio
import copy
import itertools
import json
import sys
import types
from types import SimpleNamespace

from hypothesis import HealthCheck, given, settings, strategies as st

SUPPRESS = [HealthCheck.function_scoped_fixture]
COMMON = dict(
    max_examples=50,
    deadline=None,
    database=None,
    suppress_health_check=SUPPRESS,
)
_CASE = itertools.count()


def _case_dir(tmp_path):
    d = tmp_path / f"case-{next(_CASE)}"
    d.mkdir(parents=True)
    return d


class _ArgInfo:
    def __init__(self, attrs=None, help="", terms=None):
        self.attrs = dict(attrs or {})
        self.help = help
        self.terms = dict(terms or {})


class _FakeProc:
    _board_anno = {"Summary": {"short": "proc", "long": "proc desc"}}

    def __init__(self, name, pg=None):
        self.name = name
        self.lang = "python"
        self.size = 1
        self.__meta__ = {"procgroup": pg}


class _FakePipeline:
    def __init__(
        self,
        name="Pipe",
        desc="Pipe desc",
        outdir="/tmp/out",
        procs=None,
        plugin_opts=None,
        starts=None,
    ):
        self.name = name
        self.desc = desc
        self.outdir = outdir
        self.config = SimpleNamespace(plugin_opts=dict(plugin_opts or {}))
        self.procs = list(procs or [])
        self.starts = list(self.procs if starts is None else starts)


def _install_pipeline(monkeypatch, pipeline):
    import pipen_board.data_manager as dm
    from pipen_board import defaults

    monkeypatch.setattr(
        dm, "PIPELINE_OPTIONS", copy.deepcopy(defaults.PIPELINE_OPTIONS)
    )

    async def _fake_load(pipeline_desc, argv1p=None):
        return pipeline

    monkeypatch.setattr(dm, "load_pipeline", _fake_load)

    def _fake_annotate(obj):
        return getattr(obj, "_board_anno", {"Summary": {"short": "s", "long": "l"}})

    monkeypatch.setattr(dm, "annotate", _fake_annotate)
    return dm


def _base_args(**kwargs):
    vals = dict(pipeline="fake.py:Pipe", pipeline_args=[], additional=None, dev=False)
    vals.update(kwargs)
    return SimpleNamespace(**vals)


@given(
    outdir=st.one_of(
        st.text(max_size=30),
        st.builds(lambda s: f"gs://bucket/{s}", st.text(max_size=12)),
        st.builds(lambda s: f"/tmp/ü-dir/{s}", st.text(max_size=12)),
    )
)
@settings(**COMMON)
def test_config_data_captures_outdir_value(monkeypatch, outdir):
    with monkeypatch.context() as m:
        pipeline = _FakePipeline(outdir=outdir)
        dm = _install_pipeline(m, pipeline)
        data = asyncio.run(dm._get_config_data(_base_args(), None))
        assert "error" not in data, data.get("error")
        assert data["PIPELINE_OPTIONS"]["outdir"]["value"] == str(outdir)


@given(
    pipeline_name=st.text(alphabet="abcXYZ_-ü ", min_size=1, max_size=12),
    override=st.one_of(st.none(), st.text(max_size=10)),
)
@settings(**COMMON)
def test_config_data_includes_name_default_and_value(
    monkeypatch, pipeline_name, override
):
    with monkeypatch.context() as m:
        pipeline = _FakePipeline(name=pipeline_name)
        dm = _install_pipeline(m, pipeline)
        data = asyncio.run(dm._get_config_data(_base_args(), override))
        assert "error" not in data, data.get("error")
        entry = data["PIPELINE_OPTIONS"]["name"]
        expected_name = override or pipeline_name
        assert entry["type"] == "str"
        assert entry["value"] == expected_name
        assert entry["default"] == pipeline_name
        assert entry["placeholder"] == expected_name
        assert entry["readonly"] is True


@given(desc_override=st.text(max_size=20), extra_val=st.text(max_size=20))
@settings(max_examples=30, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_config_data_additional_overrides_nested(
    monkeypatch, desc_override, extra_val
):
    with monkeypatch.context() as m:
        pipeline = _FakePipeline(name="PipeName", desc="base desc")
        dm = _install_pipeline(m, pipeline)

        async def _fake_additional(additional, **kwargs):
            return {
                "PIPELINE_OPTIONS": {
                    "desc": {"value": desc_override, "desc": "overridden"},
                    "extra_opt": {"value": extra_val},
                },
                "EXTRA_SECTION": {"k": {"v": 1}},
            }

        m.setattr(dm, "_load_additional", _fake_additional)
        data = asyncio.run(
            dm._get_config_data(_base_args(additional="extra.toml"), None)
        )
        assert "error" not in data, data.get("error")
        assert data["PIPELINE_OPTIONS"]["desc"]["value"] == desc_override
        assert data["PIPELINE_OPTIONS"]["extra_opt"]["value"] == extra_val
        assert data["PIPELINE_OPTIONS"]["name"]["default"] == "PipeName"
        assert data["EXTRA_SECTION"]["k"]["v"] == 1


@given(nprocs=st.integers(0, 3), configured=st.one_of(st.none(), st.booleans()))
@settings(**COMMON)
def test_config_data_single_process_args_flatten_policy(
    monkeypatch, nprocs, configured
):
    with monkeypatch.context() as m:
        procs = [_FakeProc(f"P{i}") for i in range(nprocs)]
        plugin_opts = {} if configured is None else {"args_flatten": configured}
        pipeline = _FakePipeline(procs=procs, plugin_opts=plugin_opts)
        dm = _install_pipeline(m, pipeline)
        data = asyncio.run(dm._get_config_data(_base_args(), None))
        assert "error" not in data, data.get("error")
        value = data["PIPELINE_OPTIONS"]["plugin_opts"]["value"]
        expected = configured is True or (configured is None and nprocs == 1)
        assert ("args_flatten" in value) is expected
        if expected:
            entry = value["args_flatten"]
            assert entry["type"] == "bool"
            assert entry["value"] is True
            assert entry["default"] is True
            assert entry["readonly"] is True


def _pg_anno(outer, nested):
    terms = {
        name: _ArgInfo({"btype": btype, "default": default}, help=f"help {name}")
        for name, (btype, default) in nested.items()
    }
    args = {outer: _ArgInfo({"btype": "ns"}, help="outer", terms=terms)}
    return {"Summary": {"short": "pg", "long": "pg desc"}, "Args": args}


@given(
    outer=st.text(alphabet="abc_-ü", min_size=1, max_size=6),
    nested=st.dictionaries(
        st.text(alphabet="xyz_-ü", min_size=1, max_size=5),
        st.sampled_from([("str", "text"), ("int", 7), ("bool", True)]),
        min_size=1,
        max_size=3,
    ),
)
@settings(max_examples=30, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_config_data_procgroup_ns_arguments(monkeypatch, outer, nested):
    with monkeypatch.context() as m:

        class _FakePg:
            _board_anno = _pg_anno(outer, nested)
            DEFAULTS = {outer: "OVERWRITTEN"}

            def __init__(self, name):
                self.name = name

        pg = _FakePg("Group-1")
        proc = _FakeProc("P1", pg=pg)
        pipeline = _FakePipeline(procs=[proc])
        dm = _install_pipeline(m, pipeline)
        data = asyncio.run(dm._get_config_data(_base_args(), None))
        assert "error" not in data, data.get("error")
        pgsec = data["PROCGROUPS"]["Group-1"]
        argspec = pgsec["ARGUMENTS"]
        assert outer in argspec
        arg = argspec[outer]
        assert arg["type"] == "ns"
        assert set(arg["value"].keys()) == set(nested.keys())
        for name, (btype, default) in nested.items():
            sub = arg["value"][name]
            assert sub["type"] == btype
            assert sub["value"] == default


@given(
    office=st.text(alphabet="abcü-_ ", min_size=1, max_size=8),
    log_text=st.text(alphabet="abc ü\n", max_size=20),
    diagram_text=st.text(alphabet="abc ü\n", max_size=20),
)
@settings(max_examples=25, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_get_prev_run_outdir_string_path(
    tmp_path, monkeypatch, office, log_text, diagram_text
):
    import pipen_board.data_manager as dm

    base = _case_dir(tmp_path)
    workdir = base / "work"
    pipeline_name = "Pipe-ü"
    run_dir = workdir / pipeline_name
    run_dir.mkdir(parents=True)
    (run_dir / "run-latest.log").write_text(log_text, encoding="utf-8")

    out_component = office if office.strip() else "outdir"
    outdir = base / "out" / out_component
    (outdir / "REPORTS" / "pages").mkdir(parents=True)
    (outdir / "REPORTS" / "pages" / "main.js").write_text("", encoding="utf-8")
    (outdir / "diagram.svg").write_text(diagram_text, encoding="utf-8")

    config = {
        "PIPELINE_OPTIONS": {
            "name": {"value": pipeline_name, "default": pipeline_name},
            "outdir": {"value": str(outdir)},
        },
        "PROCESSES": {},
        "PROCGROUPS": {},
    }
    (workdir / "config.json").write_text(json.dumps(config), encoding="utf-8")

    manager = dm.DataManager()
    args = SimpleNamespace(workdir=str(workdir), dev=False)
    asyncio.run(manager._get_prev_run(args, "config.json"))
    run = manager._run_data
    assert run["LOG"] == log_text
    assert run["DIAGRAM"] == diagram_text
    assert run["REPORTS"] == str(outdir)


class _FakeConn:
    def __init__(self):
        self.msg = None
        self.closed = False

    def send(self, msg):
        self.msg = msg

    def close(self):
        self.closed = True


@given(
    errmsg=st.text(max_size=25),
    dataset=st.dictionaries(
        st.text(alphabet="abc_-ü", min_size=1, max_size=5),
        st.one_of(st.integers(-9, 9), st.text(max_size=6), st.booleans()),
        max_size=3,
    ),
)
@settings(max_examples=30, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_config_data_worker_serializes_errors(monkeypatch, errmsg, dataset):
    with monkeypatch.context() as m:
        import pipen_board.data_manager as dm

        async def _raise(args, name):
            raise ValueError(errmsg)

        m.setattr(dm, "_get_config_data", _raise)
        conn = _FakeConn()
        dm._config_data_worker(conn, None, None)
        assert conn.closed
        payload = json.loads(conn.msg)
        assert "error" in payload
        assert errmsg in payload["error"]

        async def _ok(args, name):
            return dataset

        m.setattr(dm, "_get_config_data", _ok)
        conn2 = _FakeConn()
        dm._config_data_worker(conn2, None, None)
        assert conn2.closed
        assert json.loads(conn2.msg) == dataset

        async def _bad(args, name):
            return {"object": object()}

        m.setattr(dm, "_get_config_data", _bad)
        conn3 = _FakeConn()
        dm._config_data_worker(conn3, None, None)
        assert conn3.closed
        payload3 = json.loads(conn3.msg)
        assert "error" in payload3


@given(
    running=st.one_of(st.sampled_from([False, 0, None]), st.integers(1, 10000)),
    config=st.dictionaries(
        st.text(min_size=1, max_size=4),
        st.one_of(st.integers(), st.text(max_size=4)),
        max_size=2,
    ),
    run=st.dictionaries(
        st.text(min_size=1, max_size=4),
        st.one_of(st.booleans(), st.integers()),
        max_size=2,
    ),
    preset=st.one_of(
        st.none(),
        st.dictionaries(
            st.text(min_size=1, max_size=4), st.text(max_size=4), max_size=2
        ),
    ),
)
@settings(max_examples=30, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_data_manager_get_data_response_contract(running, config, run, preset):
    import pipen_board.data_manager as dm

    manager = dm.DataManager()
    manager.running = running
    prev_calls = []
    get_calls = []
    updates = []

    async def _prev(args, configfile):
        prev_calls.append(configfile)
        manager._config_data = config
        manager._run_data = run

    async def _get(args, configfile):
        get_calls.append(configfile)
        manager._config_data = config
        manager._run_data = run

    manager._get_prev_run = _prev
    manager._get_config_data = _get
    manager._update_config_by_preset = lambda preset_: updates.append(preset_)
    result = asyncio.run(manager.get_data(SimpleNamespace(), "cfg.json", preset))

    assert "isRunning" not in result
    assert result["runStarted"] is bool(running)
    assert result["config"] == config
    assert result["run"] == run
    assert updates == [preset]
    if running:
        assert get_calls == ["cfg.json"] and prev_calls == []
    else:
        assert prev_calls == ["cfg.json"] and get_calls == []


class _AsyncWS:
    def __init__(self):
        self.sent = []

    async def send(self, msg):
        self.sent.append(msg)


@given(
    running=st.integers(1, 100000),
    succeeded=st.booleans(),
    report=st.one_of(st.none(), st.text(max_size=20)),
    as_json=st.booleans(),
)
@settings(**COMMON)
def test_on_complete_sets_finished_and_stops_running(
    running, succeeded, report, as_json
):
    import pipen_board.data_manager as dm

    manager = dm.DataManager()
    manager.running = running
    manager._run_data = copy.deepcopy(dm.DEFAULT_RUN_DATA)
    payload = {"succeeded": succeeded}
    if report is not None:
        payload[dm.SECTION_REPORTS] = report
    data = json.dumps(payload) if as_json else payload
    ws = _AsyncWS()
    asyncio.run(manager.on_complete(data, ws))

    assert manager.running is False
    assert manager._run_data["FINISHED"] is True
    if report is not None:
        assert manager._run_data[dm.SECTION_REPORTS] == report
    assert len(ws.sent) == 1
    assert json.loads(ws.sent[0])["FINISHED"] is True


@given(running=st.sampled_from([False, 0, None]))
@settings(max_examples=5, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_stop_pipeline_when_not_running(running):
    import pipen_board.data_manager as dm

    manager = dm.DataManager()
    manager.running = running
    manager._run_data = copy.deepcopy(dm.DEFAULT_RUN_DATA)
    result = asyncio.run(manager.stop_pipeline())

    assert result["ok"] is False
    assert isinstance(result["msg"], str) and result["msg"]
    assert manager.running == running
    assert manager._run_data["FINISHED"] is False


class _NoSuchProcess(Exception):
    pass


@given(
    modes=st.lists(
        st.sampled_from(["ok", "term_gone", "kill_gone", "both_gone"]), max_size=4
    )
)
@settings(max_examples=20, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_stop_pipeline_terminates_process_tree(monkeypatch, modes):
    with monkeypatch.context() as m:
        import pipen_board.data_manager as dm

        attempts = []

        class _FakeChild:
            def __init__(self, idx, mode):
                self.idx = idx
                self.mode = mode

            def terminate(self):
                attempts.append(("child_term", self.idx))
                if self.mode in ("term_gone", "both_gone"):
                    raise _NoSuchProcess()

            def kill(self):
                attempts.append(("child_kill", self.idx))
                if self.mode in ("kill_gone", "both_gone"):
                    raise _NoSuchProcess()

        class _FakeProcObj:
            def children(self, recursive=True):
                return children

            def terminate(self):
                attempts.append(("parent_term", None))

            def kill(self):
                attempts.append(("parent_kill", None))

        children = [_FakeChild(i, mode) for i, mode in enumerate(modes)]
        proc_obj = _FakeProcObj()
        psutil_mod = types.ModuleType("psutil")
        psutil_mod.NoSuchProcess = _NoSuchProcess
        psutil_mod.Process = lambda pid: proc_obj
        m.setitem(sys.modules, "psutil", psutil_mod)

        kill_calls = []

        def _fake_kill(pid, sig):
            kill_calls.append((pid, sig))

        m.setattr(dm.os, "kill", _fake_kill)

        async def _fake_sleep(_):
            return None

        m.setattr(dm.asyncio, "sleep", _fake_sleep)

        manager = dm.DataManager()
        manager.running = 4321
        manager._run_data = copy.deepcopy(dm.DEFAULT_RUN_DATA)
        result = asyncio.run(manager.stop_pipeline())

        assert result == {"ok": True, "msg": "Pipeline killed"}
        assert kill_calls == [(4321, dm.signal.SIGINT)]
        assert manager.running is False
        assert manager._run_data["FINISHED"] == "error"
        for i in range(len(modes)):
            assert ("child_term", i) in attempts
            assert ("child_kill", i) in attempts
        assert ("parent_term", None) in attempts
        assert ("parent_kill", None) in attempts
