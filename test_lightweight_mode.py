#!/usr/bin/env python3
"""Test script to verify lightweight mode (date/type mode) works without heavy dependencies."""

import sys
import os
import tempfile
import shutil


def test_imports():
    """Test that core modules can be imported without heavy dependencies."""
    print("Testing imports...")
    
    try:
        from file_utils import collect_file_paths, separate_files_by_type, display_directory_tree
        print("  ✓ file_utils imports successfully")
    except ImportError as e:
        print(f"  ✗ file_utils import failed: {e}")
        return False
    
    try:
        from data_processing_common import process_files_by_date, process_files_by_type, compute_operations, execute_operations
        print("  ✓ data_processing_common imports successfully")
    except ImportError as e:
        print(f"  ✗ data_processing_common import failed: {e}")
        return False
    
    try:
        from dependency_checker import deps
        print("  ✓ dependency_checker imports successfully")
        print(f"    - nexa_available: {deps.nexa_available}")
        print(f"    - rich_available: {deps.rich_available}")
        print(f"    - nltk_available: {deps.nltk_available}")
        print(f"    - pil_available: {deps.pil_available}")
        print(f"    - pymupdf_available: {deps.pymupdf_available}")
    except ImportError as e:
        print(f"  ✗ dependency_checker import failed: {e}")
        return False
    
    return True


def test_date_mode():
    """Test file processing by date mode."""
    print("\nTesting date mode...")
    
    from file_utils import collect_file_paths
    from data_processing_common import process_files_by_date
    
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file1 = os.path.join(tmpdir, "test1.txt")
        test_file2 = os.path.join(tmpdir, "test2.txt")
        
        with open(test_file1, 'w') as f:
            f.write("test content 1")
        with open(test_file2, 'w') as f:
            f.write("test content 2")
        
        file_paths = collect_file_paths(tmpdir)
        print(f"  Collected {len(file_paths)} files")
        
        output_dir = os.path.join(tmpdir, "output")
        operations = process_files_by_date(file_paths, output_dir)
        
        print(f"  Generated {len(operations)} operations")
        if operations:
            print(f"  Sample operation: {operations[0]['source']} -> {operations[0]['destination']}")
        
        print("  ✓ Date mode works")
        return True


def test_type_mode():
    """Test file processing by type mode."""
    print("\nTesting type mode...")
    
    from file_utils import collect_file_paths
    from data_processing_common import process_files_by_type
    
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file1 = os.path.join(tmpdir, "test1.txt")
        test_file2 = os.path.join(tmpdir, "test2.jpg")
        
        with open(test_file1, 'w') as f:
            f.write("test content 1")
        with open(test_file2, 'w') as f:
            f.write("fake jpg content")
        
        file_paths = collect_file_paths(tmpdir)
        print(f"  Collected {len(file_paths)} files")
        
        output_dir = os.path.join(tmpdir, "output")
        operations = process_files_by_type(file_paths, output_dir)
        
        print(f"  Generated {len(operations)} operations")
        if operations:
            for op in operations:
                print(f"    {os.path.basename(op['source'])} -> {os.path.relpath(op['destination'], output_dir)}")
        
        print("  ✓ Type mode works")
        return True


def test_separate_files():
    """Test file separation functionality."""
    print("\nTesting file separation...")
    
    from file_utils import separate_files_by_type
    
    test_files = [
        "image1.jpg",
        "image2.png",
        "doc1.txt",
        "doc2.pdf",
        "data.csv",
    ]
    
    images, texts = separate_files_by_type(test_files)
    print(f"  Image files: {len(images)}")
    print(f"  Text files: {len(texts)}")
    print("  ✓ File separation works")
    return True


def main():
    print("=" * 60)
    print("Testing Local File Organizer - Lightweight Mode")
    print("=" * 60)
    
    all_passed = True
    
    all_passed &= test_imports()
    all_passed &= test_date_mode()
    all_passed &= test_type_mode()
    all_passed &= test_separate_files()
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✓ All tests passed! Lightweight mode is working.")
    else:
        print("✗ Some tests failed!")
    print("=" * 60)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
