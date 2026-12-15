# New bugs found in current code

## 1. `parse_args()` discards the result of `expanduser()` for workdir and schema_dir

Expected: `~` in `--workdir` / `--schema-dir` is expanded to the user's home directory.
Actual: `parsed.workdir` and `parsed.schema_dir` remain `LocalPath('~')` because `PanPath(...).expanduser()` returns a new path and the calls in `pipen_board/cli.py:121` and `pipen_board/cli.py:124` discard the return value.

```python
import asyncio, sys
from types import SimpleNamespace
import pipen_board.cli as cli

class Parser:
    def parse_args(self, args=None):
        return SimpleNamespace(pipeline="p", workdir="~", schema_dir="~")

plugin = object.__new__(cli.PipenCliBoardPlugin)
plugin.parser = Parser()
sys.argv = ["prog", "p"]
parsed = asyncio.run(plugin.parse_args([], []))
print(parsed.workdir, parsed.schema_dir)  # LocalPath('~') LocalPath('~')
```

## 2. `_get_config_data()` mutates the module-level `PIPELINE_OPTIONS` defaults

Expected: building config data for one pipeline does not mutate `pipen_board.defaults.PIPELINE_OPTIONS`; later calls for multi-process pipelines do not inherit single-process options.
Actual: `data[SECTION_PIPELINE_OPTIONS] = PIPELINE_OPTIONS.copy()` (shallow copy) shares nested dicts, and `_get_config_data()` / `_get_default()` mutate them in place (adding `args_flatten` for a single-process pipeline and `default` keys). Subsequent calls for multi-process pipelines keep the leaked `args_flatten` option.

```python
import asyncio, copy
from types import SimpleNamespace
import pipen_board.data_manager as dm
from pipen_board import defaults

class Proc:
    _board_anno = {"Summary": {"short": "s", "long": "l"}}
    def __init__(self, name):
        self.name = name
        self.lang = "python"
        self.size = 1
        self.__meta__ = {"procgroup": None}

pipe = SimpleNamespace(
    name="Pipe", desc="d", outdir="/tmp/out",
    config=SimpleNamespace(plugin_opts={}), procs=[Proc("P1")], starts=[],
)
pipe.starts = pipe.procs
before = copy.deepcopy(defaults.PIPELINE_OPTIONS)
async def fake_load(desc, argv1p=None):
    return pipe
dm.load_pipeline = fake_load
dm.annotate = lambda obj: getattr(obj, "_board_anno", {"Summary": {"short": "s", "long": "l"}})
args = SimpleNamespace(pipeline="p.py:P", pipeline_args=[], additional=None, dev=False)
data = asyncio.run(dm._get_config_data(args, None))
print("args_flatten in config:", "args_flatten" in data["PIPELINE_OPTIONS"]["plugin_opts"]["value"])
print("global defaults mutated:", defaults.PIPELINE_OPTIONS != before)
# True True
```
