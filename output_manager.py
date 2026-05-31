import sys
import contextlib
from typing import Optional, ContextManager
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn, TaskID


class OutputManager:
    def __init__(self, silent: bool = False, log_file: Optional[str] = None, dry_run: bool = False):
        self.silent = silent
        self.log_file = log_file
        self.dry_run = dry_run
        self._progress = None
        self._log_buffer = []

    @classmethod
    def from_params(cls, output_manager=None, silent=False, log_file=None, dry_run=False):
        if output_manager is not None:
            return output_manager
        return cls(silent=silent, log_file=log_file, dry_run=dry_run)

    def _write_to_file(self, message: str) -> None:
        if self.log_file:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(message + '\n')

    def print(self, message: str = '', end: str = '\n') -> None:
        full_message = message + end if end != '\n' else message
        if self.silent:
            if self.log_file:
                self._write_to_file(message)
        else:
            print(message, end=end)

    def info(self, message: str) -> None:
        self.print(message)

    def error(self, message: str) -> None:
        self.print(f"Error: {message}")

    def warning(self, message: str) -> None:
        self.print(f"Warning: {message}")

    def success(self, message: str) -> None:
        self.print(message)

    def separator(self, char: str = '-', length: int = 50) -> None:
        self.print(char * length)

    def model_init_output(self) -> None:
        self.separator('*')
        self.print("**       Image inference model initialized      **")
        self.print("**       Text inference model initialized       **")
        self.separator('*')

    def create_progress(self, transient: bool = True) -> Progress:
        if self._progress is None:
            self._progress = Progress(
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TimeElapsedColumn(),
                transient=transient,
                disable=self.silent
            )
        return self._progress

    def progress_context(self, transient: bool = True) -> ContextManager[Progress]:
        progress = self.create_progress(transient)
        return _ProgressContext(progress)

    def add_progress_task(self, description: str, total: float = 100.0) -> TaskID:
        if self._progress is None:
            self.create_progress()
        return self._progress.add_task(description, total=total)

    def update_progress(self, task_id: TaskID, advance: float = 1.0) -> None:
        if self._progress:
            self._progress.update(task_id, advance=advance)

    def close_progress(self) -> None:
        if self._progress:
            self._progress.stop()
            self._progress = None

    @contextlib.contextmanager
    def filter_output(self):
        if self.silent:
            original_stdout = sys.stdout

            class DummyFile:
                def write(self, x): pass
                def flush(self): pass

            sys.stdout = DummyFile()
            try:
                yield
            finally:
                sys.stdout = original_stdout
        else:
            yield

    def log_operation(self, message: str) -> None:
        if self.dry_run:
            self.print(f"Dry run: {message}")
        else:
            self.print(message)


class _ProgressContext:
    def __init__(self, progress: Progress):
        self._progress = progress

    def __enter__(self) -> Progress:
        self._progress.start()
        return self._progress

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._progress.stop()
        return False


@contextlib.contextmanager
def filter_specific_output():
    original_stdout = sys.stdout

    class DummyFile:
        def write(self, x): pass
        def flush(self): pass

    sys.stdout = DummyFile()
    try:
        yield
    finally:
        sys.stdout = original_stdout
