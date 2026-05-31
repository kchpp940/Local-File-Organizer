import os
import time
from typing import List
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn
from data_processing_common import SemanticMetadata

def summarize_text_content(text, text_inference):
    prompt = f"""Provide a concise and accurate summary of the following text, focusing on the main ideas and key details.
Limit your summary to a maximum of 150 words.

Text: {text}

Summary:"""
    response = text_inference.create_completion(prompt)
    summary = response['choices'][0]['text'].strip()
    return summary

def process_single_text_file(args, text_inference, silent=False, log_file=None) -> SemanticMetadata:
    file_path, text = args
    start_time = time.time()

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn()
    ) as progress:
        task_id = progress.add_task(f"Processing {os.path.basename(file_path)}", total=1.0)
        summary = generate_text_metadata(text, file_path, progress, task_id, text_inference)

    end_time = time.time()
    time_taken = end_time - start_time

    message = (
        f"File: {file_path}\n"
        f"Time taken: {time_taken:.2f} seconds\n"
        f"Summary: {summary}\n"
    )
    if silent:
        if log_file:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
    else:
        print(message)

    return SemanticMetadata(
        file_path=file_path,
        file_type='text',
        description=summary,
        summary=summary,
    )

def process_text_files(text_tuples, text_inference, silent=False, log_file=None) -> List[SemanticMetadata]:
    results: List[SemanticMetadata] = []
    for args in text_tuples:
        data = process_single_text_file(args, text_inference, silent=silent, log_file=log_file)
        results.append(data)
    return results

def generate_text_metadata(input_text, file_path, progress, task_id, text_inference):
    summary = summarize_text_content(input_text, text_inference)
    progress.update(task_id, advance=1.0)
    return summary
