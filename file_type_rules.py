"""
File type rules loader.
Reads all rules from config/profiles.json — no hardcoded definitions.
Usage:
    rules = load_profile("my_test_profile")
    rules.is_image_file("photo.jpg")
"""

import json
import os

_CONFIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config')
_DEFAULT_CONFIG_PATH = os.path.join(_CONFIG_DIR, 'profiles.json')


class FileTypeRules:
    """
    Rules accessor built entirely from a profile dict.
    No static/hardcoded data — everything comes from the profile JSON.
    """

    def __init__(self, profile_data):
        self._raw = profile_data
        self._image_extensions = set(profile_data.get('image_extensions', []))
        self._text_extensions = set(profile_data.get('text_extensions', []))
        self._reader_mapping = profile_data.get('reader_mapping', {})
        self._readme_extensions = set(profile_data.get('readme_extensions', []))
        self._type_subfolders = profile_data.get('type_subfolders', {})
        self._ext_to_folder = {}
        for folder, exts in self._type_subfolders.items():
            for ext in exts:
                self._ext_to_folder[ext] = folder
        self._all_extensions = self._image_extensions | self._text_extensions

    @property
    def raw(self):
        return self._raw

    @property
    def image_extensions(self):
        return self._image_extensions

    @property
    def text_extensions(self):
        return self._text_extensions

    @property
    def readme_extensions(self):
        return self._readme_extensions

    @property
    def type_subfolders(self):
        return self._type_subfolders

    @property
    def reader_mapping(self):
        return self._reader_mapping

    def get_extensions_for_sanitize(self):
        return '|'.join(ext.lstrip('.') for ext in self._all_extensions)

    def is_image_file(self, file_path):
        ext = os.path.splitext(file_path.lower())[1]
        return ext in self._image_extensions

    def is_text_file(self, file_path):
        ext = os.path.splitext(file_path.lower())[1]
        return ext in self._text_extensions

    def is_readme_file(self, file_path):
        """Check if a file is a README file based on extension and name."""
        ext = os.path.splitext(file_path.lower())[1]
        if ext not in self._readme_extensions:
            return False
        basename = os.path.basename(file_path).lower()
        return basename.startswith('readme') or basename == f'readme{ext}'

    def get_text_reader_type(self, file_path):
        ext = os.path.splitext(file_path.lower())[1]
        return self._reader_mapping.get(ext)

    def get_text_subfolder(self, file_path):
        ext = os.path.splitext(file_path.lower())[1]
        return self._ext_to_folder.get(ext, 'others')

    def get_file_extension(self, file_path):
        return os.path.splitext(file_path.lower())[1]

    def generate_readme_support_section(self):
        """
        Generate the README "Supported Formats" section text from the current rules.
        This is a documentation helper — not for runtime use during file organization.
        The output can be pasted into the project README to ensure consistency.
        """
        lines = []
        lines.append("## Supported File Formats")
        lines.append("")
        lines.append("### Image Files")
        lines.append("")
        for ext in sorted(self._image_extensions):
            lines.append(f"- `{ext}`")
        lines.append("")
        lines.append("### Text Files")
        lines.append("")
        for ext in sorted(self._text_extensions):
            reader = self._reader_mapping.get(ext, "N/A")
            folder = self._ext_to_folder.get(ext, "others")
            lines.append(f"- `{ext}` — reader: `{reader}`, category: `{folder}`")
        lines.append("")
        lines.append("### README Files")
        lines.append("")
        lines.append("The following formats are recognized as README files (must be named `README` with these extensions):")
        lines.append("")
        for ext in sorted(self._readme_extensions):
            lines.append(f"- `{ext}`")
        lines.append("")
        return '\n'.join(lines)

    def validate_readme_section(self, readme_text):
        """
        Validate that a README text contains the correct support format listing
        matching the current rules. Returns (is_valid, missing_formats, extra_formats).
        This is a documentation helper — not for runtime use.
        """
        found_formats = set()
        import re
        for ext in self._all_extensions:
            if re.search(rf'`{re.escape(ext)}`', readme_text):
                found_formats.add(ext)

        missing = sorted(self._all_extensions - found_formats)
        extra = sorted(found_formats - self._all_extensions)
        is_valid = len(missing) == 0 and len(extra) == 0
        return is_valid, missing, extra


def load_profile(profile_name, config_path=None):
    """
    Load a profile from config/profiles.json and return a FileTypeRules instance.
    This is the only way to create a rules object — no static fallbacks.
    """
    path = config_path or _DEFAULT_CONFIG_PATH
    with open(path, 'r', encoding='utf-8') as f:
        profiles = json.load(f)

    if profile_name not in profiles:
        available = ', '.join(k for k in profiles.keys() if k != 'active_profile')
        raise ValueError(
            f"Profile '{profile_name}' not found in {path}. "
            f"Available profiles: {available}"
        )

    profile = profiles[profile_name]
    rules_data = profile.get('file_type_rules', {})
    return FileTypeRules(rules_data)


def list_profiles(config_path=None):
    """List all available profile names."""
    path = config_path or _DEFAULT_CONFIG_PATH
    with open(path, 'r', encoding='utf-8') as f:
        profiles = json.load(f)
    return sorted([k for k in profiles.keys() if k != 'active_profile'])


def get_active_profile_name(config_path=None):
    """Get the name of the currently active profile."""
    path = config_path or _DEFAULT_CONFIG_PATH
    with open(path, 'r', encoding='utf-8') as f:
        profiles = json.load(f)
    return profiles.get('active_profile')


def set_active_profile(profile_name, config_path=None):
    """Set the active profile and persist to the config file."""
    path = config_path or _DEFAULT_CONFIG_PATH
    with open(path, 'r', encoding='utf-8') as f:
        profiles = json.load(f)

    available = [k for k in profiles.keys() if k != 'active_profile']
    if profile_name not in available:
        raise ValueError(
            f"Profile '{profile_name}' not found. Available: {', '.join(available)}"
        )

    profiles['active_profile'] = profile_name
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(profiles, f, indent=2)

    return True


def load_active_profile(config_path=None):
    """Load the currently active profile."""
    active_name = get_active_profile_name(config_path)
    if not active_name:
        raise ValueError("No active_profile set in config.")
    return load_profile(active_name, config_path)
