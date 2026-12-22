# CLAUDE.md

Working notes for Claude Code in this repository: the commands, the rules that span files, and what to ask about first. [CONTEXT.md](CONTEXT.md) holds the background and the domain vocabulary -- styles, layers, the two kinds of "cache", the three meanings of "overlay". Read it before changing MapProxy, Compose or nginx config, or writing user-facing docs. Explanations for users belong in [README.md](README.md) and [docs/](docs/), not here.

## What this repo is

The single-host Docker Compose deployment of Releasable Basemap Tiles (RBT). There is no application code: it's Compose files, service config, two bootstrap/deploy scripts, a custom MapProxy image, and MkDocs guides published to GitHub Pages. Kubernetes/OpenShift lives in [ReleasableBasemapTiles/charts](https://github.com/ReleasableBasemapTiles/charts); the styles come from the private ReleasableBasemapTiles/styles repo.

Request path, with default ports: client -> `nginx` :8082 (optional; the only tile cache) -> `mapproxy` :8081 (uWSGI on :5000 inside; WMS/WMTS and reprojection; stores nothing) -> `tileservergl` :8080 (renders 512px PNGs from `tileserver/data/3857/`). The EPSG:4087 stack adds `tileservergl4087` :8083, reading `tileserver/data/4087/`.

## Repo map

| Path | What it is |
| --- | --- |
| `docker-compose.yaml` | Base stack: `mapproxy` and `tileservergl` |
| `docker-compose.override.yaml` | `nginx`; Compose merges it in automatically unless `-f` flags are given |
| `docker-compose.4087.yaml` | Overlay: adds `tileservergl4087` and points MapProxy at `mapproxy.4087.yaml` |
| `mapproxy/config/mapproxy.yaml` | 18 layers: 6 styles x EPSG:3857/3395/4326 |
| `mapproxy/config/mapproxy.4087.yaml` | `base: mapproxy.yaml` plus only the EPSG:4087 differences |
| `mapproxy/config/uwsgi.ini`, `logging.ini` | uWSGI and logging settings, mounted read-only |
| `Dockerfile.mapproxy`, `mapproxy/environment.yml`, `mapproxy/conda-linux-{64,aarch64}.lock`, `mapproxy/docker/app.py`, `mapproxy/docker/mesh_guard.py` | The custom MapProxy image: `environment.yml` is what it asks for, the lock files are the exact packages it installs (see [Ask first](#ask-first)) |
| `scripts/lock-mapproxy.sh` | Regenerates the two lock files from `environment.yml`, in the image's own micromamba |
| `nginx/config/nginx.conf` | Routing, prefix headers, tile-cache policy |
| `tileserver/config/config.json` | TileserverGL's data (`RBT`, `TERRAIN`) and style registry |
| `tileserver/config/start-tileserver.sh` | Both TileserverGL containers' command: with `PMTILES_URL` set, writes `/tmp/config.json` with the data pointed at PMTiles (see [docs/advanced/pmtiles-s3.md](docs/advanced/pmtiles-s3.md)) |
| `tileserver/styles/RBT-*/` | The six styles, synced from upstream |
| `tileserver/fonts/` | Pre-built PBF glyph ranges: generated, never hand-edited |
| `tileserver/data/{3857,4087}/` | The MBTiles: gitignored, hundreds of GB |
| `deploy.sh`, `deploy.ps1` | Bootstrap and deploy: macOS/Linux/WSL2, and native Windows 11 |
| `docs/`, `README.md`, `CHANGELOG.md`, `images/` | The guides. `scripts/prepare_pages.py` copies them into `site-docs/` and `mkdocs` builds `site/` (both gitignored) |
| `scripts/check.sh`, `.github/scripts/check-*.py` | The checks CI runs, and the same script locally (see [Checks](#checks)) |
| `.github/` | CI, MapProxy image publishing, Pages, changelog, weekly style sync |
| `.claude/rules/` | Rules Claude Code loads together with this file. `commit-push-pr.md`: finish a task with a commit, a push and a pull request |
| `nginx/cache/`, `mapproxy/{data,locks,tile_locks}/` | Runtime bind mounts; git tracks at most a placeholder file in each |

## Checks

There are no unit tests. [`scripts/check.sh`](scripts/check.sh) runs the checks CI runs ([ci.yml](.github/workflows/ci.yml) and [pages.yml](.github/workflows/pages.yml)), and ci.yml calls it, so a local run and CI can't drift apart. [CONTRIBUTING.md](CONTRIBUTING.md) walks contributors through it. Run the groups covering what you changed:

```bash
scripts/check.sh            # every group
scripts/check.sh scripts    # ShellCheck on deploy.sh, .githooks/commit-msg, scripts/check.sh, scripts/lock-mapproxy.sh, the smoke script and start-tileserver.sh; a parse of deploy.ps1
scripts/check.sh compose    # the four Compose stacks (plus one with PMTILES_* set), and nginx -t in the nginx image the Compose file pins
scripts/check.sh configs    # tracked JSON; MapProxy's configs load and keep the MapProxy invariants
scripts/check.sh sync       # the "Keep in sync" facts that can be read from files (check-sync.py)
scripts/check.sh docs       # prepare_pages.py, then mkdocs build --strict
```

A group runs every check even when one fails, then exits 1. A missing tool is a warning locally and a failure under `CI=true`, so don't read a local "skipped" as a pass. The Python groups use `$PYTHON`, else `~/.venvs/rbt-local/bin/python`, else the repo's `.venv/` (gitignored), else `python3`:

```bash
python3 -m venv ~/.venvs/rbt-local
~/.venvs/rbt-local/bin/pip install -r requirements-docs.txt "MapProxy==$(sed -n 's/^ARG MAPPROXY_VERSION=//p' Dockerfile.mapproxy)"
```

The checks name what they read. When you rename a Compose service, reword the README "Requirements" line, change how the image workflow tags, or move a file one of them reads, update the check in the same change: `check-sync.py` fails with "can't find ..." rather than skipping.

CI also runs, on machines this script can't be: `deploy.ps1 -Help` under Windows PowerShell 5.1, then PSScriptAnalyzer at Error severity (the `windows` job); and actionlint on the workflows (`docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:1.7.7 -color`).

No CI job covers macOS's bash 3.2: GitHub's macOS runners were too often unavailable. After changing `deploy.sh`, `scripts/check.sh` or `.github/scripts/smoke-test.sh`, run `/bin/bash -n` on it, and `/bin/bash deploy.sh --help`, on a Mac.

The one check that runs the stack is [smoke.yml](.github/workflows/smoke.yml), on pull requests that can change a running stack. It writes fixture MBTiles (`.github/scripts/make-fixture-mbtiles.py`: one empty vector tile and one flat terrain tile, so each style draws only its background), runs `./deploy.sh [--4087] --perm --deploy` and `--check`, then `.github/scripts/smoke-test.sh [--4087]`, which asserts `/healthz`, `styles.json`, the 18 layers, a GetMap `MISS` then `HIT`, the reprojected layers and which TileserverGL rendered them, the relative `/tileservergl` redirect, which MapProxy config loaded, which data each TileserverGL serves, and a `MISS` again after `--refresh`. A third leg writes the same tiles as PMTiles only (`make-fixture-mbtiles.py --pmtiles`), sets `PMTILES_3857_URL=/data` and `PMTILES_4087_URL=/data` in `.env`, and runs the EPSG:4087 stack with `smoke-test.sh --4087 --pmtiles`. It can't reach S3, so S3 credentials are only proven on a real host. You can run it locally the same way, since `--deploy` and `--refresh` are fine to run. Never `--perm`, `--download` or `--force`. The fixture writer refuses to overwrite files that aren't its own. Delete the fixtures afterwards (`rm tileserver/data/*/RBT.mbtiles tileserver/data/*/TERRAIN.mbtiles`, plus `tileserver/data/*/*.pmtiles` and the `PMTILES_*` lines in `.env` after a PMTiles run): the downloader skips a file that is already there (`RBT.mbtiles` unless the public bucket's copy is newer, `TERRAIN.mbtiles` always), so a leftover fixture would block `--download` from fetching the real data. Don't `sed -i` or `git checkout` a file that a running container bind-mounts as a single file (`nginx/config/nginx.conf`): the new inode leaves the container with a stale mount and `nginx -s reload` fails; edit it in place or recreate the container with `docker compose up -d --force-recreate nginx`.

`docker compose build mapproxy` builds the MapProxy image under the name the Compose file gives it, and runs the Dockerfile's PROJ/EPSG:4087 and WSGI smoke tests and `mesh_guard.py`'s self-test. It's slow; CI builds it on pull requests that touch its inputs.

### Running the stack

The stack only becomes healthy with the MBTiles in `tileserver/data/3857/` (and `tileserver/data/4087/` for that stack), so check they're there first.

```bash
./deploy.sh --deploy              # build, pull, start, wait for healthy; add --4087 and/or --no-nginx for the other stacks
./deploy.sh --refresh             # after editing a style or replacing MBTiles; add the running stack's flags (--4087)
./deploy.sh --check               # read-only PASS/WARN/FAIL report on the machine and the stack; exits 1 on a FAIL
docker compose logs -f mapproxy
docker compose down --remove-orphans
```

Plain `docker compose` means the default stack, unless `.env` sets `COMPOSE_FILE`. For the others, pass the same `-f` list the deploy script prints at the end. [docs/verify.md](docs/verify.md) has the smoke checks, including the `X-Cache-Status` MISS-then-HIT test.

## Ask first

- **Deploy steps that change the machine or fetch data**:
  - `--init`/`-Init` installs packages and Docker, through Homebrew, apt/dnf under sudo, or Chocolatey as Administrator.
  - `--download` and `--force` fetch hundreds of GB of MBTiles from the public Requester Pays bucket, which AWS bills to the account whose credentials the run uses; the README's `aws s3 ls` command shows the current sizes, and `docs/map-data-access.md` the prices.
  - `--perm` runs sudo chown.
  - A run with no step flag does all of the above. The modifiers `--4087`, `--no-nginx` and `--force` (`-Use4087`, `-NoNginx`, `-Force`) are not step flags, so `./deploy.sh --4087` on its own is a full run. Always pair a modifier with a step: `./deploy.sh --4087 --deploy`.
  - `--deploy`, `--refresh` and `docker compose` are fine when the task needs a running stack. On Linux they run through sudo too.
  - `--check`/`-Check` only reads, so it is fine to run whenever it helps (with the stack's flags, such as `--4087`). With `aws` installed it makes `head-object` requests to the public bucket with your AWS credentials (Requester Pays: a fraction of a cent, billed to your account), and with the engine reachable only through sudo on Linux it runs Docker through sudo.
- **The MapProxy image inputs**: `Dockerfile.mapproxy`, `.dockerignore`, `mapproxy/conda-linux-64.lock`, `mapproxy/conda-linux-aarch64.lock`, `mapproxy/docker/app.py`, `mapproxy/docker/mesh_guard.py` and `.github/workflows/mapproxy-image.yml`. Merging a change to any of them rebuilds and pushes `ghcr.io/releasablebasemaptiles/rbt-local/mapproxy:8.1.0` and `:latest`, which the charts repo deploys, so agree the merge with ReleasableBasemapTiles/charts first. The image installs the lock files' exact conda packages rather than solving `mapproxy/environment.yml` at build time, so it is the same each time it is built. To change a dependency, edit `environment.yml`, run `scripts/lock-mapproxy.sh` and commit both. That is a fresh solve, which moves every package to the newest version the specs allow: read the lock diff, build the image and run the smoke test before you ask. A comment or reordering in `environment.yml` changes nothing that ships, and isn't an image input. Their stale Helm chart comments are known and were left alone on purpose (commit ef05eb4).
- **`tileserver/styles/RBT-*/`**: owned by ReleasableBasemapTiles/styles. The weekly Sync styles pull request replaces local edits, so style changes belong upstream.
- **Anything outward-facing**: `v*` tags and GitHub Releases, `gh workflow run` (dispatching `mapproxy-image.yml` publishes an image -- as `8.1.0` and `latest` when run on `main` -- and `sync-styles.yml` opens a pull request), merging, auto-merge and force-pushing. The one exception is a finished task's own branch and pull request: [.claude/rules/commit-push-pr.md](.claude/rules/commit-push-pr.md) says to commit, push and open it without asking.

## Keep in sync

These facts are stated in more than one place. When you change one, grep for the old value and update the rest. Rows marked **(checked)** are verified by `scripts/check.sh sync`, so CI fails when the places disagree; the rest are on you.

| If you change | Also update |
| --- | --- |
| A `deploy.sh` flag, step or behavior | `deploy.ps1` (`--4087` is `-Use4087`, `--no-nginx` is `-NoNginx`, and `--perm`/`-Prep` are different steps), both usage texts, the manual steps in `docs/install-*.md`, and every other mention in README, `docs/` and config comments (`git grep -n -e --no-nginx -e -NoNginx`, say) |
| A port, service name or path prefix | The Compose files (ports and healthchecks), `.env.example`, `uwsgi.ini` (port 5000), `nginx.conf`, MapProxy source URLs, both scripts (usage texts, service lists, closing hints, and `--check`'s port, container and endpoint lists), the `--add-host` names in `scripts/check.sh`, the container names, ports and paths that `.github/scripts/smoke-test.sh` asserts (it only runs against a live stack, so nothing checks them until it runs), README "Endpoints", and `docs/verify.md`, `gis-clients.md`, `advanced/without-nginx.md`, `advanced/epsg-4087.md`, `troubleshooting.md`, `architecture.md` (diagrams included) |
| The set of styles **(checked)** | The style directory, `config.json`, `mapproxy.yaml` (a source, three caches, three layers), `mapproxy.4087.yaml` (a 4087 source and cache, and the 4326 cache's source), `sync-styles.yml`'s sparse-checkout list, and every style list or "six styles"/"18 layers" count in README, `gis-clients.md`, `verify.md`, `deployment-4087.md`, `troubleshooting.md` |
| nginx's cache policy (30 days, 10 GB, what's cached) | `docs/architecture.md` "Tile Caching", `gis-clients.md`, `troubleshooting.md`, README "Requirements", and the free-disk reserve `--check` wants (`MIN_FREE_BYTES_WITH_NGINX` in `deploy.sh`, `$script:MinFreeBytesWithNginx` in `deploy.ps1`: the cache size plus the MapProxy image) |
| MapProxy's WMS `srs` list | `docs/architecture.md`, `docs/gis-clients.md` |
| An image pin **(checked)** | `tileserver-gl` is pinned in both `docker-compose.yaml` and `docker-compose.4087.yaml` (keep them equal). The nginx tag is only in `docker-compose.override.yaml`: `scripts/check.sh` reads it from there. MapProxy's version is `ARG MAPPROXY_VERSION` in `Dockerfile.mapproxy`, where CI reads it, and it's repeated in the `rbt-mapproxy:8.1.0` image name in `docker-compose.yaml`, CONTRIBUTING, and the `8.1.0` mentions in this file and CONTEXT.md. The GHCR tag that the charts repo deploys isn't repeated: `mapproxy-image.yml` reads it from the ARG, and the check fails on a literal tag there |
| The MapProxy image's dependencies **(checked)** | After editing the dependencies in `mapproxy/environment.yml`, regenerate `mapproxy/conda-linux-64.lock` and `mapproxy/conda-linux-aarch64.lock` with `scripts/lock-mapproxy.sh`: each records a fingerprint of the dependencies it was solved from, and `check-sync.py` fails when they disagree. A new `COPY` in `Dockerfile.mapproxy` needs a `!path` line in `.dockerignore` and a line under both `paths:` lists in `mapproxy-image.yml` (also checked) |
| The PMTiles settings **(checked)** | `PMTILES_3857_URL`/`PMTILES_4087_URL`: each tileserver service's `environment` in its Compose file (same `command` in both), `.env.example`, both scripts (`uses_pmtiles`/`pmtiles_url_problem` in `deploy.sh`, `Test-UsesPmtiles`/`Get-PmtilesUrlProblem` in `deploy.ps1`, their usage texts), and `docs/advanced/pmtiles-s3.md`. The URL rules (scheme; no `RBT`/`TERRAIN`) are written three times: `start-tileserver.sh` and both scripts |
| The public bucket **(checked)** | `PUBLIC_S3_*` in `deploy.sh`, `$script:PublicS3*` in `deploy.ps1`, README "Get the Map Data" and `docs/map-data-access.md` (the paths, the region, and its file sizes and prices, which are dated and not checked). How requests are made -- signed, with `--request-payer requester` -- is in `s3_aws` (`deploy.sh`) and `Get-S3SourceArgs`/`Get-S3CommandArgs` (`deploy.ps1`), and in every hand-run `aws s3` command the docs give |
| TileserverGL's renderer pool sizes, or `tileMargin` in `config.json` | `docs/troubleshooting.md` (the pool section, and "Labels Are Cut Off at Tile Edges" for the margin); for the margin also `docs/advanced/pmtiles-s3.md` "Costs", which counts the tiles each render reads |
| A Compose flag or feature a script or Compose file starts using (`healthcheck.start_interval` needs Compose 2.24.0 and Docker Engine 25; `up --wait-timeout` needs 2.17.0) **(checked)** | `MIN_COMPOSE_VERSION` and `MIN_DOCKER_ENGINE_VERSION` in `deploy.sh`, `$script:MinComposeVersion` and `$script:MinDockerEngineVersion` in `deploy.ps1`, README "Requirements", and `docs/troubleshooting.md` "Docker or Docker Compose Is Too Old" |
| Added a docs page | `mkdocs.yml` `nav` -- `mkdocs build --strict` fails otherwise **(checked)** |
| Added a config file that must stay LF | `.gitattributes`, and `Repair-ConfigLineEndings` in `deploy.ps1` |
| The commit conventions | CONTRIBUTING.md, `.cursor/rules/conventional-commits.mdc`, `.githooks/commit-msg`, `commitlint.config.mjs`, `.github/workflows/lint-pr.yml`, `cliff.toml` (how types map to changelog sections), `.github/dependabot.yml` (its commit prefixes), `.github/pull_request_template.md`, `.claude/rules/commit-push-pr.md` (which repeats them in its steps), this file |

## Invariants

Each of these is explained in a comment where it lives. Keep those comments. Those marked **(checked)** fail CI when broken, through `scripts/check.sh` (`check-mapproxy-config.py` and `check-sync.py`) or a CI job.

**Compose**
- No `-f` flags means base plus override (the default stack), unless `.env` sets `COMPOSE_FILE`; any `-f` drops the override. CI validates all four combinations **(checked)**.
- Switching away from a 4087 stack leaves `tileservergl4087` running as an orphan unless `up` gets `--remove-orphans`. The deploy scripts' `--deploy`/`-Deploy` passes it; a hand-run `docker compose up -d` doesn't, so run `docker compose down --remove-orphans` first.
- The `x-logging` block is repeated in each file because YAML anchors don't cross files. Keep the copies identical **(checked)**.
- `container_name`s are fixed, and services reach each other by name on `rbt-network`.

**MapProxy**
- Every cache sets `disable_storage: true`. MapProxy stores nothing; nginx is the only tile cache **(checked)**.
- The EPSG:3395 and EPSG:4326 caches each take the matching EPSG:3857 cache as their source, one reprojection hop; in the 4087 stack, the EPSG:4326 caches take the matching EPSG:4087 cache instead. Don't chain 4326 through 3395 **(checked)**.
- `mapproxy.4087.yaml` merges over `mapproxy.yaml` through `base:`. Mappings merge key by key. Lists named `sources`, `grids`, `bbox`, `tile_size`, `res` or `max_output_pixels` replace the base's, `layers` merge by `name`, an empty list deletes the base's, and every other list is appended. The source of truth is `merge_dict` in MapProxy 8.1.0's `mapproxy/config/loader.py`. Never restate a list such as `services.wms.srs` there; `check-mapproxy-config.py` fails on duplicates **(checked)**.
- `app.py` installs `mesh_guard.py`, which drops the mesh quads that have a non-finite source coordinate. Without it, the first EPSG:4326 request for the world (the level-0 geodetic tile reaches past the south pole, where PROJ answers `inf`) segfaults a uWSGI worker on linux/amd64 (nginx answers 502), while arm64 renders fine. The Dockerfile runs the guard's self-test, so a lock-file regeneration or version bump that breaks it fails the amd64 build; `python mesh_guard.py --unguarded` shows whether upstream has fixed the problem and the guard can go. `scripts/check.sh sync` checks that `app.py` installs it and the Dockerfile copies and runs it **(checked)**; only an amd64 build shows that it works, which is what CI's amd64 image build and smoke test are for.
- `services.wms.srs` replaces MapProxy's default list, so it repeats the five defaults next to EPSG:3395.
- Every grid is `origin: nw` (WMTS silently drops the others) with 512px tiles, matching TileserverGL's `/styles/<ID>/512/{z}/{x}/{y}.png` URLs **(checked)**.
- Only the overlay sources are `transparent: true` **(checked)**.
- `UWSGI_CHEAPER` must stay below `UWSGI_PROCESSES` or uWSGI won't start. uWSGI's `harakiri` (75 s) stays below nginx's `proxy_read_timeout` (80 s) **(checked)**, and the `UWSGI_*` defaults agree everywhere they are written.

**nginx**
- Never add `proxy_set_header` inside a `location`: one there silently discards all the server-level ones.
- Backends are named through a variable (`set $rbt_backend ...; proxy_pass http://$rbt_backend;`), so Docker's DNS resolves them per request. That's what lets nginx start in stacks without `tileservergl4087`. In each location, every `set` comes before `rewrite ... break`.
- The stripped prefix goes back to the backends as `X-Script-Name` (MapProxy) and `X-Forwarded-Path` (TileserverGL), so the URLs they generate keep it.

**TileserverGL and styles**
- Both TileserverGL containers run `start-tileserver.sh`, never the image's start directly. With `PMTILES_URL` empty it execs the image's entrypoint with `-c /config/config.json`, so the default stack starts exactly as the image would. With it set, it writes `/tmp/config.json` with each data entry's `mbtiles` swapped for `pmtiles: <url>/<name>.pmtiles` (first key: TileserverGL reads an entry's type from it) and `options.paths.root` pinned to `/config`, then execs the entrypoint with that. Keep the `/data` mount even then: TileserverGL exits if a configured path is missing. The containers get only `PMTILES_URL` and `AWS_REGION`, never `AWS_PROFILE` (TileserverGL would swap the default credential chain for a `~/.aws` profile the container doesn't have).
- A PMTiles URL must not contain `RBT` or `TERRAIN`: TileserverGL 5.7.0's `dataResolver` takes the first data entry whose file path contains the source's name, so `mbtiles://{RBT}` would draw `TERRAIN.pmtiles`. The start script and both deploy scripts refuse such a URL.
- TileserverGL reads MBTiles and styles only at startup, and nginx can't tell they changed. After changing either, run `./deploy.sh --refresh` with the running stack's flags; without `--4087` it leaves `tileservergl4087` serving the old data.
- The data files are always named `RBT.mbtiles` and `TERRAIN.mbtiles` (`RBT.pmtiles` and `TERRAIN.pmtiles` under a PMTiles URL). Both TileserverGL containers share the config, styles and fonts; only `/data` and `PMTILES_URL` differ.
- A `style.json` must point its sources at `mbtiles://{RBT}` (plus `mbtiles://{TERRAIN}` if it uses the terrain), its sprite at `{styleJsonFolder}/sprite` and its glyphs at `{fontstack}/{range}.pbf`. The weekly sync (`sync-styles.py`) rewrites upstream styles to these, and `check-sync.py` fails on a hand edit that breaks them **(checked)**.
- URLs use the `config.json` key, which is the directory name (`RBT-LIGHT`), never the `id` inside `style.json` (`RBT-CANVAS-LIGHT`).
- `config.json` sets `tileMargin: 128`: TileserverGL draws each 512px tile with 128px around it and crops it back, so labels that cross a tile edge (the canvas styles' widely spaced country names, issue #27) aren't cut off. It's a global option, so it applies to every style and both containers (`start-tileserver.sh` copies `options` unchanged), and with it set, tile requests use TileserverGL's static-map renderer pools, not the tile pools. It costs about 2.25x the drawing work per uncached image, and more MBTiles reads or S3 `GET`s. 256 was tried first and caused problems at zoom 2 in the raster viewer. JSON can't hold a comment, so the rationale lives in `docs/troubleshooting.md` "Labels Are Cut Off at Tile Edges". `smoke-test.sh` checks that a row-0 tile still comes back 512px (1024px at `@2x`).

**deploy.sh**
- It runs under macOS's `/bin/bash` 3.2 with `set -euo pipefail`. That rules out `mapfile`, associative arrays, `${var,,}`, and expanding an array that may be empty; wrap that in a function, as `as_root` and `s3_aws` do. CI doesn't check this, so run `/bin/bash -n deploy.sh` and `/bin/bash deploy.sh --help` on a Mac after a change. `scripts/check.sh` follows the same rules, except `set -e`.
- GNU and BSD `stat` and `date` differ: use `file_mtime_epoch`, `format_epoch` and `parse_iso8601_epoch`.
- On Linux, Compose runs through `sudo`, which drops exported variables, so Compose settings belong in `.env`. Downloads run unprivileged, with the user's own AWS credential chain.
- `.env` is parsed the way Compose parses it: quotes are stripped, an unquoted value ends at the first ` #`. Keep `load_env_file` and `Import-DotEnv` in step with each other.
- A download is bracketed by checks: partial `<name>.<8 hex>` files are removed, the drive must have the object's `ContentLength` free, and the finished file must be that size. When the bucket's metadata can't be read, warn and skip those checks; never block a download that would have worked. That is also why nothing tests for AWS credentials before a download: the public bucket is Requester Pays and needs them, but a missing one surfaces as the AWS CLI's own error plus a pointer to `docs/map-data-access.md`.
- The checks that need no Docker (`require_mbtiles`, `check_uwsgi_settings`) run before anything slow in the deploy step, so a mistake fails in seconds.
- `--check` changes nothing and is never part of a run with no step flags. It runs last, so `--deploy --check` reports on what it just deployed. It reports with `check_pass`/`check_warn`/`check_fail` rather than `die`, finishes every check, and exits 1 only at the end. It reads the public bucket with short timeouts, so an offline machine gets a warning in seconds. A check-only run skips the up-front deploy warnings (its report has the same findings) and uses sudo only when the user can't reach Docker without it.
- Output colors go through `paint`, which prints plain text unless the stream is a terminal and `NO_COLOR` is unset, so `./deploy.sh --check > rbt-check.txt` holds no escape codes. Don't print raw escape sequences.
- Every step must stay safe to re-run, and the script must stay shellcheck-clean **(checked)**.

**deploy.ps1**
- It must work in Windows PowerShell 5.1 under `Set-StrictMode -Version Latest` and `$ErrorActionPreference = 'Stop'`. Check native commands with `$LASTEXITCODE`. Around one that writes to stderr, set a local `$ErrorActionPreference = 'Continue'`, because 5.1 turns that stderr into a terminating error. The `windows` CI job runs `-Help` in 5.1, which catches 5.1-only parse errors and a missing byte-order mark **(checked)**.
- Only `-Init` needs an elevated session.

**Docs and comments**
- Readers may be new to Docker: give copy-pasteable commands, explain terms, and state the expected result.
- The docs and comments write a dash as ` -- `, not an em dash.
- Link with ordinary relative paths (`docs/x.md` from README, `../README.md#anchor` from `docs/`); `prepare_pages.py` rewrites them for the site and fails the build on a link to a path that isn't in the repo **(checked)**. Anchors are GitHub-style slugs, and `pages_hooks.py` makes the site generate the same ones.
- A page's folder under `docs/` is its section in the site's nav and its address: `docs/install/linux.md` is Install › Linux at `/install/linux/`. Put a new page in the folder of the section it is listed under. When a page moves or is renamed, add its old path to `redirect_maps` in `mkdocs.yml`, so links to the old address still work, and tell [ReleasableBasemapTiles/docs](https://github.com/ReleasableBasemapTiles/docs), which publishes these pages too.
- Keep the Mermaid diagrams in README and `docs/architecture.md` matching the Compose files.
- The site is public, so a screenshot shows only `localhost` or the hosted example (`tileserver.releasablebasemaptiles.io`, `mapproxy.releasablebasemaptiles.io`) and only current style IDs -- never an internal host name. Look at every image before committing it.
- Comments in configs and scripts explain *why*: the constraint, or the failure they prevent, often at length. Match that when you edit, and don't strip the existing rationale.

## Git and pull requests

- Every commit subject and pull request title is a [Conventional Commit](https://www.conventionalcommits.org/en/v1.0.0/): `type(scope): description`, where type is one of `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`. The scope is optional: CONTRIBUTING suggests `deploy`, `mapproxy`, `compose` and `ci`, and the history also has `styles`, `pages` and `deps`. Don't use `chore(changelog)` or `chore(release)`, because git-cliff leaves those commits out of the changelog. A breaking change takes `!` (`refactor!: ...`) or a `BREAKING CHANGE:` footer.
- The Lint PR workflow checks the title and every commit on the branch. Commits go through commitlint's conventional config: no line over 100 characters (URLs included), and a subject that starts lower-case and has no trailing period.
- Commit bodies are prose: what changed and why, with bullets for lists. `git log` shows the style.
- Pull requests are squash-merged, so the title becomes the changelog line. Fill in the template's Summary and Test plan.
- When a task has changed files and is finished, commit it, push it and open its pull request without asking first. [.claude/rules/commit-push-pr.md](.claude/rules/commit-push-pr.md) has the steps and the limits.
- Never put `[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]` or `[actions skip]` in a commit message, not even quoted. A squash merge that carries one runs no workflows: no CI, no Pages, no changelog.
- Don't edit `CHANGELOG.md`. The Changelog workflow regenerates it from the commits.
- `v*` tags version this repository, independently of the MapProxy image's `8.1.0`. GitHub Releases are made by hand.
- `git config core.hooksPath .githooks` turns on the local commit-msg check.

When a term, a sync point or a rule here changes, update this file and CONTEXT.md in the same pull request.
