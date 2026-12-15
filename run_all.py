"""One command to rebuild everything:  python run_all.py

Uses the real IBM file if data/raw/WA_Fn-UseC_-HR-Employee-Attrition.csv exists; otherwise generates a
clearly-labelled SYNTHETIC sample so the pipeline can still be demonstrated and tested.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "python"))
import config  # noqa: E402
import clean_data, build_star, eda, verify_attrition, draw_star_schema, generate_sample_data  # noqa: E402


def main():
    config.PROC_DIR.mkdir(parents=True, exist_ok=True)
    if config.RAW_FILE.exists():
        raw, source = config.RAW_FILE, "REAL (IBM)"
    else:
        print("!! Real IBM file not found - generating SYNTHETIC sample. Download the real file (see README).")
        generate_sample_data.generate().to_csv(config.SAMPLE_FILE, index=False)
        raw, source = config.SAMPLE_FILE, "SYNTHETIC"
    config.META_FILE.write_text(json.dumps({"data_source": source, "raw_file": raw.name}), encoding="utf-8")

    print(f"[1/5] Cleaning ({source})")
    clean_data.main(raw_path=raw, source_label=source)
    print("[2/5] Building star schema + Oracle staging file")
    build_star.main()
    print("[3/5] EDA charts + insights")
    eda.main()
    print("[4/5] Star-schema diagram")
    draw_star_schema.main()
    print("[5/5] Verifying attrition rates (manual vs pandas vs SQL)")
    ok = verify_attrition.main(raw_path=raw)
    print("\nDONE - all checks passed." if ok else "\nDONE - but verification FAILED, see docs/attrition_verification.md")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
