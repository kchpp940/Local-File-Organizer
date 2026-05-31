import os
import json

PROFILES_PATH = os.path.join(os.path.dirname(__file__), 'config', 'profiles.json')

DEFAULT_FILE_TYPE_RULES = {
    "image_extensions": [
        ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp", ".svg", ".ico", ".heic"
    ],
    "text_extensions": [
        ".txt", ".md", ".docx", ".doc", ".pdf", ".xls", ".xlsx", ".ppt", ".pptx",
        ".csv", ".epub", ".mobi", ".azw", ".azw3"
    ],
    "code_extensions": [
        ".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".hpp", ".html", ".css",
        ".json", ".yaml", ".yml", ".toml", ".ini", ".sh"
    ],
    "archive_extensions": [
        ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar", ".iso"
    ],
    "audio_extensions": [
        ".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"
    ],
    "video_extensions": [
        ".mp4", ".avi", ".mkv", ".mov"
    ],
    "type_subfolders": {
        "image_files": {
            "photos": [".jpg", ".jpeg", ".heic"],
            "graphics": [".png", ".gif", ".svg", ".webp"],
            "icons": [".ico"]
        },
        "text_files": {
            "plain_text_files": [".txt", ".md"],
            "doc_files": [".doc", ".docx"],
            "pdf_files": [".pdf"],
            "xls_files": [".xls", ".xlsx"],
            "ppt_files": [".ppt", ".pptx"],
            "csv_files": [".csv"],
            "ebooks": [".epub", ".mobi", ".azw", ".azw3"]
        },
        "code_files": {
            "python_files": [".py"],
            "web_files": [".html", ".css", ".js"],
            "config_files": [".json", ".yaml", ".yml", ".toml", ".ini"],
            "other_code": [".ts", ".java", ".c", ".cpp", ".h", ".hpp", ".sh"]
        },
        "archive_files": {
            "zip_files": [".zip"],
            "other_archives": [".tar", ".gz", ".bz2", ".xz", ".7z", ".rar", ".iso"]
        },
        "audio_files": {},
        "video_files": {}
    },
    "content_category_mapping": {
        "image_files": "images",
        "text_files": "documents",
        "code_files": "code",
        "archive_files": "archives",
        "audio_files": "audio",
        "video_files": "videos"
    }
}


def load_profiles():
    """Load all profiles from config file."""
    if os.path.exists(PROFILES_PATH):
        try:
            with open(PROFILES_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_profiles(profiles):
    """Save all profiles to config file."""
    os.makedirs(os.path.dirname(PROFILES_PATH), exist_ok=True)
    with open(PROFILES_PATH, 'w', encoding='utf-8') as f:
        json.dump(profiles, f, indent=2, ensure_ascii=False)


def _deep_merge_dict(defaults, user):
    """Deep merge two dicts, user values override defaults recursively."""
    result = dict(defaults)
    for key, value in user.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge_dict(result[key], value)
        else:
            result[key] = value
    return result


def _detect_type_subfolders_format(subs):
    """Detect if type_subfolders is new (nested) or old (flat) format.
    Returns 'new', 'old', or 'mixed'.
    """
    if not subs:
        return 'old'
    has_new = False
    has_old = False
    for v in subs.values():
        if isinstance(v, dict):
            has_new = True
        elif isinstance(v, list):
            has_old = True
    if has_new and has_old:
        return 'mixed'
    return 'new' if has_new else 'old'


def merge_file_type_rules(user_rules):
    """Merge user-provided file_type_rules with defaults."""
    merged = dict(DEFAULT_FILE_TYPE_RULES)
    if user_rules:
        for key in user_rules:
            if key == 'type_subfolders':
                user_fmt = _detect_type_subfolders_format(user_rules[key])
                default_fmt = _detect_type_subfolders_format(merged[key])
                if user_fmt != default_fmt:
                    merged[key] = user_rules[key]
                else:
                    merged[key] = _deep_merge_dict(merged[key], user_rules[key])
            elif key in merged and isinstance(merged[key], dict) and isinstance(user_rules[key], dict):
                merged[key] = _deep_merge_dict(merged[key], user_rules[key])
            else:
                merged[key] = user_rules[key]
    return merged


def get_profile_names():
    """Get list of all profile names."""
    return list(load_profiles().keys())


def get_profile(profile_name):
    """Get a profile by name. Returns dict with profile data or empty dict."""
    return load_profiles().get(profile_name, {})


def save_profile(profile_name, profile_data):
    """Save or update a profile."""
    profiles = load_profiles()
    profiles[profile_name] = profile_data
    save_profiles(profiles)


def delete_profile(profile_name):
    """Delete a profile (cannot delete 'default')."""
    if profile_name == 'default':
        return False
    profiles = load_profiles()
    if profile_name in profiles:
        del profiles[profile_name]
        save_profiles(profiles)
        return True
    return False


def get_file_type_rules(profile_name='default'):
    """Load and merge file_type_rules for a given profile."""
    profiles = load_profiles()
    profile = profiles.get(profile_name, {})
    user_rules = profile.get('file_type_rules', None)
    return merge_file_type_rules(user_rules)


def get_extension_to_folder_map(file_type_rules):
    """Build a flat mapping from file extension to target folder path.
    Supports two type_subfolders formats:
      - New: {top_folder: {sub_folder: [extensions]}}
      - Old (flat): {sub_folder: [extensions]}
    """
    ext_map = {}
    type_subfolders = file_type_rules.get('type_subfolders', {})

    fmt = _detect_type_subfolders_format(type_subfolders)

    if fmt == 'new':
        for top_folder, subfolders in type_subfolders.items():
            for sub_folder, extensions in subfolders.items():
                if extensions:
                    for ext in extensions:
                        ext_map[ext.lower()] = os.path.join(top_folder, sub_folder)
                else:
                    default_sub = os.path.join(top_folder, top_folder)
                    category_ext_list = f"{top_folder.replace('_files', '')}_extensions"
                    if category_ext_list in file_type_rules:
                        for ext in file_type_rules[category_ext_list]:
                            ext_lower = ext.lower()
                            if ext_lower not in ext_map:
                                ext_map[ext_lower] = default_sub
    else:
        for sub_folder, extensions in type_subfolders.items():
            if extensions:
                for ext in extensions:
                    ext_map[ext.lower()] = sub_folder

    return ext_map


def get_content_category_for_extension(ext, file_type_rules):
    """Get the content category for a given extension.
    Supports two type_subfolders formats.
    """
    ext_lower = ext.lower()
    category_mapping = file_type_rules.get('content_category_mapping', {})
    type_subfolders = file_type_rules.get('type_subfolders', {})

    fmt = _detect_type_subfolders_format(type_subfolders)

    if fmt == 'new':
        for top_folder, subfolders in type_subfolders.items():
            for sub_folder, extensions in subfolders.items():
                if ext_lower in [e.lower() for e in extensions]:
                    return category_mapping.get(top_folder, top_folder)
            category_ext_list = f"{top_folder.replace('_files', '')}_extensions"
            if category_ext_list in file_type_rules:
                if ext_lower in [e.lower() for e in file_type_rules[category_ext_list]]:
                    return category_mapping.get(top_folder, top_folder)
    else:
        for sub_folder, extensions in type_subfolders.items():
            if ext_lower in [e.lower() for e in extensions]:
                return category_mapping.get(sub_folder, sub_folder)

    return 'others'


def get_image_extensions(file_type_rules):
    """Get all image extensions from file_type_rules."""
    return [ext.lower() for ext in file_type_rules.get('image_extensions', [])]


def get_readable_text_extensions(file_type_rules):
    """Get extensions that can be read for content analysis."""
    base_extensions = [
        '.txt', '.md', '.docx', '.doc', '.pdf', '.xls', '.xlsx',
        '.ppt', '.pptx', '.csv', '.html', '.xml', '.json', '.py',
        '.js', '.ts', '.java', '.c', '.cpp', '.yaml', '.yml', '.toml'
    ]
    return base_extensions
