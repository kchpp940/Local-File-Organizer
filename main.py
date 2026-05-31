from app import (
    ensure_nltk_data,
    get_silent_mode,
    get_profile_selection,
    get_duplicate_strategy,
    get_input_path,
    get_output_path,
    organize_another_directory,
    TaskContext,
    run_organize_task,
)


def main():
    ensure_nltk_data()

    silent_mode = get_silent_mode()
    log_file = 'operation_log.txt' if silent_mode else None
    dry_run = False

    profile_name = get_profile_selection()

    duplicate_mode = get_duplicate_strategy()

    while True:
        input_path = get_input_path(silent=silent_mode, log_file=log_file)
        output_path = get_output_path(input_path, silent=silent_mode, log_file=log_file)

        context = TaskContext(
            input_path=input_path,
            output_path=output_path,
            mode='',
            silent=silent_mode,
            log_file=log_file,
            dry_run=dry_run,
            profile_name=profile_name,
            duplicate_mode=duplicate_mode,
        )

        context.scan_files()

        run_organize_task(context)

        if not organize_another_directory():
            break


if __name__ == '__main__':
    main()
