from app.strategies.base import OrganizeStrategy
from app.task_context import TaskContext
from data_processing_common import process_files_by_type


class TypeStrategy(OrganizeStrategy):
    def prepare(self, context: TaskContext) -> None:
        pass

    def generate_operations(self, context: TaskContext) -> None:
        context.operations = process_files_by_type(
            context.file_paths,
            context.output_path,
            dry_run=context.dry_run,
            silent=context.silent,
            log_file=context.log_file,
            file_type_rules=context.file_type_rules,
        )
