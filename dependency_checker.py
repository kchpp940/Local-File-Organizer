import importlib
import sys


def check_dependency(module_name, package_name=None):
    """Check if a dependency is available."""
    if package_name is None:
        package_name = module_name
    try:
        importlib.import_module(module_name)
        return True
    except ImportError:
        return False


def check_nexa_sdk():
    """Check if Nexa SDK is available."""
    return check_dependency('nexa.gguf', 'nexaai')


def check_pil():
    """Check if Pillow is available."""
    return check_dependency('PIL')


def check_pytesseract():
    """Check if pytesseract is available."""
    return check_dependency('pytesseract')


def check_pymupdf():
    """Check if PyMuPDF (fitz) is available."""
    return check_dependency('fitz')


def check_python_docx():
    """Check if python-docx is available."""
    return check_dependency('docx')


def check_pandas():
    """Check if pandas is available."""
    return check_dependency('pandas')


def check_openpyxl():
    """Check if openpyxl is available."""
    return check_dependency('openpyxl')


def check_python_pptx():
    """Check if python-pptx is available."""
    return check_dependency('pptx')


def check_nltk():
    """Check if nltk is available."""
    return check_dependency('nltk')


def check_rich():
    """Check if rich is available."""
    return check_dependency('rich')


class DependencyChecker:
    """Class to hold and check all dependencies."""
    
    def __init__(self):
        self._nexa_available = None
        self._pil_available = None
        self._pytesseract_available = None
        self._pymupdf_available = None
        self._python_docx_available = None
        self._pandas_available = None
        self._openpyxl_available = None
        self._python_pptx_available = None
        self._nltk_available = None
        self._rich_available = None
    
    @property
    def nexa_available(self):
        if self._nexa_available is None:
            self._nexa_available = check_nexa_sdk()
        return self._nexa_available
    
    @property
    def pil_available(self):
        if self._pil_available is None:
            self._pil_available = check_pil()
        return self._pil_available
    
    @property
    def pytesseract_available(self):
        if self._pytesseract_available is None:
            self._pytesseract_available = check_pytesseract()
        return self._pytesseract_available
    
    @property
    def pymupdf_available(self):
        if self._pymupdf_available is None:
            self._pymupdf_available = check_pymupdf()
        return self._pymupdf_available
    
    @property
    def python_docx_available(self):
        if self._python_docx_available is None:
            self._python_docx_available = check_python_docx()
        return self._python_docx_available
    
    @property
    def pandas_available(self):
        if self._pandas_available is None:
            self._pandas_available = check_pandas()
        return self._pandas_available
    
    @property
    def openpyxl_available(self):
        if self._openpyxl_available is None:
            self._openpyxl_available = check_openpyxl()
        return self._openpyxl_available
    
    @property
    def python_pptx_available(self):
        if self._python_pptx_available is None:
            self._python_pptx_available = check_python_pptx()
        return self._python_pptx_available
    
    @property
    def nltk_available(self):
        if self._nltk_available is None:
            self._nltk_available = check_nltk()
        return self._nltk_available
    
    @property
    def rich_available(self):
        if self._rich_available is None:
            self._rich_available = check_rich()
        return self._rich_available
    
    def check_content_mode_ready(self):
        """Check if all dependencies for content mode are available."""
        return (
            self.nexa_available and
            self.nltk_available and
            self.rich_available
        )
    
    def check_doc_reading_ready(self):
        """Check if document reading dependencies are available."""
        return (
            self.pil_available and
            self.pymupdf_available and
            self.python_docx_available and
            self.pandas_available and
            self.python_pptx_available
        )
    
    def get_missing_content_mode_deps(self):
        """Get list of missing dependencies for content mode."""
        missing = []
        if not self.nexa_available:
            missing.append('nexaai')
        if not self.nltk_available:
            missing.append('nltk')
        if not self.rich_available:
            missing.append('rich')
        return missing
    
    def get_missing_doc_reading_deps(self):
        """Get list of missing dependencies for document reading."""
        missing = []
        if not self.pil_available:
            missing.append('Pillow')
        if not self.pymupdf_available:
            missing.append('PyMuPDF')
        if not self.python_docx_available:
            missing.append('python-docx')
        if not self.pandas_available:
            missing.append('pandas')
        if not self.python_pptx_available:
            missing.append('python-pptx')
        return missing
    
    def get_missing_dependency_layers(self):
        """Get missing dependency layers for content mode with install instructions."""
        layers = []
        
        doc_deps = self.get_missing_doc_reading_deps()
        if doc_deps:
            layers.append({
                'name': 'doc',
                'description': '文档读取依赖',
                'deps': doc_deps,
                'install_cmd': 'pip install -r requirements-doc.txt',
                'install_file': 'requirements-doc.txt'
            })
        
        ai_deps = []
        nexa_missing = not self.nexa_available
        nltk_missing = not self.nltk_available
        
        if nexa_missing:
            ai_deps.append('nexaai (Nexa SDK)')
        if nltk_missing:
            ai_deps.append('nltk')
        
        if ai_deps:
            nexa_install = []
            if nexa_missing:
                nexa_install = [
                    '  - CPU 版本: pip install -r requirements-ai-nexa-cpu.txt',
                    '  - macOS Metal (GPU): CMAKE_ARGS="-DGGML_METAL=ON -DSD_METAL=ON" pip install -r requirements-ai-nexa-metal.txt'
                ]
            
            if nltk_missing:
                nltk_install = 'pip install -r requirements-ai.txt'
            else:
                nltk_install = None
            
            layers.append({
                'name': 'ai',
                'description': 'AI 模型依赖',
                'deps': ai_deps,
                'nexa_install': nexa_install,
                'nltk_install': nltk_install
            })
        
        if not self.rich_available:
            layers.append({
                'name': 'rich',
                'description': 'Rich 输出依赖',
                'deps': ['rich'],
                'install_cmd': 'pip install -r requirements-rich.txt',
                'install_file': 'requirements-rich.txt'
            })
        
        return layers
    
    def get_content_mode_install_instructions(self):
        """Get formatted installation instructions for content mode."""
        layers = self.get_missing_dependency_layers()
        if not layers:
            return None
        
        instructions = []
        instructions.append("Content 模式需要以下依赖，当前缺失：")
        instructions.append("")
        
        for layer in layers:
            instructions.append(f"【{layer['name']}层】{layer['description']}：")
            for dep in layer['deps']:
                instructions.append(f"  - {dep}")
            
            if layer['name'] == 'ai':
                if layer.get('nexa_install'):
                    instructions.append("  Nexa SDK 安装（二选一）：")
                    for cmd in layer['nexa_install']:
                        instructions.append(cmd)
                if layer.get('nltk_install'):
                    instructions.append("  nltk 安装：")
                    instructions.append(f"    {layer['nltk_install']}")
            else:
                instructions.append(f"  安装命令：{layer['install_cmd']}")
            instructions.append("")
        
        instructions.append("或一次性安装所有依赖（含 Nexa SDK，二选一）：")
        instructions.append("  - CPU: pip install -r requirements-full-cpu.txt")
        instructions.append('  - macOS Metal (GPU): CMAKE_ARGS="-DGGML_METAL=ON -DSD_METAL=ON" pip install -r requirements-full-metal.txt')
        instructions.append("")
        instructions.append("注意：requirements.txt = full-without-nexa，不含 Nexa SDK，无法使用 Content 模式")
        
        return "\n".join(instructions)


deps = DependencyChecker()
