"""Restore private model, replay and media files from the matching local Windows kit."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def restore(archive):
    manifest = json.loads((ROOT / 'scripts/assets.json').read_text(encoding='utf8'))
    with ZipFile(archive) as kit:
        for relative, expected in manifest.items():
            dest = (ROOT / relative).resolve()
            if not dest.is_relative_to(ROOT):
                raise ValueError('Destination hors projet.')
            if dest.exists():
                with dest.open('rb') as existing:
                    if hashlib.file_digest(existing, 'sha256').hexdigest() == expected:
                        continue
                raise FileExistsError(f'Fichier différent, restauration interrompue : {relative}')
            dest.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            with kit.open('SENTINEL_AI/' + relative) as source:
                with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as out:
                    tmp = Path(out.name)
                    while chunk := source.read(1024 * 1024):
                        digest.update(chunk)
                        out.write(chunk)
            if digest.hexdigest() != expected:
                tmp.unlink()
                raise ValueError(f'Empreinte incorrecte : {relative}')
            tmp.rename(dest)
    print('Ressources privées vérifiées et restaurées.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    restore(parser.parse_args().archive)
