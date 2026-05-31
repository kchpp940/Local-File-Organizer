from app.task_context import TaskContext
from app.strategies.factory import StrategyFactory
from app.user_input import (
    get_mode_selection,
    confirm_proceed,
    try_another_mode,
    ask_rollback,
)
from data_processing_common import execute_operations
from app import manifest_handler


def run_organize_task(context: TaskContext) -> bool:
    while True:
        context.operations = []

        if context.profile_name:
            context.apply_profile()
            strategy = StrategyFactory.get_strategy(context.mode)
        else:
            mode = get_mode_selection()
            context.mode = mode
            strategy = StrategyFactory.get_strategy(mode)

        strategy.prepare(context)

        strategy.generate_operations(context)

        context.display_proposed_structure()

        if confirm_proceed():
            execute_operations(
                context.operations,
                dry_run=context.dry_run,
                silent=context.silent,
                log_file=context.log_file
            )

            context.manifest_data = manifest_handler.generate_manifest(
                input_path=context.input_path,
                output_path=context.output_path,
                mode=context.mode,
                operations=context.operations,
                profile=context.profile_name,
            )
            manifest_handler.save_manifest(context.manifest_data)

            if not context.dry_run and ask_rollback():
                manifest_handler.rollback_manifest(context.output_path, context.manifest_data)
                print("Rollback completed.")

            return True
        else:
            if try_another_mode():
                continue
            else:
                print("Operation canceled by the user.")
                return False
