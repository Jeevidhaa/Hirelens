"""Write generated sample resumes (TXT, DOCX, PDF) to a folder so you can upload them through the real UI.

Usage (from the project root):
    python tools/make_sample_resumes.py --count 9 --seed 7 --out sample_resumes
The ground truth for every file is written to truth.json, so you can compare what the app extracted.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import demo  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=9)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="sample_resumes")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    truth = {}
    for fname, data, t, _ in demo.make_documents(args.count, seed=args.seed):
        (out / fname).write_bytes(data)
        truth[fname] = {"name": t.name, "email": t.email, "phone": t.phone, "skills": sorted(t.skills),
                        "experience_years": t.experience_years, "companies": t.companies}
    (out / "truth.json").write_text(json.dumps(truth, indent=2), encoding="utf-8")
    print(f"Wrote {args.count} resumes and truth.json to {out.resolve()}")


if __name__ == "__main__":
    main()
