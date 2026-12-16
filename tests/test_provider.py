"""Tests of the provider, loaded by a real server."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from aiohttp import web
from music_assistant_models.enums import MediaType, ProviderTier, StreamType

from tests import DOMAIN

if TYPE_CHECKING:
    from music_assistant.mass import MusicAssistant
    from music_assistant.models.music_provider import MusicProvider

STATIONS = [
    {
        "id": "radio_ala",
        "name": "Radio Ala 90.8 FM",
        "language": "Telugu",
        "state": "Telangana",
        "city": "Hyderabad",
        "categories": ["Indian", "Telugu"],
        "genre": ["Film", "Music"],
        "homepage": "https://radioala.example",
        "logo": "https://cdn.example/radio-ala.png",
        "streams": [
            {"url": "https://stream.example/radio-ala.m3u8", "codec": "HLS", "priority": 1},
        ],
    },
    {
        "id": "air_vividh",
        "name": "AIR Vividh Bharati",
        "language": "Hindi",
        "state": "Maharashtra",
        "categories": ["AIR"],
        "genre": ["News"],
        "streams": [{"url": "https://stream.example/vividh.mp3", "codec": "MP3", "priority": 1}],
    },
]


async def _setup_provider(mass: MusicAssistant, aiohttp_server: object) -> MusicProvider:
    async def stations_handler(_request: web.Request) -> web.Response:
        return web.json_response(STATIONS)

    app = web.Application()
    app.router.add_get("/stations.json", stations_handler)
    server = await aiohttp_server(app)  # type: ignore[operator]
    step = await mass.config.setup_provider(DOMAIN)
    assert step.result is not None
    provider = cast("MusicProvider", mass.get_provider(step.result["instance_id"]))
    assert provider.domain == DOMAIN

    # Point the loaded provider at the mock catalog and refresh its cache.
    provider_any = cast("Any", provider)
    provider_any.stations_url = str(server.make_url("/stations.json"))
    provider_any.stations_fallback_url = str(server.make_url("/missing.json"))
    provider_any._stations = {}  # noqa: SLF001
    await provider_any._refresh_stations()  # noqa: SLF001
    return provider


async def test_provider_loads(mass: MusicAssistant, aiohttp_server: object) -> None:
    """The server loads the provider from this repository as a community provider."""
    assert mass.get_provider_manifest(DOMAIN).tier == ProviderTier.COMMUNITY
    await _setup_provider(mass, aiohttp_server)


async def test_browse_search_and_stream(mass: MusicAssistant, aiohttp_server: object) -> None:
    """The provider exposes OpenRadio-IN stations and resolves a stream URL."""
    provider = await _setup_provider(mass, aiohttp_server)

    result = await provider.search("Radio Ala 90.8", [MediaType.RADIO])
    assert [radio.name for radio in result.radio] == ["Radio Ala 90.8 FM"]

    root = await provider.browse(f"{DOMAIN}://")
    assert [item.name for item in root] == ["By language", "By state", "By genre", "All stations"]

    languages = await provider.browse(f"{DOMAIN}://language")
    assert [item.name for item in languages] == ["Hindi", "Telugu"]

    telugu = await provider.browse(f"{DOMAIN}://language/Telugu")
    assert [radio.item_id for radio in telugu] == ["radio_ala"]

    details = await provider.get_stream_details("radio_ala", MediaType.RADIO)
    assert details.stream_type == StreamType.HTTP
    assert details.path == "https://stream.example/radio-ala.m3u8"
