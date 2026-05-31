from app.strategies.base import OrganizeStrategy
from app.task_context import TaskContext
from app.model_manager import ModelManager
from file_utils import separate_files_by_type, read_file_data
from image_data_processing import process_image_files
from text_data_processing import process_text_files
from data_processing_common import compute_operations


class ContentStrategy(OrganizeStrategy):
    def prepare(self, context: TaskContext) -> None:
        model_manager = ModelManager()
        model_manager.ensure_initialized(silent=context.silent)

        if not context.silent:
            print("*" * 50)
            print("The file upload was successful. Processing may take a few minutes.")
            print("*" * 50)

    def generate_operations(self, context: TaskContext) -> None:
        model_manager = ModelManager()

        image_files, text_files = separate_files_by_type(context.file_paths)

        text_tuples = []
        for fp in text_files:
            text_content = read_file_data(fp)
            if text_content is None:
                message = f"Unsupported or unreadable text file format: {fp}"
                context.log(message)
                continue
            text_tuples.append((fp, text_content))

        data_images = process_image_files(
            image_files,
            model_manager.image_inference,
            model_manager.text_inference,
            silent=context.silent,
            log_file=context.log_file
        )
        data_texts = process_text_files(
            text_tuples,
            model_manager.text_inference,
            silent=context.silent,
            log_file=context.log_file
        )

        renamed_files = set()
        processed_files = set()
        all_data = data_images + data_texts

        context.operations = compute_operations(
            all_data,
            context.output_path,
            renamed_files,
            processed_files
        )
