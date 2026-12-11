"""Download the public Expitope data release into the cloned repository.

Run: python scripts/setup_assets.py [--group worker-data reference-data expression-data]
Python packages are installed in a private .venv-assets environment on first use.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import venv
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024**2), b''):
            digest.update(block)
    return digest.hexdigest()


def checked_target(root, name):
    relative = PurePosixPath(name)
    if relative.is_absolute() or '..' in relative.parts or '\\' in name or ':' in name:
        raise ValueError(f'Unsafe archive path: {name}')
    target = (root / name).resolve()
    if root.resolve() not in target.parents:
        raise ValueError(f'Archive path escapes installation root: {name}')
    return target


def install_archive(archive, root, allowed, overwrite=False):
    with zipfile.ZipFile(archive) as source:
        entries = source.infolist()
        if len(entries) != len(allowed) or set(source.namelist()) != set(allowed):
            raise ValueError('Archive contents do not match the release manifest')
        targets = []
        for entry in entries:
            if entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError('Only regular files are supported')
            target = checked_target(root, entry.filename)
            if target.exists() and not overwrite:
                raise FileExistsError(f'{target} already exists. Use --overwrite only to replace existing data.')
            targets.append(target)
        for entry, target in zip(entries, targets):
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.download-partial')
            try:
                with source.open(entry) as incoming, temporary.open('wb') as outgoing:
                    shutil.copyfileobj(incoming, outgoing, 8 * 1024**2)
                os.replace(temporary, target)
            finally:
                temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--group', nargs='+', choices=['worker-data', 'reference-data', 'expression-data'])
    parser.add_argument('--overwrite', action='store_true')
    parser.add_argument('--offline', action='store_true', help='Install only from already downloaded cache files')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'docs/asset-manifest.json').read_text(encoding='utf-8'))
    archives = [a for a in manifest['archives'] if not args.group or a['name'].removesuffix('.zip') in args.group]
    if not args.offline:
        try:
            import gdown
        except ImportError:
            environment = ROOT / '.venv-assets'
            python = environment / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
            if not python.exists():
                venv.EnvBuilder(with_pip=True).create(environment)
            subprocess.check_call([str(python), '-m', 'pip', 'install', 'gdown==5.2.0'])
            subprocess.check_call([str(python), str(Path(__file__).resolve()), *sys.argv[1:]])
            return
    cache = ROOT / '.download-cache'
    cache.mkdir(exist_ok=True)
    for archive in archives:
        packed = cache / archive['name']
        if not packed.exists() or sha256(packed) != archive['sha256']:
            paths = []
            for part in archive['parts']:
                path = cache / part['name']
                if not path.exists() or sha256(path) != part['sha256']:
                    if args.offline:
                        raise FileNotFoundError(f'Missing or invalid cached part: {path}')
                    if not part.get('drive_id'):
                        raise ValueError('This release has not been uploaded completely; no download ID available')
                    if path.exists():
                        path.unlink()  # Invalid completed cache; incomplete downloads use another name.
                    pending = path.with_name(path.name + '.partial')
                    if not gdown.download(id=part['drive_id'], output=str(pending), quiet=False, resume=True, use_cookies=False):
                        raise RuntimeError('Download failed; retry later (Drive quota or connection limit)')
                    if pending.stat().st_size != part['bytes'] or sha256(pending) != part['sha256']:
                        pending.unlink()  # A corrupt completed download cannot be resumed safely.
                        raise ValueError(f'Checksum mismatch: {part["name"]}')
                    os.replace(pending, path)
                paths.append(path)
            pending = packed.with_name(packed.name + '.partial')
            with pending.open('wb') as combined:
                for path in paths:
                    with path.open('rb') as incoming:
                        shutil.copyfileobj(incoming, combined, 8 * 1024**2)
            if sha256(pending) != archive['sha256']:
                raise ValueError(f'Archive checksum mismatch: {archive["name"]}')
            os.replace(pending, packed)
        install_archive(packed, ROOT, archive['files'], args.overwrite)
        print('Installed:', archive['name'])
    print('Data installed. Use scripts/install_shiny_dependencies.R and scripts/setup_worker.sh for software dependencies.')


if __name__ == '__main__':
    main()
