import re
from typing import Dict, List
from data_processing_common import SemanticMetadata, NamingCandidates

def generate_filename_candidate(description, text_inference, file_type='text'):
    prompt = f"""Based on the description below, generate a specific and descriptive filename that captures the essence of the {file_type}.
Limit the filename to a maximum of 3 words. Use nouns and avoid starting with verbs like 'depicts', 'shows', 'presents', etc.
Do not include any data type words like 'text', 'document', 'pdf', 'image', 'jpg', 'png', etc. Use only letters and connect words with underscores.

Description: {description}

Examples:
1. Description: A research paper on the fundamentals of string theory.
   Filename: fundamentals_of_string_theory

2. Description: A photo of a sunset over the mountains.
   Filename: sunset_over_mountains

Now generate the filename.

Output only the filename, without any additional text.

Filename:"""
    response = text_inference.create_completion(prompt)
    raw = response['choices'][0]['text'].strip()
    raw = re.sub(r'^Filename:\s*', '', raw, flags=re.IGNORECASE).strip()
    return raw

def generate_category_candidate(description, text_inference, file_type='text'):
    prompt = f"""Based on the description below, generate a general category or theme that best represents the main subject of this {file_type}.
This will be used as the folder name. Limit the category to a maximum of 2 words. Use nouns and avoid verbs.
Do not include specific details, words from the filename, or any generic terms like 'untitled' or 'unknown'.

Description: {description}

Examples:
1. Description: A research paper on the fundamentals of string theory.
   Category: physics

2. Description: A photo of a sunset over the mountains.
   Category: landscapes

Now generate the category.

Output only the category, without any additional text.

Category:"""
    response = text_inference.create_completion(prompt)
    raw = response['choices'][0]['text'].strip()
    raw = re.sub(r'^Category:\s*', '', raw, flags=re.IGNORECASE).strip()
    return raw

def generate_name_candidates(semantic_list: List[SemanticMetadata], text_inference) -> Dict[str, NamingCandidates]:
    candidates: Dict[str, NamingCandidates] = {}
    for sem in semantic_list:
        name_candidate = generate_filename_candidate(sem.description, text_inference, sem.file_type)
        category_candidate = generate_category_candidate(sem.description, text_inference, sem.file_type)
        candidates[sem.file_path] = NamingCandidates(
            name_candidate=name_candidate,
            category_candidate=category_candidate,
        )
    return candidates
