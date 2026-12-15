from __future__ import annotations

import asyncio
import itertools
import json
from pathlib import Path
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


@given(
    path=st.text(alphabet="abc_-ü /", max_size=15).filter(
        lambda p: p.count("/") < 2
    )
)
@settings(max_examples=30, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_additional_gh_url_strict_validation(tmp_path, monkeypatch, path):
    with monkeypatch.context() as m:
        import pipen_board.data_manager as dm

        m.setattr(dm, "gettempdir", lambda: str(tmp_path))
        url = "gh://" + path
        try:
            asyncio.run(dm._load_additional(url))
        except ValueError as exc:
            assert "Invalid gh:// URL" in str(exc)
        else:
            raise AssertionError(f"expected ValueError for malformed gh URL {url!r}")


class _FakeStdinRuntimeError:
    def __init__(self, attempts):
        self.attempts = attempts

    def write(self, data):
        self.attempts.append(data)
        raise RuntimeError("process exited early")

    def close(self):
        pass


class _FakeStdout:
    def __init__(self, lines):
        self._lines = list(lines)

    async def readline(self):
        if self._lines:
            return self._lines.pop(0)
        return b""


class _FakeSubprocess:
    def __init__(self, lines, code, attempts):
        self.stdin = _FakeStdinRuntimeError(attempts)
        self.stdout = _FakeStdout(lines)
        self.pid = 4242
        self._code = code

    async def wait(self):
        return self._code


@given(
    port=st.integers(1, 65535),
    exit_code=st.integers(-3, 5),
    notes=st.lists(
        st.text(alphabet="abc ü\n", min_size=1, max_size=10), max_size=4
    ),
)
@settings(max_examples=25, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_run_pipeline_early_failure(monkeypatch, port, exit_code, notes):
    with monkeypatch.context() as m:
        import pipen_board.data_manager as dm

        attempts = []
        fake_proc = _FakeSubprocess(
            [n.encode("utf-8") for n in notes], exit_code, attempts
        )
        created = []

        async def _fake_create_shell(command, **kwargs):
            created.append((command, kwargs))
            return fake_proc

        m.setattr(dm.asyncio, "create_subprocess_shell", _fake_create_shell)
        manager = dm.DataManager()
        asyncio.run(manager.run_pipeline("some-cmd", port, {"web": None}))

        assert created and created[0][0] == "some-cmd"
        assert attempts == [f"pipen-board:{port}\n".encode()]
        assert manager._run_data[dm.SECTION_LOG] == "".join(notes)
        if exit_code == 0:
            assert manager._run_data["FINISHED"] is True
        else:
            assert manager._run_data["FINISHED"] == "error"
        assert manager.running is False


@given(
    job=st.integers(0, 3),
    entries=st.dictionaries(
        st.text(alphabet="abc_-ü", min_size=1, max_size=6),
        st.sampled_from(["file", "dir"]),
        min_size=0,
        max_size=4,
    ),
)
@settings(max_examples=20, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_job_tree_matches_job_directory(tmp_path, monkeypatch, job, entries):
    with monkeypatch.context() as m:
        import pipen_board.apis as apis

        base = _case_dir(tmp_path)
        workdir = base / "work"
        name_dir = "Pipe-ü"
        proc_name = "proc-1"
        jobdir = workdir / name_dir / proc_name / str(job)
        exists = job % 2 == 0
        if exists:
            jobdir.mkdir(parents=True)
            for fname, kind in entries.items():
                if kind == "file":
                    (jobdir / fname).write_text("content", encoding="utf-8")
                else:
                    sub = jobdir / fname
                    sub.mkdir()
                    (sub / "child-ü.txt").write_text("child", encoding="utf-8")
        decoy = workdir / name_dir / proc_name / str(job + 10)
        decoy.mkdir(parents=True)
        (decoy / "decoy.txt").write_text("no", encoding="utf-8")

        payload = {"name": name_dir, "proc": proc_name, "job": job}

        class _Req:
            def __init__(self):
                self.cli_args = SimpleNamespace(workdir=str(workdir))

            async def get_json(self):
                return payload

        m.setattr(apis, "request", _Req())
        tree = asyncio.run(apis.job_get_tree())
        if not exists:
            assert tree == []
            return

        nodes = []

        def walk(items, parent):
            for item in items:
                nodes.append(item)
                child_path = Path(item["full"])
                assert item["text"] == child_path.name
                assert child_path.parent == parent
                if child_path.is_dir():
                    assert "children" in item
                    walk(item["children"], child_path)
                else:
                    assert "children" not in item

        walk(tree, jobdir)
        ids = [n["id"] for n in nodes]
        assert ids == list(range(1, len(ids) + 1))
        expected_paths = {str(p) for p in jobdir.rglob("*")}
        assert {n["full"] for n in nodes} == expected_paths


@given(running=st.one_of(st.just(0), st.integers(1, 9999)))
@settings(max_examples=8, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_run_endpoint_prevents_concurrent_runs(tmp_path, monkeypatch, running):
    with monkeypatch.context() as m:
        import pipen_board.quart_app as qa
        from pipen_board.data_manager import data_manager

        calls = []

        async def _fake_run_pipeline(command, port, ws_clients):
            calls.append((command, port))

        m.setattr(data_manager, "run_pipeline", _fake_run_pipeline)
        m.setattr(data_manager, "running", running)
        base = _case_dir(tmp_path)
        tomlfile = base / "out.toml"
        args = SimpleNamespace(
            port=18521,
            dev=False,
            workdir=str(base),
            schema_dir=str(base),
            pipeline="p",
            pipeline_args=[],
            additional=None,
            loglevel="info",
        )
        app = qa.get_app(args)
        payload = {
            "command": "echo hi",
            "overwriteConfig": True,
            "config": "a=1",
            "tomlfile": str(tomlfile),
        }

        async def _go():
            async with app.test_client() as client:
                resp = await client.post("/api/run", json=payload)
                body = json.loads(await resp.get_data())
                return resp.status_code, body

        status, body = asyncio.run(_go())
        assert status == 200
        if running:
            assert body["ok"] is False
            assert "already running" in body["msg"].lower()
            assert calls == []
        else:
            assert body["ok"] is True
            assert body["msg"] == ""


@given(command=st.one_of(st.none(), st.text(alphabet="abc_-ü ", min_size=1, max_size=10)))
@settings(max_examples=8, deadline=None, database=None, suppress_health_check=SUPPRESS)
def test_rerun_endpoint_requires_command_and_reschedules(
    tmp_path, monkeypatch, command
):
    with monkeypatch.context() as m:
        import pipen_board.quart_app as qa
        from pipen_board.data_manager import data_manager

        calls = []

        async def _fake_run_pipeline(cmd, port, ws_clients):
            calls.append((cmd, port))

        m.setattr(data_manager, "run_pipeline", _fake_run_pipeline)
        m.setattr(data_manager, "_command", command, raising=False)
        base = _case_dir(tmp_path)
        args = SimpleNamespace(
            port=18521,
            dev=False,
            workdir=str(base),
            schema_dir=str(base),
            pipeline="p",
            pipeline_args=[],
            additional=None,
            loglevel="info",
        )
        app = qa.get_app(args)

        async def _go():
            async with app.test_client() as client:
                resp = await client.post("/api/pipeline/rerun", json={})
                body = json.loads(await resp.get_data())
                return resp.status_code, body

        status, body = asyncio.run(_go())
        assert status == 200
        if command is None:
            assert body["ok"] is False
            assert "error" in body and body["error"]
        else:
            assert body["ok"] is True
