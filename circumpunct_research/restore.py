"""Reassemble the large ZIP archives and verify all original research files."""
import hashlib
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parent
checks = (root / 'SHA256SUMS').read_text(encoding='utf-8').splitlines()
errors = []
for line in checks:
    expected, name = line.split('  ', 1)
    path = root / name
    if not path.exists() and path.suffix == '.zip':
        parts = sorted((root / 'archives' / 'parts').glob(path.name + '.part*'))
        if parts:
            with TemporaryDirectory(dir=path.parent) as tmp:
                candidate = Path(tmp) / path.name
                with candidate.open('wb') as output:
                    for part in parts:
                        with part.open('rb') as src:
                            copyfileobj(src, output)
                if hashlib.sha256(candidate.read_bytes()).hexdigest() == expected:
                    candidate.rename(path)
                    print('Restored', name)
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        errors.append(name)
if errors:
    raise SystemExit('Missing or changed files\n' + '\n'.join(errors))
print(f'All {len(checks)} original files verified.')
