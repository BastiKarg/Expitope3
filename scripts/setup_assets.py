"""Download the public Expitope data release into the cloned repository.

Run: python scripts/setup_assets.py [--group worker-data reference-data expression-data]
Python packages are installed in a private .venv-assets environment on first use.
Where that environment comes up without pip, install requirements-assets.txt into
the environment you are using instead and run this script again.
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
import time
import urllib.request
import venv
import zipfile

ROOT = Path(__file__).resolve().parents[1]
GDOWN_REQUIREMENT = 'gdown==5.2.0'
DIRECT_DOWNLOAD = 'https://drive.usercontent.google.com/download?id={drive_id}&export=download&confirm=t'


def download_direct(part, pending):
    """Fetch a part from the file endpoint, skipping shareable-link resolution.

    gdown resolves a shareable link before it transfers anything, and a
    download quota makes that resolution return an interstitial page instead of
    the file. gdown then reports a permissions problem, although the sharing
    setting is unchanged. The endpoint used here serves the bytes of a
    link-shared file directly, so it still delivers while resolution is
    refused. Written to a separate name: a partial file left behind by the
    resolution step can be an error page, and appending to it would corrupt the
    part in a way the checksum would only catch after the whole transfer.
    """
    address = DIRECT_DOWNLOAD.format(drive_id=part['drive_id'])
    request = urllib.request.Request(address, headers={'User-Agent': 'expitope3-setup-assets'})
    temporary = pending.with_name(pending.name + '.direct')
    with urllib.request.urlopen(request, timeout=60) as response:
        kind = (response.headers.get_content_type() or '').lower()
        if kind.startswith('text/'):
            raise RuntimeError(f'the endpoint served a {kind} page instead of the file, '
                               f'so the restriction is still in effect')
        try:
            with temporary.open('wb') as stream:
                shutil.copyfileobj(response, stream, 1024 * 1024)
            os.replace(temporary, pending)
        finally:
            temporary.unlink(missing_ok=True)


def download_part(download, part, pending):
    for attempt in range(3):
        try:
            if download(id=part['drive_id'], output=str(pending), quiet=False,
                        resume=True, use_cookies=False):
                return
            error = 'The download service returned no file.'
        except Exception as exc:
            error = str(exc)
        if attempt < 2:
            print(f'Download interrupted for {part["name"]}; retrying...', file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    # Link resolution has failed three times. A quota refuses resolution well
    # before it refuses the file itself, so try the file endpoint directly.
    print(f'Link resolution failed for {part["name"]}; trying the file endpoint...', file=sys.stderr)
    try:
        download_direct(part, pending)
        return
    except Exception as exc:
        direct = str(exc)
    raise RuntimeError(
        f'Could not download {part["name"]}. Verified downloads have been kept.\n'
        f'Drive may be temporarily limiting downloads; this error alone does not prove a permissions problem.\n'
        f'A quota is the usual cause even when the message mentions permissions.\n'
        f'Retry later with --group {part["name"].split(".zip.")[0]}.\n'
        f'Or download https://drive.google.com/file/d/{part["drive_id"]}/view in your browser\n'
        f'and save the file as {pending.with_suffix("")} (the installer will verify it).\n'
        f'Download service response: {error}\n'
        f'File endpoint response: {direct}')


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


def bootstrap_gdown():
    """Re-run this script in a private environment that provides gdown."""
    environment = ROOT / '.venv-assets'
    python = environment / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if not python.exists():
        venv.EnvBuilder(with_pip=True).create(environment)
    try:
        subprocess.check_call([str(python), '-m', 'pip', 'install', GDOWN_REQUIREMENT])
    except subprocess.CalledProcessError as error:
        # A virtual environment built from a conda environment, or from an
        # interpreter whose ensurepip carries no bundled wheels, comes up
        # without pip, so the install above cannot run at all. Remove it:
        # otherwise the path check above keeps reusing the unusable copy and
        # every later run fails here for a reason that is no longer the cause.
        shutil.rmtree(environment, ignore_errors=True)
        raise SystemExit(
            f'Could not install {GDOWN_REQUIREMENT} into {environment}.\n'
            f'That environment came up without pip, which happens when the interpreter\n'
            f'running this script has no working ensurepip (a conda environment, or a\n'
            f'distribution that ships ensurepip without wheels).\n'
            f'\n'
            f'Install the download helper into the environment you are already using:\n'
            f'    {sys.executable} -m pip install -r {ROOT / "requirements-assets.txt"}\n'
            f'then run this script again; it will import gdown directly and skip this step.\n'
            f'Do not install requirements.txt for this: it pins the scientific runtime.\n'
            f'\n'
            f'The unusable environment was removed, so a later run can rebuild it.\n'
            f'Installer response: {error}') from None
    # Propagate the child exit status without a misleading second traceback.
    raise SystemExit(subprocess.call([str(python), str(Path(__file__).resolve()), *sys.argv[1:]]))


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
            bootstrap_gdown()
    # Keep partially downloaded older releases intact when layouts change.
    cache = ROOT / '.download-cache' / manifest['version']
    cache.mkdir(parents=True, exist_ok=True)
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
                    download_part(gdown.download, part, pending)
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
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from None
