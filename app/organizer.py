import os
import time
from typing import List, Dict, Optional, Callable, Any

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from file_utils import (
    collect_file_paths,
    separate_files_by_type,
    read_file_data,
    display_directory_tree
)

from data_processing_common import (
    compute_operations,
    execute_operations,
    process_files_by_date,
    process_files_by_type,
)

from text_data_processing import process_text_files
from image_data_processing import process_image_files
from organize_manifest import save_manifest
from output_filter import filter_specific_output


_image_inference = None
_text_inference = None


def log_message(message: str, silent: bool, log_file: Optional[str]):
    """日志输出（复用现有 silent/log_file 规范）"""
    if silent and log_file:
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(message + '\n')
    else:
        print(message)


def ensure_nltk_data():
    """确保 NLTK 数据已下载"""
    import nltk
    nltk.download('stopwords', quiet=True)
    nltk.download('punkt', quiet=True)
    nltk.download('wordnet', quiet=True)


def _initialize_models():
    """初始化 AI 模型（内部函数，不对外暴露）"""
    global _image_inference, _text_inference

    if _image_inference is None or _text_inference is None:
        from nexa.gguf import NexaVLMInference, NexaTextInference

        model_path = "llava-v1.6-vicuna-7b:q4_0"
        model_path_text = "Llama3.2-3B-Instruct:q3_K_M"

        with filter_specific_output():
            _image_inference = NexaVLMInference(
                model_path=model_path,
                local_path=None,
                stop_words=[],
                temperature=0.3,
                max_new_tokens=3000,
                top_k=3,
                top_p=0.2,
                profiling=False
            )

            _text_inference = NexaTextInference(
                model_path=model_path_text,
                local_path=None,
                stop_words=[],
                temperature=0.5,
                max_new_tokens=3000,
                top_k=3,
                top_p=0.3,
                profiling=False
            )

    return _image_inference, _text_inference


def simulate_directory_tree(operations: List[Dict], base_path: str) -> Dict:
    """模拟目录树（纯工具函数，不修改数据）"""
    tree = {}
    for op in operations:
        rel_path = os.path.relpath(op['destination'], base_path)
        parts = rel_path.split(os.sep)
        current_level = tree
        for part in parts:
            if part not in current_level:
                current_level[part] = {}
            current_level = current_level[part]
    return tree


def print_simulated_tree(tree: Dict, prefix: str = ''):
    """打印模拟的目录树"""
    pointers = ['├── '] * (len(tree) - 1) + ['└── '] if tree else []
    for pointer, key in zip(pointers, tree):
        print(prefix + pointer + key)
        if tree[key]:
            extension = '│   ' if pointer == '├── ' else '    '
            print_simulated_tree(tree[key], prefix + extension)


def plan_by_content(
    file_paths: List[str],
    output_path: str,
    silent: bool = False,
    log_file: Optional[str] = None
) -> List[Dict]:
    """按内容规划 - 只组合现有 process_* 和 compute_operations"""
    ensure_nltk_data()
    image_inference, text_inference = _initialize_models()

    log_message("**----------------------------------------------**", silent, log_file)
    log_message("**       Image inference model initialized      **", silent, log_file)
    log_message("**       Text inference model initialized       **", silent, log_file)
    log_message("**----------------------------------------------**", silent, log_file)

    image_files, text_files = separate_files_by_type(file_paths)

    text_tuples = []
    for fp in text_files:
        text_content = read_file_data(fp)
        if text_content is None:
            log_message(f"不支持或无法读取的文本文件格式: {fp}", silent, log_file)
            continue
        text_tuples.append((fp, text_content))

    data_images = process_image_files(
        image_files, image_inference, text_inference,
        silent=silent, log_file=log_file
    )
    data_texts = process_text_files(
        text_tuples, text_inference,
        silent=silent, log_file=log_file
    )

    renamed_files = set()
    processed_files = set()
    all_data = data_images + data_texts

    return compute_operations(all_data, output_path, renamed_files, processed_files)


def plan_by_date(
    file_paths: List[str],
    output_path: str,
    silent: bool = False,
    log_file: Optional[str] = None
) -> List[Dict]:
    """按日期规划 - 直接调用 process_files_by_date"""
    return process_files_by_date(
        file_paths, output_path,
        silent=silent, log_file=log_file
    )


def plan_by_type(
    file_paths: List[str],
    output_path: str,
    silent: bool = False,
    log_file: Optional[str] = None
) -> List[Dict]:
    """按类型规划 - 直接调用 process_files_by_type"""
    return process_files_by_type(
        file_paths, output_path,
        silent=silent, log_file=log_file
    )


def plan_operations(
    mode: str,
    file_paths: List[str],
    output_path: str,
    silent: bool = False,
    log_file: Optional[str] = None
) -> List[Dict]:
    """规划文件操作 - 按模式分发到现有规划函数

    不定义新格式，直接返回现有 operation 格式：
    {
        'source': str,
        'destination': str,
        'link_type': str,
        ... (其他现有字段)
    }
    """
    if mode == 'content':
        return plan_by_content(file_paths, output_path, silent, log_file)
    elif mode == 'date':
        return plan_by_date(file_paths, output_path, silent, log_file)
    elif mode == 'type':
        return plan_by_type(file_paths, output_path, silent, log_file)
    else:
        raise ValueError(f"不支持的整理模式: {mode}")


class OrganizeResult:
    """整理结果容器（仅作为返回值，不定义新格式）"""

    def __init__(self):
        self.success = False
        self.mode: Optional[str] = None
        self.input_path: Optional[str] = None
        self.output_path: Optional[str] = None
        self.file_count = 0
        self.operations: List[Dict] = []
        self.simulated_tree: Optional[Dict] = None
        self.manifest_path: Optional[str] = None
        self.errors: List[str] = []
        self.execution_time = 0.0


def organize_files(
    input_path: str,
    output_path: Optional[str],
    mode: str,
    silent: bool = False,
    log_file: Optional[str] = None,
    profile: Optional[str] = None,
    confirm_callback: Optional[Callable[[List[Dict], Dict], bool]] = None,
    pre_collect_callback: Optional[Callable[[], None]] = None,
    post_plan_callback: Optional[Callable[[List[Dict], Dict], None]] = None
) -> OrganizeResult:
    """统一的文件整理编排函数（纯编排，不定义新规则）

    流程：收集文件 -> 规划（调用 plan_* -> 现有 process_*）
          -> 执行（调用 execute_operations）-> 记录（调用 organize_manifest.save_manifest）

    所有数据格式均复用现有模块定义，不在此层新增。
    """
    result = OrganizeResult()
    result.mode = mode
    result.input_path = os.path.abspath(input_path)
    result.output_path = os.path.abspath(
        output_path or os.path.join(os.path.dirname(result.input_path), 'organized_folder')
    )

    start_time = time.time()

    try:
        if pre_collect_callback:
            pre_collect_callback()

        log_message(f"输入路径已确认: {result.input_path}", silent, log_file)
        log_message(f"输出路径已设置为: {result.output_path}", silent, log_file)
        if not silent:
            log_message("-" * 50, silent, log_file)

        collect_start = time.time()
        file_paths = collect_file_paths(result.input_path)
        collect_end = time.time()

        log_message(
            f"收集文件耗时: {collect_end - collect_start:.2f} 秒",
            silent, log_file
        )
        log_message(f"共找到 {len(file_paths)} 个文件", silent, log_file)

        if not silent:
            log_message("-" * 50, silent, log_file)
            log_message("整理前的目录结构:", silent, log_file)
            display_directory_tree(result.input_path)
            log_message("*" * 50, silent, log_file)

        if not silent:
            if mode == 'content':
                log_message("检查模型是否已下载，如未下载则自动开始下载...", silent, log_file)

        operations = plan_operations(
            mode, file_paths, result.output_path,
            silent=silent, log_file=log_file
        )
        result.operations = operations
        result.file_count = len(operations)

        simulated_tree = simulate_directory_tree(operations, result.output_path)
        result.simulated_tree = simulated_tree

        log_message("-" * 50, silent, log_file)
        log_message("建议的目录结构:", silent, log_file)
        if not silent:
            print(os.path.abspath(result.output_path))
            print_simulated_tree(simulated_tree)
        log_message("-" * 50, silent, log_file)

        if post_plan_callback:
            post_plan_callback(operations, simulated_tree)

        if confirm_callback and not confirm_callback(operations, simulated_tree):
            log_message("用户取消操作", silent, log_file)
            return result

        os.makedirs(result.output_path, exist_ok=True)

        log_message("执行文件操作...", silent, log_file)
        execute_operations(
            operations,
            dry_run=False,
            silent=silent,
            log_file=log_file
        )

        result.manifest_path = save_manifest(
            result.output_path,
            result.input_path,
            operations,
            mode,
            profile=profile
        )

        result.success = True
        log_message("-" * 50, silent, log_file)
        log_message("文件整理成功完成", silent, log_file)
        log_message("-" * 50, silent, log_file)

    except Exception as e:
        result.errors.append(str(e))
        log_message(f"执行失败: {e}", silent, log_file)

    result.execution_time = time.time() - start_time
    return result
