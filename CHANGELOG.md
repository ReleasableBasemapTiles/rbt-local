# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Remove the macOS bash 3.2 job
- Bump maptiler/tileserver-gl from v5.7.0 to v5.8.0

## [4.0.0] - 2026-12-22

### Added

- Add a read-only --check / -Check step
- Serve map data from S3 PMTiles
- [**breaking**] Download the map data from the public Requester Pays bucket

### Changed

- Smooth first-run onboarding and add an operations guide
- Bump mkdocs-material from 9.7.7 to 9.8.1
- Add cross-file sync checks, PowerShell 5.1 and bash 3.2 jobs, and scripts/check.sh
- Add a full-stack smoke test on fixture MBTiles
- Pin the image's conda packages with lock files
- Bump mkdocs-material from 9.8.1 to 9.8.2
- Explain tileMargin and its cost
- Check rendered tiles keep their size with a margin
- Remove GIS client screenshots that showed an internal host name
- Put the Install and Advanced pages in docs/install/ and docs/advanced/
- Add a Claude rule to commit, push and open a pull request after each task
- Rename the role option to Option B on the map data access page
- Split the map data's download cost into the first download and each month after
- Drop the note that the option letters are the RBT program's own names
- Note the EPSG:3395 data in the public bucket, which the deployment doesn't use
- Sync matching styles from upstream ([#57](https://github.com/ReleasableBasemapTiles/rbt-local/pull/57))
- Bump mkdocs-material from 9.8.2 to 9.8.3

### Fixed

- Preflight downloads, parse .env like compose, and clean up orphans
- Relative nginx redirects, read-only assets, and a tighter build context
- Probe health checks every 5s at startup and require Docker 25
- Stop EPSG:4326 requests segfaulting workers on amd64
- Render raster tiles with a margin so wide labels aren't clipped
- Lower tileMargin to 128 to fix zoom 2 in the raster viewer

### Security

- Move the image to the Debian 13 micromamba base

## [3.1.0] - 2026-11-12

### Changed

- Read the styles repo with a deploy key instead of a PAT
- Sync matching styles from upstream
- Bump mambaorg/micromamba ([#28](https://github.com/ReleasableBasemapTiles/rbt-local/pull/28))
- Bump nginx from 1.30-alpine to 1.31-alpine ([#26](https://github.com/ReleasableBasemapTiles/rbt-local/pull/26))
- Bump tileserver-gl to v5.7.0 and MapProxy to 8.1.0 ([#32](https://github.com/ReleasableBasemapTiles/rbt-local/pull/32))

## [3.0.0] - 2026-09-29

### Added

- Download MBTiles from the public RBT mirror by default ([#22](https://github.com/ReleasableBasemapTiles/rbt-local/pull/22))

### Changed

- Publish the guides on GitHub Pages ([#16](https://github.com/ReleasableBasemapTiles/rbt-local/pull/16))
- Add a release notes page to the docs site ([#20](https://github.com/ReleasableBasemapTiles/rbt-local/pull/20))
- Bump the github-actions group with 6 updates ([#19](https://github.com/ReleasableBasemapTiles/rbt-local/pull/19))
- Let the changelog workflow run by hand ([#21](https://github.com/ReleasableBasemapTiles/rbt-local/pull/21))
- Explain the public-mirror download and drop the credentials request
- [**breaking**] Remove the Helm chart, which now lives in its own repo
- Match the install guides' chmod to deploy.sh
- Add CLAUDE.md and CONTEXT.md

### Fixed

- Load heading slugs from a hook file ([#17](https://github.com/ReleasableBasemapTiles/rbt-local/pull/17))
- Review fixes across deploy scripts, nginx, mapproxy, tileserver, chart, ci and docs ([#18](https://github.com/ReleasableBasemapTiles/rbt-local/pull/18))

## [2.0.1] - 2026-09-22

### Changed

- Update README to include release history and contribution guidelines
- Sync matching styles from upstream
- Sync matching styles from upstream ([#15](https://github.com/ReleasableBasemapTiles/rbt-local/pull/15))

### Fixed

- Read style.json on the Actions Python ([#14](https://github.com/ReleasableBasemapTiles/rbt-local/pull/14))

## [2.0.0] - 2026-09-17

### Added

- Add native Windows 11 PowerShell deploy script (Chocolatey, no WSL2)
- Add macOS/Fedora support to deploy.sh, .env loading, and split docs by OS
- Add EPSG:4087 dual-TileserverGL deployment for sharper EPSG:4326 output
- Add a Helm chart for OpenShift/Kubernetes deployment

### Changed

- Init
- Expose the three canvas styles through MapProxy
- Advertise EPSG:3395 on the WMS service
- Make the docs describe the projections MapProxy actually serves
- Expose every style natively in EPSG:4326 through MapProxy
- Update LICENSE.md to remove references to the Army Geospatial Center (AGC) and streamline attribution details for Releasable Basemap Tiles (RBT) Styles. Adjusted example attribution link and clarified licensing terms for design features and sprites.
- Document all four deployment options and fix a with/without-nginx mixup
- Update README.md to clarify EPSG layer mappings in flowchart
- Update client connections in README
- Update MapProxy and TileserverGL configurations for improved performance and accuracy
- Refactor deployment scripts to build and pull Docker images for MapProxy
- Refactor Helm chart for S3 integration and remove Dockerfile.assets

### Fixed

- Fix the --4087 stack silently ignoring mapproxy.4087.yaml

[unreleased]: https://github.com/ReleasableBasemapTiles/rbt-local/compare/v4.0.0..HEAD
[4.0.0]: https://github.com/ReleasableBasemapTiles/rbt-local/compare/v3.1.0..v4.0.0
[3.1.0]: https://github.com/ReleasableBasemapTiles/rbt-local/compare/v3.0.0..v3.1.0
[3.0.0]: https://github.com/ReleasableBasemapTiles/rbt-local/compare/v2.0.1..v3.0.0
[2.0.1]: https://github.com/ReleasableBasemapTiles/rbt-local/compare/v2.0.0..v2.0.1
[2.0.0]: https://github.com/ReleasableBasemapTiles/rbt-local/releases/tag/v2.0.0

