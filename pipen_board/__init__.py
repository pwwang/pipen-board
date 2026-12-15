from .version import __version__  # noqa: F401


def __getattr__(name: str):
    if name == "PipenCliBoardPlugin":
        from .cli import PipenCliBoardPlugin

        globals()[name] = PipenCliBoardPlugin
        return PipenCliBoardPlugin

    if name == "PipenBoardPlugin":
        from .plugin import PipenBoardPlugin

        globals()[name] = PipenBoardPlugin
        return PipenBoardPlugin

    if name == "pipen_board_plugin":
        from .plugin import PipenBoardPlugin

        # Need the instance to make self work
        plugin = PipenBoardPlugin()
        globals()["PipenBoardPlugin"] = PipenBoardPlugin
        globals()[name] = plugin
        return plugin

    if name in ("cli", "plugin", "defaults", "quart_app"):
        from importlib import import_module

        module = import_module(f".{name}", __name__)
        globals()[name] = module
        return module

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
