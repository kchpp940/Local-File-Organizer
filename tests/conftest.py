import sys
from unittest.mock import MagicMock

_heavy_modules = [
    'PIL', 'PIL.Image',
    'pytesseract',
    'fitz',
    'docx',
    'pandas',
    'pptx', 'pptx.util',
]

for mod in _heavy_modules:
    if mod not in sys.modules:
        sys.modules[mod] = MagicMock()
