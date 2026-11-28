"""usage: mkzip.py <out.zip> <folder> [folder ...]   Zips folders; already-compressed .gz files are stored as-is."""
import os
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1], "w") as z:
    for top in sys.argv[2:]:
        for root, _, files in os.walk(top):
            for f in files:
                p = os.path.join(root, f)
                z.write(p, compress_type=zipfile.ZIP_STORED if f.endswith(".gz") else zipfile.ZIP_DEFLATED)
