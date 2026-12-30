"""Downloads the statistics database in parts, verifies each part and writes the database file."""
import hashlib
import json
import lzma
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT/'_download'
MANIFEST = json.loads((ROOT/'install'/'manifest.json').read_text(encoding='utf-8'))
BASE = os.environ.get('CSAE_BASE_URL', MANIFEST['base_url']).rstrip('/')
BLOCK = 4 * 1024 * 1024


def file_hash(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fetch(part):
    path = WORK/part['name']
    if path.exists() and path.stat().st_size == part['size'] and file_hash(path) == part['sha256']:
        return path
    for attempt in range(5):
        code = subprocess.run(['curl.exe', '-L', '--fail', '--retry', '5', '--retry-delay', '3', '--progress-bar',
                               '-C', '-', '-o', part['name'], f"{BASE}/{part['name']}"], cwd=WORK).returncode
        if path.exists() and path.stat().st_size == part['size']:
            if file_hash(path) == part['sha256']:
                return path
            path.unlink()
        elif path.exists() and (path.stat().st_size > part['size'] or code == 33):
            path.unlink()
    raise SystemExit('下載未完成，請確認網路連線後再執行一次「安裝.bat」，會從中斷處繼續。')


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    database = MANIFEST['database']
    WORK.mkdir(exist_ok=True)
    folder = ROOT/'data'/'snapshots'
    folder.mkdir(parents=True, exist_ok=True)
    partial = WORK/(database['file'] + '.partial')
    marker = WORK/'database.json'
    done = json.loads(marker.read_text()) if marker.exists() and partial.exists() else 0
    with open(partial, 'r+b' if partial.exists() else 'w+b') as output:
        for index, part in enumerate(database['parts']):
            if index < done:
                continue
            print(f"\n資料庫 {index + 1}/{len(database['parts'])}：下載中", flush=True)
            path = fetch(part)
            print('解壓縮並驗證中…', flush=True)
            digest = hashlib.sha256()
            output.seek(part['offset'])
            with lzma.open(path) as stream:
                while block := stream.read(BLOCK):
                    digest.update(block)
                    output.write(block)
            if digest.hexdigest() != part['raw_sha256']:
                path.unlink()
                raise SystemExit('檔案驗證失敗，請再執行一次「安裝.bat」。')
            output.flush()
            marker.write_text(str(index + 1))
            path.unlink()
        output.truncate(database['size'])
    os.replace(partial, folder/database['file'])
    marker.unlink(missing_ok=True)
    pointer = {'file': database['file'], 'documents': database['documents'], 'schema': 2}
    (ROOT/'data'/'snapshot.json').write_text(json.dumps(pointer), encoding='utf-8')


if __name__ == '__main__':
    main()
