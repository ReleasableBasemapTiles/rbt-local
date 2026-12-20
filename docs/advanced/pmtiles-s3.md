# Advanced: Serving the Map Data from S3 (PMTiles)

By default each TileserverGL container reads its map data -- `RBT.mbtiles` and `TERRAIN.mbtiles` -- from a folder on the host (`tileserver/data/3857/`, plus `tileserver/data/4087/` in the [EPSG:4087 deployment](epsg-4087.md)). That costs hundreds of GB of disk and a long download (see [Get the Map Data](../../README.md#get-the-map-data)).

If the same data is in an Amazon S3 bucket as **PMTiles**, TileserverGL can read it from there instead. PMTiles is a single-file tile archive, like MBTiles, but laid out so that a server can fetch one tile at a time with an HTTP range request (a request for just part of a file), so nothing has to be downloaded in advance. TileserverGL 5.7.0, the version this stack pins, reads PMTiles from S3 itself.

Nothing else changes: the same styles, the same 18 MapProxy layers, the same ports, and nginx caches the rendered images as before. It is a setting, not a separate deployment, and it works with all four [deployments](../../README.md#deployment-options).

## When to use it

It suits a host in AWS, such as an EC2 instance, in the same region as the bucket:

- **Less disk, no download**: the host needs no MBTiles at all for a projection served from S3.
- **One copy of the data**: several hosts can read the same bucket, and replacing a file in S3 updates them all (after a [refresh](#updating-the-data)).

What it costs:

- **Slower uncached tiles**: a tile nginx hasn't cached yet needs a few S3 requests (each one tens of milliseconds) instead of local disk reads. nginx's tile cache serves repeats as fast as before.
- **S3 request charges**: see [Costs](#costs).
- **A network dependency**: the containers need S3 to start and to render. A host that has to work offline should keep the MBTiles.

## What you need

1. **The files in S3**, named exactly like this, one prefix per projection:

    ```text
    s3://my-bucket/pmtiles/3857/RBT.pmtiles
    s3://my-bucket/pmtiles/3857/TERRAIN.pmtiles
    s3://my-bucket/pmtiles/4087/RBT.pmtiles       (only for the EPSG:4087 deployment)
    s3://my-bucket/pmtiles/4087/TERRAIN.pmtiles   (only for the EPSG:4087 deployment)
    ```

    The RBT team publishes both files for each projection next to the MBTiles, in the public bucket: [Getting Access to the Map Data](../map-data-access.md) lists them and shows the AWS sign-in that copying them needs. Copy them into a bucket of your own rather than pointing `PMTILES_3857_URL` at the public one: that bucket is Requester Pays, and the containers' requests don't carry the flag that accepts the charge, so S3 would refuse them.

    The prefix (`pmtiles/3857` here) can be anything except text containing `RBT` or `TERRAIN`: TileserverGL 5.7.0 matches each style's data to the first file whose path merely contains the data's name, so a prefix like `RBT/3857` would make every style draw the terrain file instead of the map. The deploy scripts and the containers refuse such a prefix.

2. **Read access for the containers.** They use the AWS SDK's default credential chain, which on EC2 means the instance's IAM role. That role needs `s3:GetObject` on the files, for example:

    ```json
    {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Action": "s3:GetObject",
          "Resource": "arn:aws:s3:::my-bucket/pmtiles/*"
        }
      ]
    }
    ```

    Adding `s3:ListBucket` on `arn:aws:s3:::my-bucket` is optional: with it, a misnamed file shows up as "not found" in the logs rather than "access denied". The containers never write to the bucket.

3. **A metadata hop limit of 2 or more (EC2 with IMDSv2).** The containers get the role's credentials from the instance metadata service (IMDS), and Docker's network adds one hop on the way. An instance that requires IMDSv2 with the default hop limit of 1 drops the answer, so the containers find no credentials. Check it with the AWS CLI (replace the instance ID):

    ```bash
    aws ec2 describe-instances --instance-ids i-0123456789abcdef0 --query 'Reservations[].Instances[].MetadataOptions'
    ```

    Expect `"HttpPutResponseHopLimit": 2` or more. If it shows `1`, raise it -- this changes the instance's settings, so check with whoever manages it first:

    ```bash
    aws ec2 modify-instance-metadata-options --instance-id i-0123456789abcdef0 --http-put-response-hop-limit 2
    ```

4. **The bucket's region**, if it isn't `us-east-1` (TileserverGL's default): set `AWS_REGION` in `.env`, as below.

5. **A cheap network path to S3**: run the instance in the bucket's region. From a private subnet, reach S3 through an S3 gateway VPC endpoint rather than a NAT gateway, which charges for every GB it carries.

Outside EC2 (on a workstation, say), the containers have no credentials to find: the Compose files pass them only `PMTILES_URL` and `AWS_REGION`, never your `AWS_PROFILE` or `~/.aws`. Serve the MBTiles there instead.

## Setting it up

Add these lines to `.env` in the repository folder (copy [.env.example](../../.env.example) to `.env` first if you don't have one), with your bucket and prefixes:

```bash
PMTILES_3857_URL=s3://my-bucket/pmtiles/3857
# Only for the EPSG:4087 deployment:
PMTILES_4087_URL=s3://my-bucket/pmtiles/4087
# Only if the bucket isn't in us-east-1:
#AWS_REGION=us-west-2
```

Put them in `.env`, not just in your shell: Compose reads `.env` and passes each container its own URL, and on Linux the deploy script runs Compose through `sudo`, which drops your shell's variables. You can set either variable on its own, for example to serve the EPSG:3857 data from S3 and the EPSG:4087 data from local MBTiles.

Then deploy as usual, with your deployment's flags:

```bash
./deploy.sh --4087 --deploy        # EPSG:4087 deployment; plain --deploy for the default one
```

```powershell
.\deploy.ps1 -Use4087 -Deploy
```

Expect the script's first lines to name the data source, such as `EPSG:3857 map data: RBT.pmtiles and TERRAIN.pmtiles in s3://my-bucket/pmtiles/3857 (PMTILES_3857_URL)`. The deploy no longer asks for that projection's MBTiles, and `--download`/`-Download` skips them.

Running Compose yourself works too, with the same `-f` flags as always: Compose reads `.env` on its own.

### How it works

Both TileserverGL containers share one [`config.json`](../../tileserver/config/config.json), whose `RBT` and `TERRAIN` entries name the MBTiles files. Each container starts through [`tileserver/config/start-tileserver.sh`](../../tileserver/config/start-tileserver.sh), which receives that container's URL as `PMTILES_URL`:

- **Empty** (the default): it starts TileserverGL with `config.json`, exactly as the image would on its own.
- **Set**: it writes a copy of `config.json` to `/tmp/config.json` inside the container, with each entry pointing at `<PMTILES_URL>/RBT.pmtiles` and `<PMTILES_URL>/TERRAIN.pmtiles` instead, and starts TileserverGL with that copy.

The entries keep the names `RBT` and `TERRAIN`, so the styles, which refer to their data as `mbtiles://{RBT}` and `mbtiles://{TERRAIN}`, need no change: TileserverGL looks the data up by that name, whatever kind of file it is.

```mermaid
flowchart LR
  mapproxy["mapproxy"]
  tileservergl["tileservergl<br/>EPSG:3857"]
  tileservergl4087["tileservergl4087<br/>EPSG:4087<br/>(EPSG:4087 deployment)"]
  s3[("S3: PMTILES_3857_URL<br/>RBT.pmtiles, TERRAIN.pmtiles")]
  s34087[("S3: PMTILES_4087_URL<br/>RBT.pmtiles, TERRAIN.pmtiles")]

  mapproxy -->|"EPSG:3857 tiles"| tileservergl
  mapproxy -->|"EPSG:4087 tiles"| tileservergl4087
  tileservergl -->|"range requests"| s3
  tileservergl4087 -->|"range requests"| s34087
```

The URL can also be an `https://` address of a web server that hosts the files, or an absolute path inside the container: `/data` is the container's own `tileserver/data/<epsg>/` folder, so `PMTILES_3857_URL=/data` serves PMTiles files you copied into `tileserver/data/3857/` (the CI smoke test uses this).

## Verifying it's working

```bash
./deploy.sh --4087 --check        # with your deployment's flags
```

Expect a `PASS` naming each S3 file and its size, and `PASS` for each TileserverGL container running and healthy. The script looks for the files with this machine's own AWS credentials, which may differ from the containers', so a file it can't see is only a `WARN`; the containers' health is what counts.

Then look at what each container is reading:

```bash
docker logs tileservergl 2>&1 | grep start-tileserver.sh
```

Expect one line per file, such as `start-tileserver.sh: data "RBT" reads s3://my-bucket/pmtiles/3857/RBT.pmtiles`. Use `tileservergl4087` for the EPSG:4087 container.

Ask a container for its data and for a rendered tile (port 8083 for `tileservergl4087`):

```bash
curl -fsS http://localhost:8080/data/RBT.json
curl -fsS -o /dev/null -w '%{http_code}\n' http://localhost:8080/styles/RBT-TOPO/512/0/0/0.png
```

Expect a JSON document describing the vector tiles, then `200`. [Verifying Your Installation](../verify.md) has the rest of the checks, including nginx's `MISS` then `HIT`.

If a container keeps restarting instead, see [TileserverGL Restarts When Reading PMTiles from S3](../troubleshooting.md#tileservergl-restarts-when-reading-pmtiles-from-s3).

## Updating the data

Upload the new files over the old ones, under the same names, then refresh the stack with your deployment's flags:

```bash
./deploy.sh --4087 --refresh
```

TileserverGL reads each file's header and index when it starts, and nginx keeps rendered images for 30 days, so neither notices a replaced file on its own. The refresh restarts TileserverGL and empties nginx's tile cache.

## Switching back to MBTiles

Comment out the `PMTILES_*_URL` lines in `.env`, then download the MBTiles (if they aren't still there) and deploy:

```bash
./deploy.sh --4087 --download --deploy
```

## Costs

No new AWS resources are created. What changes is how the map data is read:

- **S3 requests**: TileserverGL fetches each tile it needs with one ranged `GET`, plus an occasional one for part of the file's index. A rendered 512px map image is drawn with a 128px margin on every side (so labels aren't cut at tile edges -- see [Labels Are Cut Off at Tile Edges](../troubleshooting.md#labels-are-cut-off-at-tile-edges)), so it draws on up to 9 vector tiles and up to 16 terrain tiles. Each renderer keeps the tiles it has read in memory, and neighbouring images share most of them, so the number of `GET`s for each image nginx hasn't cached is usually far below that. At the S3 Standard price in us-east-1 (USD 0.0004 per 1,000 `GET`s), a million uncached images comes to roughly USD 2 to 10.
- **Data transfer**: free between S3 and EC2 in the same region. Through a NAT gateway, every GB is also charged at the gateway's processing rate, hence the gateway endpoint in [What you need](#what-you-need).
- **Caching matters more**: nginx's tile cache (deployments 1 and 3) means each image is fetched from S3 only once per 30 days. Without nginx (deployments 2 and 4), every request reaches S3, so put a CDN or caching proxy in front, as [Deploying Without nginx](without-nginx.md) suggests.
- **Disk you can reclaim**: once S3 serving is proven, the MBTiles for that projection can be deleted from `tileserver/data/` (keep them until then, so you can switch back).

Check the actual request counts in S3's CloudWatch request metrics or your bill after a day or two of normal use.
