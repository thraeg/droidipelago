#!/bin/bash
# Run as root in WSL. Checks the core pins, rebuilds the runtime and the download, and shows the licence
# parts of the result. With "export" as argument also copies the result to dist/.
set -e
. "$(dirname "$0")/env.sh"
B=$APBUILD; H=$H
su "$BUILD_USER" -c "bash $H/build/01-download.sh" | tail -1
bash $H/build/05-runtime.sh 2>&1 | grep -E 'LICENSES|STOP|licences:|error' || true
cd $B/payload/zip/Droidipelago
echo "== top"; ls | tr '\n' ' '
echo; echo "== licenses"; ls licenses | tr '\n' ' '; echo; echo "debian: $(ls licenses/debian | wc -l) files, empty: $(find licenses -type f -empty | wc -l)"
echo "== programs in the zip folder (must be none)"; find . -type f ! -name '*.gz' -exec sh -c 'head -c4 "$1" | grep -q ELF && echo "$1"' _ {} \;
grep -n 'melonds-ds\|^  Python' LICENSES.txt | tr -d '\r'; grep -ciE '^(pip|cython) ' licenses/python-packages.txt || true
head -8 README.txt | tr -d '\r'
python3 -c "
import zipfile; z=zipfile.ZipFile('$B/payload/Droidipelago.zip'); n=z.namelist()
print('zip entries', len(n), 'licence entries', sum('/licenses/' in x or x.endswith('LICENSES.txt') for x in n))"
[ "$1" = export ] && bash $H/tools/export-dist.sh
