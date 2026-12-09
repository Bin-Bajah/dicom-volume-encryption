import os
from pathlib import Path

root = Path("data/raw/LIDC-IDRI-0001")

print("Root exists:", root.exists())
print("Root contents:")

try:
    for item in root.iterdir():
        print(" ", "DIR " if item.is_dir() else "FILE", item.name)
except Exception as e:
    print("ROOT ERROR:", repr(e))

print("\nRecursive scan:")
count = 0

def onerror(error):
    print("SCAN ERROR:", error)

for current, dirs, files in os.walk(root, onerror=onerror):
    print("Folder:", current)
    for name in files[:5]:
        path = Path(current) / name
        print("  FILE:", name, "|", path.stat().st_size, "bytes")
    count += len(files)

print("\nTotal files inside patient folder:", count)
