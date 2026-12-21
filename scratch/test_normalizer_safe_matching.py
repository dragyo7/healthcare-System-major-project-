import sys, os
sys.path.insert(0, os.path.abspath("."))
from drug_module.normalizer import normalize_drug_name

test_cases = [
    ("Dolo 650", "paracetamol"),
    ("Crocin Advance", "paracetamol"),
    ("Tylenol 500mg", "paracetamol"),
    ("Advil 200 mg tablet", "ibuprofen"),
    ("Cipro 500", "ciprofloxacin"),
    ("ciprofloxacin", "ciprofloxacin"),
    ("indolometacin", "indolometacin"),
]

for inp, expected in test_cases:
    out = normalize_drug_name(inp)
    assert out == expected, f"Failed on {inp}: got {out}, expected {expected}"
    print(f"PASS: {inp} -> {out}")

print("All normalizer token boundary tests PASSED successfully!")
