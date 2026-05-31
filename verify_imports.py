import sys

print("Testing core imports...")

try:
    from file_utils import collect_file_paths, separate_files_by_type
    print("✓ file_utils imports successful")
except ImportError as e:
    print(f"✗ file_utils import failed: {e}")
    sys.exit(1)

try:
    from data_processing_common import process_files_by_date, process_files_by_type
    print("✓ data_processing_common imports successful")
except ImportError as e:
    print(f"✗ data_processing_common import failed: {e}")
    sys.exit(1)

try:
    from dependency_checker import deps
    print("✓ dependency_checker imports successful")
except ImportError as e:
    print(f"✗ dependency_checker import failed: {e}")
    sys.exit(1)

print("\nDependency status:")
print(f"  nexa_available: {deps.nexa_available}")
print(f"  rich_available: {deps.rich_available}")
print(f"  nltk_available: {deps.nltk_available}")
print(f"  pil_available: {deps.pil_available}")
print(f"  pymupdf_available: {deps.pymupdf_available}")
print(f"  python_docx_available: {deps.python_docx_available}")
print(f"  pandas_available: {deps.pandas_available}")
print(f"  python_pptx_available: {deps.python_pptx_available}")

print("\nTesting date mode functionality...")
import os
import tempfile

with tempfile.TemporaryDirectory() as tmpdir:
    test_file1 = os.path.join(tmpdir, "test1.txt")
    test_file2 = os.path.join(tmpdir, "test2.jpg")
    
    with open(test_file1, 'w') as f:
        f.write("test content 1")
    with open(test_file2, 'w') as f:
        f.write("test content 2")
    
    file_paths = collect_file_paths(tmpdir)
    print(f"  Collected {len(file_paths)} files")
    
    output_dir = os.path.join(tmpdir, "output")
    operations = process_files_by_date(file_paths, output_dir)
    print(f"  Generated {len(operations)} date-based operations")
    
    operations2 = process_files_by_type(file_paths, output_dir)
    print(f"  Generated {len(operations2)} type-based operations")
    
    images, texts = separate_files_by_type(file_paths)
    print(f"  Separated {len(images)} images, {len(texts)} text files")

print("\n✓ All lightweight functionality verified!")
print("\nConclusion: Basic date/type file organization can run without heavy dependencies.")
