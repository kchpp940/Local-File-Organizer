import sys
import os
import contextlib
import logging
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn


class SilentProgress:
    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def add_task(self, description, **kwargs):
        return 0

    def update(self, task_id, **kwargs):
        pass

    def advance(self, task_id, advance=1):
        pass


class OutputManager:
    _instance_counter = 0

    def __init__(self, silent=False, log_file=None):
        OutputManager._instance_counter += 1
        self.silent = silent
        self.log_file = log_file
        self._original_stdout = sys.stdout
        self._original_stderr = sys.stderr
        self._logger = None

        if log_file:
            self._logger = logging.getLogger(f'file_organizer_{OutputManager._instance_counter}')
            self._logger.setLevel(logging.DEBUG)
            handler = logging.FileHandler(log_file, mode='a')
            handler.setFormatter(
                logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            )
            self._logger.addHandler(handler)
            self._logger.propagate = False

    def log(self, message):
        if self.silent:
            if self._logger:
                self._logger.info(message)
        else:
            self._original_stdout.write(message + '\n')
            self._original_stdout.flush()

    def user_prompt(self, message):
        self._original_stdout.write(message + '\n')
        self._original_stdout.flush()

    def user_input(self, prompt):
        self._original_stdout.write(prompt)
        self._original_stdout.flush()
        return input('')

    def error(self, message):
        if self._logger:
            self._logger.error(message)
        if not self.silent:
            self._original_stderr.write('Error: ' + message + '\n')
            self._original_stderr.flush()

    def create_progress(self, transient=False):
        if self.silent:
            return SilentProgress()
        return Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TimeElapsedColumn(),
            transient=transient,
        )

    def separator(self, char='-', length=50):
        self.log(char * length)

    @contextlib.contextmanager
    def suppress_output(self):
        if not self.silent:
            yield
            return

        if self.log_file:
            tee = _TeeWriter(self.log_file, self._original_stdout)
            sys.stdout = tee
            sys.stderr = tee
        else:
            devnull = _DevNull()
            sys.stdout = devnull
            sys.stderr = devnull

        try:
            yield
        finally:
            sys.stdout = self._original_stdout
            sys.stderr = self._original_stderr


class _DevNull:
    def write(self, x):
        pass

    def flush(self):
        pass


class _TeeWriter:
    def __init__(self, log_path, fallback):
        self._log_path = log_path
        self._fallback = fallback

    def write(self, x):
        try:
            with open(self._log_path, 'a') as f:
                f.write(x)
        except Exception:
            pass

    def flush(self):
        pass
