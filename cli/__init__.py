def __getattr__(name):
    if name == "organize_files":
        from cli.organize import organize_files
        return organize_files
    elif name == "gather_interactive_overrides":
        from cli.interactive import gather_interactive_overrides
        return gather_interactive_overrides
    elif name == "main_cli":
        from cli._cli import main_cli
        return main_cli
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
