# Connecting GIS Clients to RBT

RBT provides multiple ways for GIS clients (like QGIS, ArcGIS, or Global Mapper) to connect and access map data. With the unified nginx routing, all services are accessible through a single port, `8082`.

Running without nginx (see [Advanced: Deploying Without nginx](advanced/without-nginx.md))? Each service is reached directly instead, with no `/mapproxy` or `/tileservergl` prefix -- see [Direct Access](#3-direct-access-optional) below.

## Available Service Endpoints

RBT exposes the following endpoints for GIS client connections through a unified nginx proxy on port 8082 (replace `localhost:8082` with your deployment URL in production):

### 1. MapProxy Services - Best for Standard GIS Clients

- **WMS**: `http://localhost:8082/mapproxy/wms`
- **WMTS**: `http://localhost:8082/mapproxy/wmts/1.0.0/WMTSCapabilities.xml`
- Raster map images in standard OGC formats, cached by nginx when you connect through port 8082
- Compatible with virtually all GIS software

### 2. TileserverGL Services - For Modern GIS Clients

- **Web Interface**: `http://localhost:8082/tileservergl/`
- **WMTS per style**: `http://localhost:8082/tileservergl/styles/{style-id}/wmts.xml`
- **TileJSON**: `http://localhost:8082/tileservergl/styles/{style-id}.json`
- **Vector Tiles**: `http://localhost:8082/tileservergl/data/{data-id}/{z}/{x}/{y}.pbf`
- **Raster Tiles**: `http://localhost:8082/tileservergl/styles/{style-id}/{z}/{x}/{y}.png`

### 3. Direct Access (Optional)

MapProxy and TileserverGL each also publish their own port directly, bypassing nginx entirely (no `/mapproxy` or `/tileservergl` prefix, no nginx caching -- just the backend's native paths):

- **TileserverGL**: `http://localhost:8080` (port 8080)
- **MapProxy**: `http://localhost:8081/wms` or `http://localhost:8081/wmts/1.0.0/WMTSCapabilities.xml` (port 8081)

This is also what powers the nginx-free deployment described in [Advanced: Deploying Without nginx](advanced/without-nginx.md).

### 4. Hosted Example

A public RBT instance runs at `releasablebasemaptiles.io`, with the same styles and MapProxy layers as this stack. The walkthroughs below give its URLs next to the local ones, so you can try a GIS client against it before you deploy anything:

- **TileserverGL web interface**: `https://tileserver.releasablebasemaptiles.io/`
- **TileserverGL WMTS per style**: `https://tileserver.releasablebasemaptiles.io/styles/{style-id}/wmts.xml`
- **MapProxy WMTS**: `https://mapproxy.releasablebasemaptiles.io/wmts/1.0.0/WMTSCapabilities.xml`

Each service has its own host name there, so the paths carry no `/mapproxy` or `/tileservergl` prefix -- the same native paths as [Direct Access](#3-direct-access-optional).

## Connecting to MapProxy WMTS (Recommended for Performance)

### From QGIS

1. In QGIS, go to **Layer -> Add Layer -> Add WMS/WMTS Layer**
2. Click **New** to create a new connection
3. Enter the connection details:
   - **Name**: `RBT MapProxy WMTS`
   - **URL**: one of
     - Local: `http://localhost:8082/mapproxy/wmts/1.0.0/WMTSCapabilities.xml`
     - Hosted example: `https://mapproxy.releasablebasemaptiles.io/wmts/1.0.0/WMTSCapabilities.xml`
     - Production: the local URL, with `localhost:8082` replaced by your deployment URL
4. Click **OK**, then click **Connect**
5. Select the available layers and click **Add**
6. The MapProxy layers are added to your map

### From ArcGIS Pro

1. In the **Catalog** pane, right-click **Servers** and select **Add WMTS Server**
2. Enter the Server URL, one of:
   - Local: `http://localhost:8082/mapproxy/wmts/1.0.0/WMTSCapabilities.xml`
   - Hosted example: `https://mapproxy.releasablebasemaptiles.io/wmts/1.0.0/WMTSCapabilities.xml`
   - Production: the local URL, with `localhost:8082` replaced by your deployment URL
3. Click **OK** to save the connection
4. Expand the WMTS server connection and drag the desired layer to your map

## Connecting to TileserverGL WMTS (For Style Flexibility)

Each style has its own WMTS URL, built from a style ID in [Available Styles](#available-styles-in-tileservergl): `http://localhost:8082/tileservergl/styles/RBT-TOPO/wmts.xml` on this stack, or `https://tileserver.releasablebasemaptiles.io/styles/RBT-TOPO/wmts.xml` on the [hosted example](#4-hosted-example). Every TileserverGL style is EPSG:3857. The screenshot of the TileserverGL page below was taken on the hosted example; a local stack shows the same page.

### From QGIS

1. Open the TileserverGL interface:
   - Local: `http://localhost:8082/tileservergl/`
   - Hosted example: `https://tileserver.releasablebasemaptiles.io/`
   - Production: Replace with your deployment URL
2. Find the style you want and right-click the **WMTS** link in its **services** row, then select **Copy Link Address**
   - Local: `http://localhost:8082/tileservergl/styles/RBT-TOPO/wmts.xml`
   - Hosted example: `https://tileserver.releasablebasemaptiles.io/styles/RBT-TOPO/wmts.xml`

   ![TileserverGL page showing the RBT-TOPO style, with GL Style, TileJSON, WMTS and XYZ links in its services row](../images/wmts_url.png)

3. In QGIS, right-click **WMS/WMTS** in the Browser panel and select **New Connection**
4. Enter the connection details:
   - **Name**: Your chosen name (e.g., `RBT-TOPO`)
   - **URL**: The WMTS URL copied in step 2
   - **WMTS server-side tile pixel ratio**: Choose **High (192 DPI)** for better quality
5. Click **OK** to save the connection
6. Expand your new WMTS connection, right-click the layer, and select **Add Layer to Project**
7. (Optional) Improve rendering quality:
   - Right-click the layer in the Layers panel and select **Properties**
   - Go to **Symbology** tab
   - Set **Resampling** to **Bilinear** for both "Zoomed in" and "Zoomed out"
   - Click **OK**
8. You now have a WMTS basemap from TileserverGL!

### From ArcGIS Pro

1. Open the TileserverGL interface:
   - Local: `http://localhost:8082/tileservergl/`
   - Hosted example: `https://tileserver.releasablebasemaptiles.io/`
   - Production: Replace with your deployment URL
2. Find the style you want and right-click the **WMTS** link in its **services** row, then select **Copy Link Address**

   ![TileserverGL page showing the RBT-TOPO style, with GL Style, TileJSON, WMTS and XYZ links in its services row](../images/wmts_url.png)

3. Click the **Connections** dropdown in the ArcGIS Pro ribbon, select **Server**, then click **New WMTS Server**

   ![ArcGIS Pro ribbon: the Connections dropdown, with Server and then New WMTS Server selected](../images/new_wmts_server.png)

4. In the **Add WMTS Server Connection** dialog:
   - Paste the URL from Step 2 into **Server URL**
   - Click **OK**
5. In the **Catalog** pane:
   - Expand **Servers**
   - Right-click your new WMTS layer
   - Select **Add To New Map** or **Add To Current Map**
6. You now have a WMTS basemap from TileserverGL!

## Advanced TileserverGL Endpoints

Based on the [TileserverGL documentation](https://tileserver.readthedocs.io/en/latest/endpoints.html), you can also access through the unified nginx proxy:

- **List all styles**: `http://localhost:8082/tileservergl/styles.json`
- **Style details**: `http://localhost:8082/tileservergl/styles/{style-id}/style.json`
- **Available fonts**: `http://localhost:8082/tileservergl/fonts.json`
- **Static images**: `http://localhost:8082/tileservergl/styles/{style-id}/static/{lon},{lat},{zoom}/{width}x{height}.png`
- **Data inspection**: `http://localhost:8082/tileservergl/data/{data-id}/{z}/{x}/{y}.geojson`

## Choosing the Right Endpoint

- **Use MapProxy endpoints** (`/mapproxy/*`) when:
  - You need maximum compatibility with older GIS software
  - You need EPSG:3395 or EPSG:4326, or a WMS
  - You're using standard OGC protocols (WMS/WMTS)
- **Use TileserverGL endpoints** (`/tileservergl/*`) when:
  - You want vector tiles for dynamic styling
  - You need the latest style directly from the source
  - You're using modern GIS clients that support vector tiles

**Benefits of Unified Nginx Routing (Port 8082):**

- Single port for all services simplifies firewall rules
- Consistent URL structure for all endpoints
- nginx caches rendered map images for 30 days (see [Tile Caching](architecture.md#tile-caching)) and compresses text responses
- Easier to implement SSL/TLS for all services
- Simplified proxy configuration for enterprise environments

## Available Styles in TileserverGL

- **RBT-TOPO**: Topographic style
- **RBT-LIGHT**: Light basemap style
- **RBT-BROWN**: Brown/sepia basemap style
- **RBT-GRAY**: Grayscale basemap style
- **RBT-DARK**: Dark theme style
- **RBT-OVERLAY**: Overlay style for use with imagery

Visit the TileserverGL interface to see all available styles and their previews. TileserverGL renders every style in EPSG:3857; for EPSG:3395 or EPSG:4326, use MapProxy's layers below.

## Available Layers in MapProxy

MapProxy exposes each style as a WMS/WMTS layer, three times: once in EPSG:3857, once in EPSG:3395, and once in EPSG:4326. Pick whichever matches your project CRS.

| Style | EPSG:3857 (Web Mercator) | EPSG:3395 (World Mercator) | EPSG:4326 (WGS 84 / Geographic) |
| --- | --- | --- | --- |
| RBT-TOPO | `rbt_topo_3857` | `rbt_topo_3395` | `rbt_topo_4326` |
| RBT-LIGHT | `rbt_light_3857` | `rbt_light_3395` | `rbt_light_4326` |
| RBT-BROWN | `rbt_brown_3857` | `rbt_brown_3395` | `rbt_brown_4326` |
| RBT-GRAY | `rbt_gray_3857` | `rbt_gray_3395` | `rbt_gray_4326` |
| RBT-DARK | `rbt_dark_3857` | `rbt_dark_3395` | `rbt_dark_4326` |
| RBT-OVERLAY | `rbt_overlay_3857` | `rbt_overlay_3395` | `rbt_overlay_4326` |

Only the `_3857` layers read from TileserverGL directly. Each `_3395` and `_4326` layer reprojects from its `_3857` counterpart rather than asking TileserverGL to render the style a second (or third) time.

Over WMTS, each layer is offered in one TileMatrixSet -- `webmercator` for the `_3857` layers, `world_mercator` for the `_3395` ones, and `geodetic` for the `_4326` ones. Over WMS, any layer can be requested in any of the service's advertised SRS (`EPSG:3857`, `EPSG:3395`, `EPSG:4326`, `EPSG:4258`, `CRS:84`, `EPSG:900913`), with MapProxy reprojecting as needed.

`RBT-OVERLAY` is the only transparent layer -- it is meant to be drawn on top of imagery. The other five are opaque basemaps.

## Troubleshooting GIS Client Connections

1. **Connection Failed**: Ensure the services are running and healthy (`docker compose ps`), and check that your firewall allows connections on port 8082 (or 8080/8081 if bypassing nginx)
2. **No Layers Visible**: Check that you've downloaded the map data (see the main README's [Get the Map Data](../README.md#get-the-map-data)) and check Docker logs: `docker compose logs`
3. **Slow Performance**: Connect through nginx (port 8082), which caches the map images it serves. The first request for each tile is always slower, while TileserverGL renders it
4. **Style Issues**: Vector tiles require GIS client support for MapLibre styles
5. **Projection Issues**: TileserverGL serves EPSG:3857 (Web Mercator) only, so set your QGIS/ArcGIS project CRS to EPSG:3857 when connecting to it (or let the client reproject on the fly). MapProxy is the one to use if you need another projection -- see [Available Layers in MapProxy](#available-layers-in-mapproxy) above for the EPSG:3395 and EPSG:4326 layers and the full list of SRS its WMS accepts

See also the main [Troubleshooting](troubleshooting.md) guide for Docker- and deployment-level issues.
