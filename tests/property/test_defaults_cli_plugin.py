from __future__ import annotations

import asyncio
import itertools
import json
import logging
import sys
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


class _FakeWS:
    def __init__(self):
        self.sent = []
        self.closed = False

    def send(self, msg):
        self.sent.append(msg)

    def close(self):
        self.closed = True


class _FakeStdin:
    def __init__(self, readable=True, line=""):
        self._readable = readable
        self._line = line

    def readable(self):
        return self._readable

    def readline(self):
        return self._line


class _FakeSelector:
    def __init__(self, select_result=None, register_error=None):
        self._select_result = select_result or []
        self._register_error = register_error

    def register(self, *args, **kwargs):
        if self._register_error is not None:
            raise self._register_error
        return None

    def select(self, timeout=None):
        return self._select_result


@given(
    args=st.one_of(
        st.dictionaries(
            st.sampled_from(["s", "x", "ü"]),
            st.one_of(
                st.integers(-20, 1000),
                st.text(max_size=7),
                st.none(),
                st.booleans(),
                st.floats(allow_nan=True),
            ),
            max_size=3,
        ),
        st.none(),
        st.text(max_size=7),
        st.lists(st.one_of(st.integers(-5, 500), st.text(max_size=4)), max_size=3),
    )
)
@settings(**COMMON)
def test_log_filter_handles_any_args(args):
    from pipen_board import defaults

    filt = defaults.PluginNameLogFilter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="%(s)s",
        args=(),
        exc_info=None,
    )
    record.args = args
    record.levelno = logging.INFO
    record.levelname = "INFO"
    before = record.levelno
    result = filt.filter(record)

    if not isinstance(args, dict) or "s" not in args:
        assert result is True
        assert record.levelno == before
        return

    s = args["s"]
    if not isinstance(s, int):
        assert result is False
        assert record.levelno == before
        return

    expected = before
    if s in (200, 304):
        expected = logging.DEBUG
    elif s == 404:
        expected = logging.WARNING
    elif s >= 500:
        expected = logging.ERROR
    assert record.levelno == expected
    assert result is (expected >= defaults.logger.level)


@given(
    procname=st.text(alphabet="abcXYZ_-ü", min_size=1, max_size=8),
    size=st.integers(0, 40),
    jobs_len=st.integers(0, 40),
    group_name=st.one_of(
        st.none(), st.text(alphabet="abc_-ü", min_size=1, max_size=6)
    ),
)
@settings(**COMMON)
def test_plugin_on_proc_start_reports_proc_size(procname, size, jobs_len, group_name):
    import pipen_board.plugin as plugin_mod

    pg = None if group_name is None else SimpleNamespace(name=group_name)
    proc = SimpleNamespace(
        name=procname,
        size=size,
        jobs=[object() for _ in range(jobs_len)],
        lang="python",
        log=lambda *a, **k: None,
    )
    proc.__meta__ = {"procgroup": pg}
    plugin = plugin_mod.PipenBoardPlugin()
    ws = _FakeWS()
    plugin.ws = ws
    asyncio.run(plugin.on_proc_start(proc))

    assert len(ws.sent) == 1
    sent = json.loads(ws.sent[0])
    assert sent["type"] == "on_proc_start"
    assert sent["data"]["proc"] == procname
    assert sent["data"]["procgroup"] == group_name
    assert sent["data"]["njobs"] == size


@given(
    line=st.text(max_size=20).filter(
        lambda s: not s.strip().startswith("pipen-board:")
    )
)
@settings(max_examples=30, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_plugin_connect_handles_nohup_and_foreign_stdin(monkeypatch, line):
    import pipen_board.plugin as plugin_mod

    with monkeypatch.context() as m:
        m.setattr(plugin_mod.sys, "stdin", _FakeStdin(readable=False))
        p = plugin_mod.PipenBoardPlugin()
        p._connect()
        assert p.ws is None

    with monkeypatch.context() as m:
        m.setattr(plugin_mod.sys, "stdin", _FakeStdin(readable=True))
        m.setattr(
            plugin_mod.selectors,
            "DefaultSelector",
            lambda: _FakeSelector(register_error=PermissionError("nohup")),
        )
        p = plugin_mod.PipenBoardPlugin()
        p._connect()
        assert p.ws is None

    with monkeypatch.context() as m:
        m.setattr(plugin_mod.sys, "stdin", _FakeStdin(readable=True))
        m.setattr(
            plugin_mod.selectors,
            "DefaultSelector",
            lambda: _FakeSelector(select_result=[]),
        )
        p = plugin_mod.PipenBoardPlugin()
        p._connect()
        assert p.ws is None

    with monkeypatch.context() as m:
        m.setattr(plugin_mod.sys, "stdin", _FakeStdin(readable=True, line=line))
        m.setattr(
            plugin_mod.selectors,
            "DefaultSelector",
            lambda: _FakeSelector(select_result=[("key", 1)]),
        )
        p = plugin_mod.PipenBoardPlugin()
        p._connect()
        assert p.ws is None


@given(
    succeeded=st.booleans(),
    index_html=st.booleans(),
    pages_n=st.integers(0, 2),
    procs_n=st.integers(0, 2),
)
@settings(max_examples=25, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_plugin_on_complete_reports_detection_pages_contract(
    tmp_path, succeeded, index_html, pages_n, procs_n
):
    import pipen_board.plugin as plugin_mod
    from pipen_board.defaults import SECTION_REPORTS

    base = _case_dir(tmp_path)
    outdir = base / "out"
    reports = outdir / "REPORTS"
    reports.mkdir(parents=True)
    if index_html:
        (reports / "index.html").write_text("<html/>", encoding="utf-8")
    pages = reports / "pages"
    pages.mkdir()
    for i in range(pages_n):
        (pages / f"p{i}.js").write_text("", encoding="utf-8")
    procs = reports / "procs"
    procs.mkdir()
    for i in range(procs_n):
        (procs / f"q{i}").mkdir()

    pipen = SimpleNamespace(outdir=outdir)
    plugin = plugin_mod.PipenBoardPlugin()
    ws = _FakeWS()
    plugin.ws = ws
    asyncio.run(plugin.on_complete(pipen, succeeded))

    assert len(ws.sent) == 1
    sent = json.loads(ws.sent[0])["data"]
    expected = succeeded and index_html and pages_n > 0
    assert (SECTION_REPORTS in sent) is expected
    if expected:
        assert sent[SECTION_REPORTS] == str(outdir)
    assert ws.closed is True


@given(pages_n=st.integers(1, 2), procs_n=st.integers(0, 2))
@settings(max_examples=8, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_plugin_on_complete_reports_path_is_outdir(tmp_path, pages_n, procs_n):
    import pipen_board.plugin as plugin_mod
    from pipen_board.defaults import SECTION_REPORTS

    base = _case_dir(tmp_path)
    outdir = base / "out"
    reports = outdir / "REPORTS"
    reports.mkdir(parents=True)
    (reports / "index.html").write_text("<html/>", encoding="utf-8")
    pages = reports / "pages"
    pages.mkdir()
    for i in range(pages_n):
        (pages / f"p{i}.js").write_text("", encoding="utf-8")
    procs = reports / "procs"
    procs.mkdir()
    for i in range(procs_n):
        (procs / f"q{i}").mkdir()

    pipen = SimpleNamespace(outdir=outdir)
    plugin = plugin_mod.PipenBoardPlugin()
    ws = _FakeWS()
    plugin.ws = ws
    asyncio.run(plugin.on_complete(pipen, True))

    sent = json.loads(ws.sent[0])["data"]
    assert sent[SECTION_REPORTS] == str(outdir)
    assert sent[SECTION_REPORTS] != str(reports)


class _FakeParser:
    def __init__(self):
        self.received = None

    def parse_args(self, args=None):
        self.received = list(args or [])
        return SimpleNamespace(
            pipeline="pipe", workdir="/tmp/w", schema_dir="/tmp/s", port=18521
        )


@given(
    with_delim=st.booleans(),
    pre=st.lists(st.sampled_from(["a", "--x", "ü", "", "-w"]), max_size=3),
    post=st.lists(st.sampled_from(["p", "--opt", "ü", ""]), max_size=3),
)
@settings(max_examples=30, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_cli_parse_args_signature_and_split(monkeypatch, with_delim, pre, post):
    import pipen_board.cli as cli_mod
    from panpath import PanPath

    argv = ["prog", *pre]
    if with_delim:
        argv += ["--", *post]
    with monkeypatch.context() as m:
        m.setattr(sys, "argv", argv)
        parser = _FakeParser()
        plugin = object.__new__(cli_mod.PipenCliBoardPlugin)
        plugin.parser = parser
        parsed = asyncio.run(plugin.parse_args([], []))

    assert parser.received == pre
    assert parsed.pipeline_args == (post if with_delim else [])
    assert isinstance(parsed.workdir, PanPath)
    assert isinstance(parsed.schema_dir, PanPath)


def test_cli_dev_logger_level(monkeypatch):
    import pipen_board.cli as cli_mod
    from pipen_board import defaults
    import pipen_board.quart_app as quart_app_mod
    import quart.utils as quart_utils

    class _FakeApp:
        async def run_task(self, **kwargs):
            return None

    async def _fake_observe(sleep, event):
        return None

    old_level = defaults.logger.level
    try:
        for loglevel in ("auto", "debug", "info", "warning", "error", "critical"):
            for dev in (False, True):
                with monkeypatch.context() as m:
                    m.setattr(quart_utils, "restart", lambda: None, raising=False)
                    m.setattr(
                        quart_utils, "observe_changes", _fake_observe, raising=False
                    )
                    m.setattr(quart_app_mod, "get_app", lambda args: _FakeApp())
                    plugin = object.__new__(cli_mod.PipenCliBoardPlugin)
                    args = SimpleNamespace(loglevel=loglevel, dev=dev, port=18521)
                    asyncio.run(plugin.exec_command(args))
                    expected = (
                        (logging.DEBUG if dev else logging.INFO)
                        if loglevel == "auto"
                        else getattr(logging, loglevel.upper())
                    )
                    assert defaults.logger.level == expected
    finally:
        defaults.logger.setLevel(old_level)


@given(port=st.integers(1024, 65535))
@settings(max_examples=5, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_cli_quart_reloader_delegation(monkeypatch, port):
    import pipen_board.cli as cli_mod
    from pipen_board import defaults
    import pipen_board.quart_app as quart_app_mod
    import quart.utils as quart_utils

    old_level = defaults.logger.level
    try:
        reload_calls = []
        get_app_calls = []
        with monkeypatch.context() as m:
            m.delattr(quart_utils, "restart", raising=False)
            m.setattr(
                quart_utils,
                "run_reloader",
                lambda: reload_calls.append(1),
                raising=False,
            )
            m.delenv("QUART_RUN_MAIN", raising=False)

            def _boom(args):
                get_app_calls.append(1)
                raise AssertionError("get_app called before reloader re-exec")

            m.setattr(quart_app_mod, "get_app", _boom)
            plugin = object.__new__(cli_mod.PipenCliBoardPlugin)
            args = SimpleNamespace(loglevel="auto", dev=True, port=port)
            asyncio.run(plugin.exec_command(args))
        assert reload_calls == [1]
        assert get_app_calls == []

        run_calls = []

        class _FakeApp:
            async def run_task(self, **kwargs):
                run_calls.append(kwargs)
                return None

        async def _obs(sleep, event):
            return None

        with monkeypatch.context() as m:
            m.delattr(quart_utils, "restart", raising=False)
            m.setattr(
                quart_utils,
                "run_reloader",
                lambda: reload_calls.append(2),
                raising=False,
            )
            m.setenv("QUART_RUN_MAIN", "true")
            m.setattr(quart_app_mod, "get_app", lambda args: _FakeApp())
            m.setattr(quart_utils, "observe_changes", _obs, raising=False)
            plugin = object.__new__(cli_mod.PipenCliBoardPlugin)
            args = SimpleNamespace(loglevel="auto", dev=True, port=port)
            asyncio.run(plugin.exec_command(args))
        assert reload_calls == [1]
        assert len(run_calls) == 1
        assert run_calls[0]["debug"] is True
    finally:
        defaults.logger.setLevel(old_level)


def test_defaults_logger_isolated_from_pipen_file_logger():
    from pipen_board import defaults, plugin
    from rich.logging import RichHandler

    plog = getattr(plugin.logger, "logger", plugin.logger)
    assert defaults.logger.name == f"pipen-{defaults.NAME}" == "pipen-board"
    assert plog is not defaults.logger
    assert plog.name != defaults.logger.name
    assert any(isinstance(h, RichHandler) for h in defaults.logger.handlers)
