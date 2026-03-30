
import sys
results = {}

checks = [
    ("fastapi", "fastapi"),
    ("uvicorn", "uvicorn"),
    ("pydantic", "pydantic"),
    ("httpx", "httpx"),
    ("numpy", "numpy"),
    ("pdfplumber", "pdfplumber"),
    ("PIL (Pillow)", "PIL"),
    ("pytesseract", "pytesseract"),
    ("cv2 (OpenCV)", "cv2"),
    ("sklearn", "sklearn"),
    ("xgboost", "xgboost"),
    ("spacy", "spacy"),
    ("transformers", "transformers"),
    ("celery", "celery"),
    ("redis", "redis"),
    ("faiss", "faiss"),
    ("sqlalchemy", "sqlalchemy"),
]

print("=" * 50)
print("AutoAuth Dependency Check")
print("=" * 50)

ok = []
missing = []
import importlib
for label, mod in checks:
    try:
        importlib.import_module(mod)
        print(f"  [OK]      {label}")
        ok.append(label)
    except ImportError as e:
        print(f"  [MISSING] {label}  -> {e}")
        missing.append(label)

print("=" * 50)
print(f"OK: {len(ok)} / {len(checks)}")
if missing:
    print(f"MISSING ({len(missing)}): {', '.join(missing)}")
else:
    print("All dependencies present!")
print("Python:", sys.version)
