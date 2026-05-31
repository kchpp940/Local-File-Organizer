import os
import sys
import argparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from organizer import organize_files
from main import ensure_nltk_data, initialize_models, image_inference, text_inference


def main():
    parser = argparse.ArgumentParser(description='Organize files by content, date, or type')
    parser.add_argument('input_path', help='Path to the directory to organize')
    parser.add_argument('-o', '--output', help='Output path for organized files')
    parser.add_argument('-m', '--mode', choices=['content', 'date', 'type'], default='type',
                        help='Organization mode (default: type)')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without executing')
    parser.add_argument('--silent', action='store_true', help='Log to file instead of stdout')
    args = parser.parse_args()

    ensure_nltk_data()

    output_path = args.output or os.path.join(os.path.dirname(os.path.abspath(args.input_path)), 'organized_folder')

    img_inf = None
    txt_inf = None
    if args.mode == 'content':
        initialize_models()
        import main as main_mod
        img_inf = main_mod.image_inference
        txt_inf = main_mod.text_inference

    result = organize_files(
        input_path=args.input_path,
        output_path=output_path,
        mode=args.mode,
        silent=args.silent,
        dry_run=args.dry_run,
        image_inference=img_inf,
        text_inference=txt_inf,
    )

    rp = result['run_paths']
    print(f"Run directory: {rp.run_dir}")
    print(f"  Logs: {rp.logs}")
    print(f"  Manifests: {rp.manifests}")
    print(f"  Dry-run: {rp.dry_run}")
    print(f"  Rollback history: {rp.rollback_history}")

    if args.dry_run:
        print(f"Dry-run preview: {result['dry_run_preview']}")
        print(f"Operations planned: {len(result['operations'])}")
    else:
        print(f"Manifest: {result['manifest_file']}")
        print(f"Operations completed: {len(result['operations'])}")


if __name__ == '__main__':
    main()
