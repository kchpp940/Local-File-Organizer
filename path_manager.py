import os
import shutil
from dataclasses import dataclass
from datetime import datetime

ORGANIZE_ROOT = ".organize"
RUNS_DIR = "runs"
LOGS_DIR = "logs"
MANIFESTS_DIR = "manifests"
TEMP_DIR = "temp"
DRY_RUN_DIR = "dry_run"
ROLLBACK_DIR = "rollback_history"
LATEST_LINK = "latest"


@dataclass
class RunPaths:
    run_id: str
    base_path: str
    root: str
    run_dir: str
    logs: str
    manifests: str
    temp: str
    dry_run: str
    rollback_history: str
    latest: str

    def log_file(self, filename=None):
        if filename is None:
            filename = f"run_{self.run_id}.log"
        return os.path.join(self.logs, filename)

    def manifest_file(self, filename=None):
        if filename is None:
            filename = f"manifest_{self.run_id}.json"
        return os.path.join(self.manifests, filename)

    def temp_file(self, filename):
        return os.path.join(self.temp, filename)

    def dry_run_file(self, filename=None):
        if filename is None:
            filename = f"preview_{self.run_id}.json"
        return os.path.join(self.dry_run, filename)

    def rollback_file(self, timestamp=None):
        if timestamp is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return os.path.join(self.rollback_history, f"rolled_back_{timestamp}.json")


def get_organize_root(base_path=None):
    if base_path is None:
        base_path = os.getcwd()
    return os.path.join(base_path, ORGANIZE_ROOT)


def get_runs_dir(base_path=None):
    return os.path.join(get_organize_root(base_path), RUNS_DIR)


def create_run_paths(base_path=None) -> RunPaths:
    if base_path is None:
        base_path = os.getcwd()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    runs_dir = get_runs_dir(base_path)
    run_dir = os.path.join(runs_dir, timestamp)
    root = get_organize_root(base_path)
    rollback_history = os.path.join(root, ROLLBACK_DIR)
    latest = os.path.join(root, LATEST_LINK)

    subdirs = [
        run_dir,
        os.path.join(run_dir, LOGS_DIR),
        os.path.join(run_dir, MANIFESTS_DIR),
        os.path.join(run_dir, TEMP_DIR),
        os.path.join(run_dir, DRY_RUN_DIR),
        rollback_history,
    ]
    for d in subdirs:
        os.makedirs(d, exist_ok=True)

    try:
        if os.path.islink(latest):
            os.remove(latest)
        elif os.path.exists(latest):
            shutil.rmtree(latest)
        os.symlink(run_dir, latest)
    except (OSError, AttributeError):
        pass

    return RunPaths(
        run_id=timestamp,
        base_path=base_path,
        root=root,
        run_dir=run_dir,
        logs=os.path.join(run_dir, LOGS_DIR),
        manifests=os.path.join(run_dir, MANIFESTS_DIR),
        temp=os.path.join(run_dir, TEMP_DIR),
        dry_run=os.path.join(run_dir, DRY_RUN_DIR),
        rollback_history=rollback_history,
        latest=latest,
    )


def get_latest_run_paths(base_path=None) -> RunPaths:
    root = get_organize_root(base_path)
    latest_link = os.path.join(root, LATEST_LINK)
    if os.path.islink(latest_link) and os.path.exists(latest_link):
        run_dir = os.path.realpath(latest_link)
        run_id = os.path.basename(run_dir)
        return RunPaths(
            run_id=run_id,
            base_path=base_path or os.getcwd(),
            root=root,
            run_dir=run_dir,
            logs=os.path.join(run_dir, LOGS_DIR),
            manifests=os.path.join(run_dir, MANIFESTS_DIR),
            temp=os.path.join(run_dir, TEMP_DIR),
            dry_run=os.path.join(run_dir, DRY_RUN_DIR),
            rollback_history=os.path.join(root, ROLLBACK_DIR),
            latest=latest_link,
        )
    return None


def cleanup_runs(base_path=None, keep_latest_n=5):
    runs_dir = get_runs_dir(base_path)
    if not os.path.exists(runs_dir):
        return []

    runs = sorted([d for d in os.listdir(runs_dir) if os.path.isdir(os.path.join(runs_dir, d))])
    runs_to_remove = runs[:-keep_latest_n] if len(runs) > keep_latest_n else []

    removed = []
    for run_name in runs_to_remove:
        run_path = os.path.join(runs_dir, run_name)
        try:
            shutil.rmtree(run_path)
            removed.append(run_name)
        except Exception:
            pass

    return removed
