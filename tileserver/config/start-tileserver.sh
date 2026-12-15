#!/bin/bash
# Starts TileserverGL in the tileservergl and tileservergl4087 containers,
# whose Compose `command` runs it. It decides where the map data comes from:
#
# - PMTILES_URL unset or empty (the default): exactly the image's own start
#   with /config/config.json, whose RBT and TERRAIN entries are the MBTiles in
#   the container's /data mount.
# - PMTILES_URL set (from PMTILES_3857_URL or PMTILES_4087_URL in .env): the
#   same config.json, except that each data entry reads <name>.pmtiles under
#   that URL instead of <name>.mbtiles -- an s3://bucket/prefix (read with the
#   AWS SDK's default credential chain, such as the EC2 instance's role), an
#   http(s):// URL, or an absolute path in the container (the smoke test's
#   /data fixtures). See docs/deployment-pmtiles-s3.md.
#
# The two containers share one config.json but need different URLs, and
# TileserverGL substitutes no variables in its config, so this writes a copy
# per container at every start. The data keys stay RBT and TERRAIN, so the
# styles' mbtiles://{RBT} and mbtiles://{TERRAIN} sources need no change:
# TileserverGL finds a style's source by data key and takes the file type
# from the data entry, not from the scheme in the style.
#
# The image's entrypoint (/usr/src/app/docker-entrypoint.sh) runs this script
# directly because its first argument, bash, is an executable. This hands
# back to it with -c, the way the image starts on its own: it starts Xvfb and
# execs node, which stays the container's main process.

set -euo pipefail

ENTRYPOINT=/usr/src/app/docker-entrypoint.sh
CONFIG=/config/config.json
# /config is mounted read-only; /tmp is writable by the image's node user.
GENERATED_CONFIG=/tmp/config.json

url="${PMTILES_URL:-}"
if [[ -z "$url" ]]; then
  exec "$ENTRYPOINT" -c "$CONFIG"
fi

# A trailing slash would double up when the file name is appended.
while [[ "$url" == */ ]]; do
  url="${url%/}"
done

# deploy.sh and deploy.ps1 make the same two checks before they start
# anything; these catch a URL set some other way (a hand-run docker compose),
# so the container's log says what is wrong instead of TileserverGL failing
# on it later.
case "$url" in
  s3://?* | http://?* | https://?* | /?*) ;;
  *)
    echo "ERROR: PMTILES_URL='$PMTILES_URL' must be an s3://bucket/prefix, an http(s):// URL, or an absolute path in the container" >&2
    exit 1
    ;;
esac
# TileserverGL 5.7.0 matches a style's source to the first data entry (in
# config.json order, TERRAIN first) whose file path merely contains the
# source's name, before it would reach the entry with that key. A URL
# containing RBT would make mbtiles://{RBT} draw TERRAIN.pmtiles.
case "$url" in
  *RBT* | *TERRAIN*)
    echo "ERROR: PMTILES_URL='$url' contains RBT or TERRAIN, which makes TileserverGL pick the wrong file for a style's source. Keep the PMTiles under a prefix without those words." >&2
    exit 1
    ;;
esac

# Node is the only JSON tool the image is sure to have. `pmtiles` is written
# as the entry's first key because TileserverGL's style loader reads an
# entry's file type from its first key.
# shellcheck disable=SC2016 # JavaScript, not shell: the ${...} are its own.
node -e '
const fs = require("fs");
const path = require("path");
const [configPath, base, outPath] = process.argv.slice(1);
const config = JSON.parse(fs.readFileSync(configPath, "utf8"));
config.options = config.options || {};
const paths = (config.options.paths = config.options.paths || {});
// TileserverGL resolves options.paths against the directory of the config
// file it is given. The copy is in /tmp, so pin the root to the original
// one, and fonts, styles and /data resolve as before.
paths.root = path.resolve(path.dirname(configPath), paths.root || "");
for (const [id, entry] of Object.entries(config.data || {})) {
  if (typeof entry.mbtiles !== "string") continue;
  const { mbtiles, ...rest } = entry;
  const file = `${base}/${path.basename(mbtiles, ".mbtiles")}.pmtiles`;
  config.data[id] = { pmtiles: file, ...rest };
  console.error(`start-tileserver.sh: data "${id}" reads ${file}`);
}
fs.writeFileSync(outPath, JSON.stringify(config, null, 2));
' "$CONFIG" "$url" "$GENERATED_CONFIG"

exec "$ENTRYPOINT" -c "$GENERATED_CONFIG"
