import os
import re
import hashlib

RESERVED_NAMES = {
    'untitled', 'unknown', 'default', 'new', 'file', 'document', 'image',
    'picture', 'photo', 'text', 'folder', 'category', 'output', 'summary',
    'con', 'prn', 'aux', 'nul',
    'com1', 'com2', 'com3', 'com4', 'com5', 'com6', 'com7', 'com8', 'com9',
    'lpt1', 'lpt2', 'lpt3', 'lpt4', 'lpt5', 'lpt6', 'lpt7', 'lpt8', 'lpt9'
}

STOPWORDS_FOR_FILENAMES = {
    'a', 'an', 'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
    'of', 'with', 'by', 'from', 'is', 'are', 'was', 'were', 'be', 'been',
    'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
    'could', 'should', 'may', 'might', 'must', 'shall', 'can', 'need',
    'dare', 'ought', 'used', 'this', 'that', 'these', 'those', 'it', 'its',
    'as', 'if', 'when', 'than', 'because', 'while', 'although', 'though',
    'since', 'until', 'unless', 'however', 'therefore', 'thus', 'so',
    'then', 'once', 'here', 'there', 'where', 'whence', 'whither', 'while',
    'about', 'above', 'below', 'under', 'over', 'again', 'further', 'more',
    'most', 'less', 'least', 'only', 'just', 'even', 'also', 'too', 'very',
    'much', 'many', 'few', 'little', 'own', 'same', 'different', 'other',
    'another', 'such', 'like', 'unlike', 'through', 'throughout', 'during',
    'before', 'after', 'between', 'among', 'within', 'without', 'along',
    'across', 'behind', 'beyond', 'despite', 'except', 'including',
    'regarding', 'concerning', 'considering', 'according', 'based', 'given'
}

COMMON_EXTENSIONS = {
    'jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff', 'svg', 'webp',
    'txt', 'md', 'pdf', 'doc', 'docx', 'xls', 'xlsx', 'csv',
    'ppt', 'pptx', 'epub', 'mobi', 'azw', 'azw3',
    'mp3', 'mp4', 'avi', 'mov', 'mkv', 'wav', 'flac',
    'zip', 'rar', '7z', 'tar', 'gz',
    'html', 'css', 'js', 'py', 'java', 'cpp', 'c', 'h',
    'json', 'xml', 'yaml', 'yml', 'ini', 'cfg', 'conf'
}

def sanitize_filename(name, max_length=50, max_words=5):
    """Sanitize filename by removing unwanted characters and words."""
    if not name:
        return ''
    
    name = os.path.splitext(name)[0]
    name = re.sub(r'[^\w\s]', ' ', name)
    name = re.sub(r'\d+', '', name)
    name = re.sub(r'([a-z])([A-Z])', r'\1 \2', name)
    name = name.strip().lower()
    
    words = [w for w in name.split() if w and len(w) > 1]
    words = [w for w in words if w not in STOPWORDS_FOR_FILENAMES]
    words = list(dict.fromkeys(words))
    words = words[:max_words]
    
    result = '_'.join(words)
    result = result[:max_length].strip('_')
    
    return result

def is_valid_name(name):
    """Check if name is valid (not empty, not reserved, not just extension)."""
    if not name:
        return False
    name_lower = name.lower().strip()
    if not name_lower:
        return False
    if name_lower in RESERVED_NAMES:
        return False
    if name_lower in COMMON_EXTENSIONS:
        return False
    if len(name_lower) < 2:
        return False
    return True

def compute_content_hash(file_path, sample_size=1024):
    """Compute a short hash from file content for deduplication."""
    try:
        size = os.path.getsize(file_path)
        hasher = hashlib.md5()
        hasher.update(str(size).encode())
        if size > 0:
            with open(file_path, 'rb') as f:
                sample = f.read(min(sample_size, size))
                hasher.update(sample)
        return hasher.hexdigest()
    except Exception:
        return None

def get_unique_path(destination, existing_paths, check_disk=True):
    """Get unique destination path avoiding conflicts."""
    if destination not in existing_paths:
        if check_disk and not os.path.exists(destination):
            return destination
        if not check_disk:
            return destination
    
    dir_path = os.path.dirname(destination)
    base_name = os.path.basename(destination)
    name_part, ext_part = os.path.splitext(base_name)
    
    counter = 1
    max_attempts = 1000
    
    while counter < max_attempts:
        new_name = f"{name_part}_{counter}{ext_part}"
        new_path = os.path.join(dir_path, new_name)
        
        if new_path not in existing_paths:
            if check_disk and not os.path.exists(new_path):
                return new_path
            if not check_disk:
                return new_path
        
        counter += 1
    
    content_hash = compute_content_hash(destination) or str(counter)
    return os.path.join(dir_path, f"{name_part}_{content_hash}{ext_part}")

class FilenameGenerator:
    """Complete filename generation pipeline with conflict resolution.
    
    Fallback priority:
      1. Sanitized model suggestion name
      2. Sanitized source filename
      3. Source filename + short content hash
    
    Description text is never used to determine the final filename.
    """
    
    def __init__(self, output_path):
        self.output_path = output_path
        self.existing_paths = set()
        self._fallback_counter = 0
    
    def scan_existing_files(self):
        """Scan output directory for existing files to avoid conflicts."""
        if not os.path.exists(self.output_path):
            return
        
        for root, _, files in os.walk(self.output_path):
            for f in files:
                self.existing_paths.add(os.path.join(root, f))
    
    def verify_and_resolve(self, destination, source_path):
        """Final check before execution - verify path is still available."""
        if os.path.exists(destination):
            return get_unique_path(
                destination, 
                self.existing_paths, 
                check_disk=True
            )
        return destination
    
    def _resolve_name(self, raw_name, source_path, content_hash):
        """Resolve a valid name through the three-level fallback chain.
        
        Level 1: Sanitized model suggestion
        Level 2: Sanitized source filename  
        Level 3: Extension type + short content hash
        """
        sanitized = sanitize_filename(raw_name, max_words=5, max_length=50)
        if is_valid_name(sanitized):
            return sanitized, None
        
        source_base = os.path.splitext(os.path.basename(source_path))[0]
        source_cleaned = sanitize_filename(source_base, max_words=3, max_length=30)
        if is_valid_name(source_cleaned):
            return source_cleaned, 'from_source'
        
        self._fallback_counter += 1
        file_ext = os.path.splitext(source_path)[1].lower().lstrip('.')
        prefix = file_ext if file_ext else 'file'
        
        short_hash = (content_hash or '')[:6]
        name = f"{prefix}_{short_hash}" if short_hash else f"{prefix}_{self._fallback_counter}"
        return name, 'from_hash'
    
    def generate(self, raw_name, source_path, folder_name='',
                 use_content_hash=True, check_disk=True):
        """Generate complete filename through the full validation pipeline.
        
        This is the single source of truth for final filenames.
        All edge cases (empty, reserved, duplicates, extension-only) are handled here.
        
        Args:
            raw_name: Raw suggestion from model layer (may be empty/invalid)
            source_path: Original file path for fallback info
            folder_name: Target subfolder
            use_content_hash: Whether to include content hash in fallbacks
            check_disk: Whether to check actual filesystem for existing files
        
        Returns:
            Dict with filename, full_path, used_fallback flag
        """
        ext = os.path.splitext(source_path)[1]
        content_hash = compute_content_hash(source_path) if use_content_hash else None
        
        resolved_name, fallback_reason = self._resolve_name(
            raw_name, source_path, content_hash
        )
        
        folder_path = os.path.join(self.output_path, folder_name) if folder_name else self.output_path
        full_path = os.path.join(folder_path, f"{resolved_name}{ext}")
        
        unique_path = get_unique_path(
            full_path, 
            self.existing_paths, 
            check_disk=check_disk
        )
        
        if unique_path != full_path:
            fallback_reason = fallback_reason or 'duplicate'
        
        self.existing_paths.add(unique_path)
        
        final_name = os.path.splitext(os.path.basename(unique_path))[0]
        raw_sanitized = sanitize_filename(raw_name, max_words=5, max_length=50)
        
        return {
            'filename': final_name,
            'full_path': unique_path,
            'used_fallback': not is_valid_name(raw_sanitized) or unique_path != full_path,
            'fallback_reason': fallback_reason,
            'raw_name': raw_name
        }
