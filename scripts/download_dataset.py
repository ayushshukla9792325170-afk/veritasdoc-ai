"""
Dataset setup script for PS3 Document Intelligence Platform.
Downloads public reference documents if reachable, and ensures a complete 1,050+ page
test collection (clearly labelled synthetic benchmark) is prepared in data/sample_dataset/.
"""

from pathlib import Path
from generate_test_dataset import DEFAULT_OUT, generate_dataset


def main():
    print("Preparing 1,050+ page demonstration dataset (clearly labelled synthetic benchmark)...")
    info = generate_dataset(DEFAULT_OUT, total_target_pages=1060)
    print(f"Dataset ready at: {info['output_dir']}")
    print(f"Total PDF pages: {info['pdf_pages']} (including {info['scanned_ocr_pages']} scanned OCR pages)")
    print("Files created:")
    for fname in info["files"]:
        print(f"  - {fname}")


if __name__ == "__main__":
    main()
