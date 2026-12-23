#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Baixa e valida (SHA-256) automaticamente todas as 121 partes modulares (.glb — 10.84 GB)
diretamente dos 4 repositórios oficiais no GitHub para a pasta local do jogo.
"""
import hashlib
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

MANIFEST_URL = "https://raw.githubusercontent.com/steniojosejose-stack/ventura-metropolitan-core/main/world_manifest.json"
OUT_ROOT = Path("./ventura_metropolitan_download")


def download_and_verify(entry: dict):
    dest = OUT_ROOT / entry["relative_path"]
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size == entry["bytes"]:
        return f"[CACHE OK] {entry['file']}"
    urllib.request.urlretrieve(entry["github_raw_url"], dest)
    h = hashlib.sha256(dest.read_bytes()).hexdigest()
    if h != entry["sha256"]:
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"SHA256 mismatch em {entry['file']}")
    return f"[OK] {entry['file']} ({entry['mb_decimal']} MB)"


def main():
    local_manifest = Path("world_manifest.json")
    if local_manifest.exists():
        manifest = json.loads(local_manifest.read_text())
    else:
        with urllib.request.urlopen(MANIFEST_URL) as r:
            manifest = json.loads(r.read().decode())
        OUT_ROOT.mkdir(parents=True, exist_ok=True)
        (OUT_ROOT / "world_manifest.json").write_text(json.dumps(manifest, indent=2))

    items = manifest["hero_modules"] + manifest["sectors"]
    print(f"Baixando {len(items)} módulos ({manifest['summary']['total_gb_decimal']} GB) para {OUT_ROOT.resolve()}...")
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(download_and_verify, e) for e in items]
        for i, f in enumerate(as_completed(futs), 1):
            print(f"[{i:3d}/{len(items)}] {f.result()}", flush=True)
    print("VENTURA METROPOLITAN COMPLETA E VERIFICADA COM SUCESSO!")


if __name__ == "__main__":
    main()
