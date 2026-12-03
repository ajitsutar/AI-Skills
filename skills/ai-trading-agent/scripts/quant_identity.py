"""Shared identity for portable workbench calculations and their report projections."""
import hashlib
import json


def script_names(root):
    return tuple(sorted(path.relative_to(root / 'scripts').as_posix()
                        for path in (root / 'scripts').rglob('*.py')))


def implementation_hash(root):
    # Bind the release declaration and the installed logic/data used by helpers.
    # Text mode keeps equivalent Windows/Unix source checkouts interoperable.
    paths = [root / 'PACKAGE-MANIFEST.json']
    paths.extend(root / 'scripts' / name for name in script_names(root))
    for directory in ('profiles', 'references', 'templates'):
        paths.extend((root / directory).rglob('*.json'))
    members = {path.relative_to(root).as_posix():
               hashlib.sha256(path.read_text(encoding='utf-8').encode('utf-8')).hexdigest()
               for path in paths}
    encoded = json.dumps(members, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()
