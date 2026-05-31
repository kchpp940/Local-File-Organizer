from app.strategies.base import OrganizeStrategy
from app.task_context import TaskContext
from data_processing_common import process_files_by_date


class DateStrategy(OrganizeStrategy):
    def prepare(self, context: TaskContext) -> None:
        pass

    def generate_operations(self, context: TaskContext) -> None:
        context.operations = process_files_by_date(
            context.file_paths,
            context.output_path,
            dry_run=context.dry_run,
            silent=context.silent,
            log_file=context.log_file,
        )
