# Music Assistant provider: OpenRadio IN

[Music Assistant](https://music-assistant.io) provider that exposes the curated
[OpenRadio-IN](https://github.com/Kedharnadh/OpenRadio-IN) Indian radio catalog.

## What it does

- Loads stations from the OpenRadio-IN `stations.json` feed (GitHub Pages, with raw GitHub fallback).
- Lets you browse by **language**, **state**, and **genre/category**, or list all stations.
- Searches station name, local names, language, state, city, and tags.
- Plays the station's selected stream URL (HLS/MP3/AAC as provided by the catalog).

The catalog is maintained in the OpenRadio-IN repo, so newly added stations become available without
updating this provider.

## Install (Music Assistant community catalog)

This provider is intended to be published as a Music Assistant community provider:

1. Publish a GitHub release (for example `v0.1.0`).
2. Submit the repository to the [Music Assistant community catalog](https://github.com/music-assistant/community-catalog).
3. In Music Assistant, enable the community catalog in Marketplace and install **OpenRadio IN**.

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

- No account or API key is required.
- Stream availability depends on the upstream station; OpenRadio-IN keeps the catalog curated.
- License: Apache-2.0.
