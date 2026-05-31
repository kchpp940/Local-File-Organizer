import os
import json
from typing import Dict, Optional, Any


CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config')
PROFILES_PATH = os.path.join(CONFIG_DIR, 'profiles.json')


def load_profiles() -> Dict[str, Any]:
    if os.path.exists(PROFILES_PATH):
        with open(PROFILES_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def list_profile_names() -> list:
    return list(load_profiles().keys())


def get_profile(profile_name: str) -> Optional[Dict[str, Any]]:
    profiles = load_profiles()
    return profiles.get(profile_name)


def get_file_type_rules(profile_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if profile_name:
        profile = get_profile(profile_name)
        if profile:
            return profile.get('file_type_rules')
    return None


def apply_profile_defaults(profile_name: str, context: Dict[str, Any]) -> Dict[str, Any]:
    profile = get_profile(profile_name)
    if not profile:
        return context

    if profile.get('mode'):
        context['mode'] = profile['mode']
    if profile.get('output_path'):
        context['output_path'] = profile['output_path']
    if profile.get('silent_mode') is not None:
        context['silent'] = profile['silent_mode']
    if profile.get('log_file'):
        context['log_file'] = profile['log_file']

    return context
