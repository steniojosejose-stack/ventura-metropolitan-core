#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Etapa Final: Organiza e sobe todas as 121 partes modulares (.glb — 10,84 GB) para os
4 repositórios GitHub de forma limpa, usando hardlinks (zero duplicação em disco) e
pushes incrementais em lotes de 5 arquivos (~430 MB por push, bem abaixo do limite de 2 GB/push).
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path("/home/antigravity/ventura_metropolitan")
STAGE = Path("/home/antigravity/github_staging")
OWNER = "steniojosejose-stack"

REPOS = {
    "core":  "ventura-metropolitan-core",
    "west":  "ventura-metropolitan-west",
    "east":  "ventura-metropolitan-east",
    "outer": "ventura-metropolitan-outer",
}


def run(cmd, cwd, check=True):
    print(f"  $ {' '.join(cmd)}", flush=True)
    res = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True)
    if res.stdout.strip():
        print("   ", res.stdout.strip()[:400], flush=True)
    if res.returncode != 0:
        print("   [ERR]", res.stderr.strip()[:600], flush=True)
        if check:
            raise RuntimeError(f"Command failed: {' '.join(cmd)}")
    return res


def hardlink_or_copy(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def init_repo_dir(repo_dir: Path, repo_name: str):
    if repo_dir.exists():
        shutil.rmtree(repo_dir)
    repo_dir.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "-b", "main"], cwd=repo_dir)
    # Disable aggressive delta compression on already-dense binary GLBs -> 10x faster push & low RAM!
    run(["git", "config", "core.compression", "1"], cwd=repo_dir)
    run(["git", "config", "pack.window", "0"], cwd=repo_dir)
    run(["git", "config", "pack.threads", "2"], cwd=repo_dir)
    run(["git", "config", "http.postBuffer", "524288000"], cwd=repo_dir)
    run(["git", "remote", "add", "origin", f"https://github.com/{OWNER}/{repo_name}.git"], cwd=repo_dir)


def write_part_readme(repo_dir: Path, repo_key: str, repo_name: str, entries: list):
    titles = {
        "west":  "Cidade 1 — Ventura Metropolis (30 Setores 3,9×3,9 km)",
        "east":  "Cidade 2 — Pacific Heights (30 Setores 3,9×3,9 km)",
        "outer": "Cordilheira Norte, Túneis & Costa do Pacífico (30 Setores 3,9×3,9 km)",
    }
    tot_gb = sum(e["bytes"] for e in entries) / 1e9
    tot_tris = sum(e["triangles"] for e in entries)
    rows = "\n".join(
        f"| `{e['id']}` | `{e['file']}` | {e['district']} | {e['mb_decimal']:.2f} MB | {e['triangles']:,d} |"
        for e in entries
    )
    md = f"""# 🌃 VENTURA METROPOLITAN — {titles[repo_key]}

Parte oficial do megaprojeto **VENTURA METROPOLITAN — AUTOMOBILISTICA 1 (39 km × 39 km • 10,84 GB)**.

- **Repositório Principal (Docs, Blender 5.3.1 `.blend`, Motor WebGPU/Three.js, Prints e Manifesto):** [`{OWNER}/{REPOS['core']}`](https://github.com/{OWNER}/{REPOS['core']})
- **Arquivos neste repositório:** {len(entries)} setores `.glb` (**{tot_gb:.2f} GB** • **{tot_tris:,d} triângulos**)
- **Origem Compartilhada:** `(0, 0, 0)` • **Escala:** `1 unidade = 1 metro` • **Eixo:** glTF 2.0 Y-up

| Setor | Arquivo `.glb` | Região | Tamanho | Triângulos |
| :--- | :--- | :--- | ---: | ---: |
{rows}
"""
    (repo_dir / "README.md").write_text(md)


def push_in_batches(repo_dir: Path, files_rel: list, batch_size: int = 5, label: str = "batch"):
    total = len(files_rel)
    for start in range(0, total, batch_size):
        chunk = files_rel[start:start + batch_size]
        run(["git", "add", "--"] + chunk, cwd=repo_dir)
        msg = f"Add {label} parts {start + 1}-{min(start + batch_size, total)} of {total}"
        run(["git", "commit", "-m", msg], cwd=repo_dir)
        # Force push first commit only if repo was initialized empty; otherwise regular push
        push_cmd = ["git", "push", "-u", "origin", "main"]
        for attempt in range(3):
            res = run(push_cmd, cwd=repo_dir, check=False)
            if res.returncode == 0:
                break
            print(f"  [RETRY {attempt + 1}/3] Push failed, refreshing gh auth and retrying...", flush=True)
            subprocess.run(["gh", "auth", "status"], check=False)
        else:
            raise RuntimeError(f"Failed to push {label} batch {start} in {repo_dir}")


def upload_repo(repo_key: str, manifest: dict):
    repo_name = REPOS[repo_key]
    repo_dir = STAGE / repo_name
    print(f"\n============================================================", flush=True)
    print(f"PREPARING & PUSHING REPO: {OWNER}/{repo_name}", flush=True)
    print(f"============================================================", flush=True)
    init_repo_dir(repo_dir, repo_name)

    if repo_key == "core":
        # 1. Commit lightweight code, docs, prints, Blender .blend, manifest, downloader first!
        light_files = [
            "README.md",
            "world_manifest.json",
            "baixar_ventura_completo.py",
            "blender/ventura_asset_library.blend",
            "docs/RESEARCH_AND_LICENSES.md",
            "docs/ARCHITECTURE_AND_MAP.md",
            "docs/QUALITY_AUDIT.md",
            "docs/cc0_assets_manifest.json",
            "engine/VenturaWorldStreamer.js",
            "engine/ElevatedTrainController.js",
            "engine/VenturaAtmosphere.js",
            "engine/index.html",
        ]
        # Add all scripts and prints
        for p in sorted((ROOT / "scripts").glob("*.py")):
            light_files.append(f"scripts/{p.name}")
        for p in sorted((ROOT / "prints").glob("*.png")):
            light_files.append(f"prints/{p.name}")

        staged_light = []
        for rel in light_files:
            src = ROOT / rel
            if src.exists():
                hardlink_or_copy(src, repo_dir / rel)
                staged_light.append(rel)

        run(["git", "add", "--"] + staged_light, cwd=repo_dir)
        run(["git", "commit", "-m", "Initial commit: Ventura Metropolitan core docs, Blender 5.3.1 asset library, WebGPU streaming engine, scripts & Cycles prints"], cwd=repo_dir)
        run(["git", "push", "-u", "origin", "main"], cwd=repo_dir)

        # 2. Push 21 Hero & Infrastructure GLBs in batches of 5
        hero_rels = []
        for e in manifest["hero_modules"]:
            rel = e["relative_path"]
            hardlink_or_copy(ROOT / rel, repo_dir / rel)
            hero_rels.append(rel)
        push_in_batches(repo_dir, hero_rels, batch_size=5, label="hero_modules")

        # 3. Push 10 Central Core Sectors in batches of 5
        core_secs = [e for e in manifest["sectors"] if e["repo_key"] == "core"]
        sec_rels = []
        for e in core_secs:
            rel = e["relative_path"]
            hardlink_or_copy(ROOT / rel, repo_dir / rel)
            sec_rels.append(rel)
        push_in_batches(repo_dir, sec_rels, batch_size=5, label="core_sectors")

    else:
        entries = [e for e in manifest["sectors"] if e["repo_key"] == repo_key]
        write_part_readme(repo_dir, repo_key, repo_name, entries)
        run(["git", "add", "README.md"], cwd=repo_dir)
        run(["git", "commit", "-m", f"Initial commit: {repo_name} sector index README"], cwd=repo_dir)
        run(["git", "push", "-u", "origin", "main"], cwd=repo_dir)

        sec_rels = []
        for e in entries:
            rel = e["relative_path"]
            hardlink_or_copy(ROOT / rel, repo_dir / rel)
            sec_rels.append(rel)
        push_in_batches(repo_dir, sec_rels, batch_size=5, label=f"{repo_key}_sectors")

    # Clean up staging .git packs after successful push to keep VM disk lean!
    shutil.rmtree(repo_dir, ignore_errors=True)
    print(f"[SUCCESS] Finished pushing {OWNER}/{repo_name}!", flush=True)


def main():
    manifest = json.loads((ROOT / "world_manifest.json").read_text())
    targets = sys.argv[1:] if len(sys.argv) > 1 else ["core", "west", "east", "outer"]
    # Refresh git credential helper via gh auth status first
    subprocess.run(["gh", "auth", "status"], check=False)
    for key in targets:
        upload_repo(key, manifest)
    print("\n=== ALL SELECTED REPOSITORIES UPLOADED TO GITHUB ===", flush=True)


if __name__ == "__main__":
    main()
