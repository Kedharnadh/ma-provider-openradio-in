# Music Assistant provider: OpenRadio IN

[Music Assistant](https://music-assistant.io) music provider for the curated
[OpenRadio-IN](https://github.com/Kedharnadh/OpenRadio-IN) Indian radio catalog.

- **Domain:** `openradio_in`
- **Type:** Music provider (Radio)
- **Catalog source:** OpenRadio-IN `stations.json` (GitHub Pages, with raw GitHub fallback)
- **Repository:** https://github.com/Kedharnadh/ma-provider-openradio-in
- **Latest release:** [`v0.1.0`](https://github.com/Kedharnadh/ma-provider-openradio-in/releases/tag/v0.1.0)

## What it does

- Loads stations from the OpenRadio-IN catalog feed.
- Browse by **language**, **state**, **genre/category**, or **all stations**.
- Search by station name, local names (Telugu/Hindi), language, state, city, and tags.
- Plays the station's selected stream URL (HLS/MP3/AAC as provided by the catalog).
- No account or API key required.

The catalog is maintained in the [OpenRadio-IN](https://github.com/Kedharnadh/OpenRadio-IN) repository,
so newly added or updated stations become available without updating this provider.

## Install (Music Assistant community catalog)

1. Publish a GitHub release (current: [`v0.1.0`](https://github.com/Kedharnadh/ma-provider-openradio-in/releases/tag/v0.1.0)).
2. Submit the repository to the [Music Assistant community catalog](https://github.com/music-assistant/community-catalog/issues/new?template=submit-provider.yml).
3. In Music Assistant, enable the community catalog in Marketplace and install **OpenRadio IN**.

Catalog submission values:

- **Domain:** `openradio_in`
- **Repository:** `https://github.com/Kedharnadh/ma-provider-openradio-in`
- **Release tag:** `v0.1.0`

## Development

This repo follows the [Music Assistant community provider template](https://github.com/music-assistant/community-provider-template).

```sh
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

To run locally against a Music Assistant dev server (Linux/macOS with ffmpeg):

```sh
scripts/run.sh
```

Then open `http://localhost:8095`, add **OpenRadio IN** under Settings > Music sources, and browse
radio stations.

## Notes

- Stream availability depends on the upstream station; OpenRadio-IN keeps the catalog curated.
- Source catalog: https://kedharnadh.github.io/OpenRadio-IN/data/stations.json
- Fallback catalog: https://raw.githubusercontent.com/Kedharnadh/OpenRadio-IN/main/database/stations.json
- License: Apache-2.0
