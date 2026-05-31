import os
import time
from typing import List
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn
from data_processing_common import SemanticMetadata

def get_text_from_generator(generator):
    response_text = ""
    try:
        while True:
            response = next(generator)
            choices = response.get('choices', [])
            for choice in choices:
                delta = choice.get('delta', {})
                if 'content' in delta:
                    response_text += delta['content']
    except StopIteration:
        pass
    return response_text

def generate_image_description(image_path, image_inference):
    description_prompt = "Please provide a detailed description of this image, focusing on the main subject and any important details."
    description_generator = image_inference._chat(description_prompt, image_path)
    description = get_text_from_generator(description_generator).strip()
    return description

def process_single_image(image_path, image_inference, text_inference, silent=False, log_file=None) -> SemanticMetadata:
    start_time = time.time()

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn()
    ) as progress:
        task_id = progress.add_task(f"Processing {os.path.basename(image_path)}", total=1.0)
        description = generate_image_metadata(image_path, progress, task_id, image_inference)

    end_time = time.time()
    time_taken = end_time - start_time

    message = (
        f"File: {image_path}\n"
        f"Time taken: {time_taken:.2f} seconds\n"
        f"Description: {description}\n"
    )
    if silent:
        if log_file:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
    else:
        print(message)

    return SemanticMetadata(
        file_path=image_path,
        file_type='image',
        description=description,
        summary=None,
    )

def process_image_files(image_paths, image_inference, text_inference, silent=False, log_file=None) -> List[SemanticMetadata]:
    data_list: List[SemanticMetadata] = []
    for image_path in image_paths:
        data = process_single_image(image_path, image_inference, text_inference, silent=silent, log_file=log_file)
        data_list.append(data)
    return data_list

def generate_image_metadata(image_path, progress, task_id, image_inference):
    description = generate_image_description(image_path, image_inference)
    progress.update(task_id, advance=1.0)
    return description
