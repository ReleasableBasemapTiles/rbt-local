#!/usr/bin/env python3
"""Write tiny fixture RBT.mbtiles and TERRAIN.mbtiles for the smoke test.

The real MBTiles are hundreds of GB, so CI can't download them. TileserverGL
only needs files it can open, so the smoke test (.github/workflows/smoke.yml)
runs the whole stack on these instead. The fixtures hold one empty vector
tile and one flat terrain tile, so every style draws only its background:
enough to prove the stack starts, the styles load, and a tile is rendered,
proxied and cached, and nothing more. They say nothing about the map data.

Writes tileserver/data/3857/ and tileserver/data/4087/ (both gitignored), the
two places the Compose files mount:

    python3 .github/scripts/make-fixture-mbtiles.py

With --pmtiles it writes the same two tiles as RBT.pmtiles and
TERRAIN.pmtiles instead (PMTiles v3, also with the standard library), for the
smoke test's PMTiles leg, which points PMTILES_3857_URL and PMTILES_4087_URL
at the containers' /data (see docs/deployment-pmtiles-s3.md). It writes no
MBTiles then, so a stack that fell back to MBTiles would have none to serve.

It never overwrites a file it didn't write: an existing file that isn't one
of these fixtures stops the script, so running it on a machine with the real
data can't destroy a download.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sqlite3
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_MARK = "Fixture for CI smoke tests. Not map data."

# Web Mercator's extent, which the real RBT tiles also cover.
BOUNDS = "-180.0,-85.0511,180.0,85.0511"
CENTER = "0,0,0"


def png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    """A solid-color RGB PNG, written with the standard library."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    row = b"\x00" + bytes(rgb) * width  # filter type 0 (none), then the pixels
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(row * height))
        + chunk(b"IEND", b"")
    )


def flat_terrain_tile() -> bytes:
    """A 256px terrain-RGB tile of zero elevation. With config.json's
    `encoding: mapbox`, elevation = -10000 + (R * 65536 + G * 256 + B) * 0.1,
    so 0 m is 100000 = (1, 134, 160)."""
    return png(256, 256, (1, 134, 160))


def is_fixture(path: Path) -> bool:
    """True when `path` is an MBTiles or PMTiles file this script wrote."""
    if path.suffix == ".pmtiles":
        return pmtiles_description(path) == FIXTURE_MARK
    try:
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
            row = db.execute("SELECT value FROM metadata WHERE name = 'description'").fetchone()
    except sqlite3.Error:
        return False
    return bool(row) and row[0] == FIXTURE_MARK


def refuse_real_data(paths: list[Path]) -> None:
    """Stop before writing anything if any of `paths` exists and isn't a fixture.
    Checking them all first keeps a half-written mix of fixtures and real files
    from being left behind."""
    real = [path for path in paths if path.exists() and not is_fixture(path)]
    if real:
        sys.exit(
            "These exist and aren't fixtures this script wrote -- is it the real map data? "
            "Not touching anything. Move them away if you really want the fixtures:\n  "
            + "\n  ".join(str(path) for path in real)
        )


def write_mbtiles(path: Path, metadata: dict[str, str], tile: bytes) -> None:
    """One tile at z0/x0/y0, in the MBTiles schema (tile_row counts from the south)."""
    path.unlink(missing_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(path)
    try:
        db.execute("CREATE TABLE metadata (name text, value text)")
        db.execute(
            "CREATE TABLE tiles (zoom_level integer, tile_column integer, "
            "tile_row integer, tile_data blob)"
        )
        db.execute("CREATE UNIQUE INDEX tile_index ON tiles (zoom_level, tile_column, tile_row)")
        db.executemany("INSERT INTO metadata VALUES (?, ?)", sorted(metadata.items()))
        db.execute("INSERT INTO tiles VALUES (0, 0, 0, ?)", (tile,))
        db.commit()
    finally:
        db.close()


# -- PMTiles (https://github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md) --

PMTILES_HEADER = struct.Struct("<7sBQQQQQQQQQQQBBBBBBiiiiBii")  # 127 bytes
COMPRESSION_NONE, COMPRESSION_GZIP = 1, 2
TILE_TYPE = {"pbf": 1, "png": 2}  # MVT, PNG


def varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def e7(degrees: str) -> int:
    return round(float(degrees) * 10_000_000)


def write_pmtiles(path: Path, metadata: dict[str, str], tile: bytes) -> None:
    """One tile at z0/x0/y0 (tile id 0): header, root directory, metadata,
    then the tile. The directory and metadata are gzipped, as tools write
    them; the tile is stored as MBTiles stores it (vector tiles gzipped)."""
    path.unlink(missing_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)

    # One entry: tile id 0 (delta from 0), run length 1, the tile's length,
    # and its offset in the tile data plus 1 (the first entry's offset is
    # always written that way).
    directory = gzip.compress(varint(1) + varint(0) + varint(1) + varint(len(tile)) + varint(1))
    fmt = metadata["format"]
    meta = {key: value for key, value in metadata.items() if key != "json"}
    meta.update(json.loads(metadata.get("json", "{}")))
    meta_bytes = gzip.compress(json.dumps(meta).encode())

    root_offset = PMTILES_HEADER.size
    meta_offset = root_offset + len(directory)
    data_offset = meta_offset + len(meta_bytes)
    west, south, east, north = BOUNDS.split(",")
    lon, lat, zoom = CENTER.split(",")
    header = PMTILES_HEADER.pack(
        b"PMTiles", 3,
        root_offset, len(directory),
        meta_offset, len(meta_bytes),
        data_offset, 0,  # no leaf directories
        data_offset, len(tile),
        1, 1, 1,  # addressed tiles, tile entries, tile contents
        1,  # clustered
        COMPRESSION_GZIP,  # directories and metadata
        COMPRESSION_GZIP if fmt == "pbf" else COMPRESSION_NONE,  # tiles
        TILE_TYPE[fmt],
        int(metadata["minzoom"]), int(metadata["maxzoom"]),
        e7(west), e7(south), e7(east), e7(north),
        int(zoom), e7(lon), e7(lat),
    )
    path.write_bytes(header + directory + meta_bytes + tile)


def pmtiles_description(path: Path) -> str | None:
    """The metadata's description, or None when `path` isn't readable PMTiles."""
    try:
        with path.open("rb") as file:
            fields = PMTILES_HEADER.unpack(file.read(PMTILES_HEADER.size))
            if fields[0] != b"PMTiles":
                return None
            file.seek(fields[4])
            meta = json.loads(gzip.decompress(file.read(fields[5])))
    except (OSError, struct.error, ValueError, EOFError):
        return None
    return meta.get("description") if isinstance(meta, dict) else None


def rbt_metadata() -> dict[str, str]:
    return {
        "name": "RBT fixture",
        "description": FIXTURE_MARK,
        "format": "pbf",
        "type": "baselayer",
        "version": "1",
        "minzoom": "0",
        "maxzoom": "0",
        "bounds": BOUNDS,
        "center": CENTER,
        "json": json.dumps({"vector_layers": [{"id": "fixture", "fields": {}}]}),
    }


def terrain_metadata() -> dict[str, str]:
    return {
        "name": "TERRAIN fixture",
        "description": FIXTURE_MARK,
        "format": "png",
        "type": "baselayer",
        "version": "1",
        "minzoom": "0",
        "maxzoom": "0",
        "bounds": BOUNDS,
        "center": CENTER,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=ROOT / "tileserver" / "data",
        help="the directory holding 3857/ and 4087/ (default: tileserver/data)",
    )
    parser.add_argument(
        "--pmtiles",
        action="store_true",
        help="write RBT.pmtiles and TERRAIN.pmtiles instead of the MBTiles",
    )
    args = parser.parse_args()
    suffix, write = (".pmtiles", write_pmtiles) if args.pmtiles else (".mbtiles", write_mbtiles)

    # A vector tile with no layers is a valid, empty tile: zero bytes of
    # protobuf, gzipped the way MBTiles stores them.
    empty_vector_tile = gzip.compress(b"")
    directories = [args.data_dir / projection for projection in ("3857", "4087")]
    rbt, terrain = "RBT" + suffix, "TERRAIN" + suffix
    refuse_real_data([d / name for d in directories for name in (rbt, terrain)])
    for directory in directories:
        write(directory / rbt, rbt_metadata(), empty_vector_tile)
        write(directory / terrain, terrain_metadata(), flat_terrain_tile())
        print(f"wrote {directory / rbt} and {directory / terrain}")


if __name__ == "__main__":
    main()
