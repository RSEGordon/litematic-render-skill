# Litematic Render Skills

[简体中文](README.md) · **English**

Agent skills and scripts for rendering Minecraft Java `.litematic` schematics into **13-view transparent renders, engineering sheets, blueprints, and material lists** via a local Minecraft client.

[Local client Skill](skills/litematic-client/SKILL.md) · [Local service Skill](skills/litematic-service/SKILL.md) · [Test report (Chinese)](REPORT.md) · [MIT License](LICENSE)

> **Before you run**: This repository ships skills, scripts, and patches only — **no** Minecraft binaries, mods, Gradle distributions, or sample schematics are bundled. First run requires internet access to fetch upstream sources and game assets.

## Choose a mode

| Use case | Skill | Tasks & output location |
| --- | --- | --- |
| General renders, huge models, long corridors, or multi-region merges | [Local client (`litematic-client`)](skills/litematic-client/SKILL.md) | Isolated temp project; outputs written to your target directory |
| Existing `combined` deployment reusing a queue or fetching past jobs | [Local service (`litematic-service`)](skills/litematic-service/SKILL.md) | Persistent task list on your local service |

## Quick start

### Requirements

- **Common**: Python 3.11–3.13, Git, tar, JDK 25, OpenGL
- **Windows**: Uses Microsoft YaHei and Arial
- **Linux**: Requires Noto CJK and DejaVu fonts; headless setups need Xvfb, xauth, and Mesa (see [client Skill](skills/litematic-client/SKILL.md))

### Windows PowerShell

```powershell
$env:JAVA_HOME = 'D:\path\to\jdk-25'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r skills/litematic-client/requirements.txt

# Inspect bounds and resource usage without launching the game
.\.venv\Scripts\python.exe skills/litematic-client/scripts/render.py 'D:\models\example.litematic' --inspect

# Render (output directory must be empty or new; add --capture-size 4096 for long models)
.\.venv\Scripts\python.exe skills/litematic-client/scripts/render.py 'D:\models\example.litematic' 'D:\renders\example'
```

### Linux / macOS

```bash
export JAVA_HOME=/path/to/jdk-25
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r skills/litematic-client/requirements.txt
python skills/litematic-client/scripts/render.py ./example.litematic ./output
```

### Installing into an Agent or using Service mode

- **Agent installation**: Copy the entire `skills/litematic-*` directory intact, preserving patches, Java sources, and scripts.
- **Service mode**: Only `requests` is required. Run `python skills/litematic-service/scripts/service.py` from the repo root for a read-only check.

## Outputs & rendering limits

- **Sparse rendering for huge schematics**: Large schematics stream non-air blocks directly from NBT into WikiRenderer under Minecraft 26.2, exceeding 30M-block bounding boxes without requiring chunks within render distance (tested up to 1282×256×771 across 10 regions and 2117-block-long lines). **Height remains capped at 384 blocks**, subject to RAM, VRAM, and complexity.
- **Blueprints & cutaways**: 10-view engineering layout (6 orthographic + 4 isometric views with outer dimensions in blocks). When suitable interior space is detected, the top-left isometric view automatically becomes a cutaway (`--cutaway off` keeps the full isometric view).
- **Views & edge extraction**: `views/` contains 13 transparent color renders (10 composed onto the sheet). `mcoo_` color renders pair 1:1 with transparent white-line blueprints using color, alpha, and depth to separate glass, silhouettes, and same-color steps. Benchmarks and limits are in [REPORT.md](REPORT.md).

## Key options

| Flag | Description |
| --- | --- |
| `--engine auto` | Default; uses sparse grid for multi-region, >2M-block volume, or ≥384 diagonal, else world placement |
| `--engine sparse` / `world` | Force sparse grid or world placement |
| `--capture-size 2048` / `4096` | Pre-crop square capture resolution (default 2048; prefer 4096 for long models) |
| `--heap-gib 6` | Max Java heap size in GiB for the game process |
| `--cutaway off` | Disable automatic top-left cutaway on the blueprint sheet |
| `--repo <upstream_dir> --offline` | Reuse local upstream Git objects and warmed Gradle caches |

## Credits & license

Released under [MIT](LICENSE). Scripts extract the Fabric project and 2.0.1 composer from [litematic_render](https://github.com/RSEGordon/litematic_render/tree/0640d5889ba302567e0778849ad3a61b23d61903) (MIT, RSEGordon) and apply `client.patch`.

- [WikiRenderer](https://modrinth.com/project/7x65n82E) (Pigicial, MIT) & [Isometric Renders](https://github.com/gliscowo/isometric-renders) (gliscowo, MIT) for offscreen rendering APIs.
- [Litematica](https://github.com/maruohon/litematica) (maruohon, LGPL-3.0) file format read-only; no Litematica code included.
- Minecraft and its assets belong to Mojang ([Minecraft EULA](https://www.minecraft.net/eula)).
