"""
OpenRadio-IN music provider for Music Assistant.

Exposes the curated OpenRadio-IN Indian radio catalog as a Music Assistant
radio source. Stations are loaded from the OpenRadio-IN stations.json feed and
can be browsed by language, state, and genre.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from aiohttp import ClientError, ClientTimeout
from music_assistant.controllers.cache import use_cache
from music_assistant.models.music_provider import MusicProvider
from music_assistant_models.enums import (
    ContentType,
    ImageType,
    LinkType,
    MediaType,
    ProviderFeature,
    StreamType,
)
from music_assistant_models.errors import MediaNotFoundError, ProviderUnavailableError
from music_assistant_models.media_items import (
    AudioFormat,
    BrowseFolder,
    MediaItemImage,
    MediaItemLink,
    ProviderMapping,
    Radio,
    SearchResults,
    UniqueList,
)
from music_assistant_models.streamdetails import StreamDetails

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Sequence

    from music_assistant.mass import MusicAssistant
    from music_assistant.models import ProviderInstanceType
    from music_assistant_models.config_entries import ProviderConfig
    from music_assistant_models.media_items import MediaItemType
    from music_assistant_models.provider import ProviderManifest

SUPPORTED_FEATURES = {
    ProviderFeature.BROWSE,
    ProviderFeature.SEARCH,
    ProviderFeature.LIBRARY_RADIOS,
}

STATIONS_URL: Final = "https://kedharnadh.github.io/OpenRadio-IN/data/stations.json"
STATIONS_URL_FALLBACK: Final = (
    "https://raw.githubusercontent.com/Kedharnadh/OpenRadio-IN/main/database/stations.json"
)
REQUEST_TIMEOUT: Final = 20


async def setup(
    mass: MusicAssistant, manifest: ProviderManifest, config: ProviderConfig
) -> ProviderInstanceType:
    """Initialize provider(instance) with given configuration."""
    return OpenRadioINProvider(mass, manifest, config, SUPPORTED_FEATURES)


class OpenRadioINProvider(MusicProvider):
    """OpenRadio-IN radio provider."""

    _stations: dict[str, dict[str, Any]]
    stations_url: str = STATIONS_URL
    stations_fallback_url: str = STATIONS_URL_FALLBACK

    async def handle_async_init(self) -> None:
        """Handle async initialization of the provider."""
        self._stations = {}
        try:
            await self._refresh_stations()
        except ProviderUnavailableError as err:
            # Keep the provider loadable; browse/search will retry.
            self.logger.warning("%s", err)

    @property
    def is_streaming_provider(self) -> bool:
        """This provider's catalog is the curated OpenRadio-IN feed."""
        return True

    async def _refresh_stations(self) -> list[dict[str, Any]]:
        """Fetch and cache the station catalog."""
        last_error: Exception | None = None
        for url in (self.stations_url, self.stations_fallback_url):
            try:
                async with self.mass.http_session.get(
                    url, timeout=ClientTimeout(total=REQUEST_TIMEOUT)
                ) as response:
                    response.raise_for_status()
                    payload = await response.json(content_type=None)
            except (ClientError, TimeoutError, ValueError) as err:
                last_error = err
                self.logger.warning("Failed to fetch OpenRadio-IN stations from %s: %s", url, err)
                continue
            stations = payload if isinstance(payload, list) else payload.get("stations", [])
            if not isinstance(stations, list):
                continue
            parsed: dict[str, dict[str, Any]] = {}
            for station in stations:
                if not isinstance(station, dict):
                    continue
                station_id = str(station.get("id") or "").strip()
                if not station_id:
                    continue
                parsed[station_id] = station
            if parsed:
                self._stations = parsed
                self.logger.info("Loaded %s OpenRadio-IN stations", len(parsed))
                return list(parsed.values())
        if self._stations:
            return list(self._stations.values())
        raise ProviderUnavailableError(f"Could not load OpenRadio-IN stations: {last_error}")

    async def _stations_list(self) -> list[dict[str, Any]]:
        """Return stations, refreshing when the cache is empty."""
        if self._stations:
            return list(self._stations.values())
        return await self._refresh_stations()

    @use_cache(3600 * 6)
    async def search(
        self, search_query: str, media_types: list[MediaType], limit: int = 10
    ) -> SearchResults:
        """Perform search on OpenRadio-IN stations."""
        result = SearchResults()
        if MediaType.RADIO not in media_types:
            return result
        query = search_query.casefold().strip()
        if not query:
            return result
        matches: list[Radio] = []
        for station in await self._stations_list():
            haystack = " ".join(
                [
                    str(station.get("name") or ""),
                    str(station.get("name_te") or ""),
                    str(station.get("name_hi") or ""),
                    str(station.get("language") or ""),
                    str(station.get("state") or ""),
                    str(station.get("city") or ""),
                    " ".join(station.get("categories") or []),
                    " ".join(station.get("genre") or []),
                ]
            ).casefold()
            if query in haystack:
                matches.append(self._parse_radio(station))
                if len(matches) >= limit:
                    break
        result.radio = matches
        return result

    async def browse(self, path: str) -> Sequence[MediaItemType | BrowseFolder]:
        """Browse OpenRadio-IN stations."""
        path_parts = [] if "://" not in path else path.split("://")[1].split("/")
        subpath = path_parts[0] if path_parts else ""
        subsubpath = path_parts[1] if len(path_parts) > 1 else ""

        if not subpath:
            return self._root_folders(path)

        stations = await self._stations_list()
        if subpath == "all":
            return [self._parse_radio(station) for station in self._sorted_stations(stations)]
        if subpath == "language":
            return self._browse_language(path, stations, subsubpath)
        if subpath == "state":
            return self._browse_state(path, stations, subsubpath)
        if subpath == "genre":
            return self._browse_genre(path, stations, subsubpath)
        return []

    def _root_folders(self, path: str) -> list[BrowseFolder]:
        """Return top-level browse folders."""
        return [
            BrowseFolder(
                item_id="language",
                provider=self.domain,
                path=path + "language",
                name="By language",
                translation_key="by_language",
            ),
            BrowseFolder(
                item_id="state",
                provider=self.domain,
                path=path + "state",
                name="By state",
                translation_key="by_state",
            ),
            BrowseFolder(
                item_id="genre",
                provider=self.domain,
                path=path + "genre",
                name="By genre",
                translation_key="by_genre",
            ),
            BrowseFolder(
                item_id="all",
                provider=self.domain,
                path=path + "all",
                name="All stations",
                translation_key="all_stations",
            ),
        ]

    def _browse_language(
        self, path: str, stations: list[dict[str, Any]], value: str
    ) -> Sequence[MediaItemType | BrowseFolder]:
        """Browse stations by any of the languages they broadcast in."""
        if value:
            return [
                self._parse_radio(station)
                for station in self._sorted_stations(stations)
                if self._has_value(station.get("language"), value)
            ]
        return self._folders(path, self._values(stations, "language"))

    def _browse_state(
        self, path: str, stations: list[dict[str, Any]], value: str
    ) -> Sequence[MediaItemType | BrowseFolder]:
        """Browse stations by state."""
        if value:
            return [
                self._parse_radio(station)
                for station in self._sorted_stations(stations)
                if self._has_value(station.get("state"), value)
            ]
        return self._folders(path, self._values(stations, "state"))

    def _browse_genre(
        self, path: str, stations: list[dict[str, Any]], value: str
    ) -> Sequence[MediaItemType | BrowseFolder]:
        """Browse stations by genre/category."""
        if value:
            wanted = self._norm(value)
            return [
                self._parse_radio(station)
                for station in self._sorted_stations(stations)
                if wanted
                in {
                    self._norm(item)
                    for item in [*(station.get("categories") or []), *(station.get("genre") or [])]
                }
            ]
        return self._folders(path, self._list_values(stations, ("categories", "genre")))

    async def get_library_radios(self) -> AsyncGenerator[Radio]:
        """Return the full OpenRadio-IN catalog as radio items."""
        stations = await self._stations_list()
        for station in self._sorted_stations(stations):
            yield self._parse_radio(station)

    @use_cache(3600 * 24)
    async def get_radio(self, prov_radio_id: str) -> Radio:
        """Get radio station details."""
        station = (await self._stations_map()).get(prov_radio_id)
        if station is None:
            # refresh once in case the catalog changed
            await self._refresh_stations()
            station = self._stations.get(prov_radio_id)
        if station is None:
            raise MediaNotFoundError(f"Station {prov_radio_id} not found")
        return self._parse_radio(station)

    async def get_stream_details(self, item_id: str, media_type: MediaType) -> StreamDetails:
        """Get streamdetails for a radio station."""
        station = (await self._stations_map()).get(item_id)
        if station is None:
            await self._refresh_stations()
            station = self._stations.get(item_id)
        if station is None:
            raise MediaNotFoundError(f"Station {item_id} not found")
        stream = self._select_stream(station)
        if stream is None:
            raise MediaNotFoundError(f"Station {item_id} has no stream URL")
        url = str(stream.get("url") or "").strip()
        codec = str(stream.get("codec") or "").strip()
        return StreamDetails(
            provider=self.domain,
            item_id=item_id,
            audio_format=AudioFormat(content_type=self._content_type(codec, url)),
            media_type=MediaType.RADIO,
            stream_type=StreamType.HTTP,
            path=url,
            can_seek=False,
            allow_seek=False,
        )

    async def _stations_map(self) -> dict[str, dict[str, Any]]:
        """Return stations keyed by id."""
        if not self._stations:
            await self._refresh_stations()
        return self._stations

    def _parse_radio(self, station: dict[str, Any]) -> Radio:
        """Convert an OpenRadio-IN station record to a Music Assistant Radio item."""
        station_id = str(station["id"])
        name = str(station.get("name") or station_id)
        radio = Radio(
            item_id=station_id,
            provider=self.domain,
            name=name,
            provider_mappings={
                ProviderMapping(
                    item_id=station_id,
                    provider_domain=self.domain,
                    provider_instance=self.instance_id,
                )
            },
        )
        logo = str(station.get("logo") or "").strip()
        if logo:
            radio.metadata.images = UniqueList(
                [
                    MediaItemImage(
                        type=ImageType.THUMB,
                        path=logo,
                        provider=self.instance_id,
                        remotely_accessible=True,
                    )
                ]
            )
        homepage = str(station.get("homepage") or "").strip()
        if homepage:
            radio.metadata.links = {MediaItemLink(type=LinkType.WEBSITE, url=homepage)}
        languages = self._split_values(station.get("language"))
        if languages:
            radio.metadata.languages = UniqueList(languages)
        # Keep a useful description for UIs that show it.
        details = [
            str(station.get("language") or "").strip(),
            str(station.get("state") or "").strip(),
        ]
        details = [detail for detail in details if detail]
        if details:
            radio.metadata.description = " • ".join(details)
        return radio

    def _select_stream(self, station: dict[str, Any]) -> dict[str, Any] | None:
        """Pick the best stream URL for playback."""
        streams = station.get("streams") or []
        valid: list[dict[str, Any]] = []
        for stream in streams:
            if not isinstance(stream, dict):
                continue
            url = str(stream.get("url") or "").strip()
            if not url:
                continue
            valid.append(stream)
        if not valid:
            return None
        return min(valid, key=lambda stream: int(stream.get("priority") or 999))

    @staticmethod
    def _content_type(codec: str, url: str) -> ContentType:
        """Map an OpenRadio-IN codec label to a Music Assistant content type."""
        value = codec.casefold().strip()
        url_value = url.casefold()
        if value in {"mp3", "mpeg"} or url_value.endswith(".mp3"):
            return ContentType.MP3
        if value in {"aac", "aac+", "aacp", "he-aac"}:
            return ContentType.AAC
        if value in {"ogg", "vorbis"}:
            return ContentType.OGG
        if value == "flac":
            return ContentType.FLAC
        if value in {"hls", "m3u8"} or ".m3u8" in url_value:
            # Let the server/ffmpeg detect the actual container/codec.
            return ContentType.UNKNOWN
        return ContentType.try_parse(codec) if codec else ContentType.UNKNOWN

    @staticmethod
    def _sorted_stations(stations: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Sort stations by name for stable browse results."""
        return sorted(stations, key=lambda station: str(station.get("name") or "").casefold())

    @staticmethod
    def _norm(value: Any) -> str:
        """Normalize a value for case-insensitive matching."""
        return str(value or "").strip().casefold()

    @classmethod
    def _split_values(cls, value: Any) -> list[str]:
        """Split a comma-separated catalog field into distinct non-empty values."""
        parts = [part.strip() for part in str(value or "").split(",")]
        return list(dict.fromkeys(part for part in parts if part))

    @classmethod
    def _has_value(cls, value: Any, other: str) -> bool:
        """Check whether a possibly comma-separated field contains a value."""
        wanted = cls._norm(other)
        return any(cls._norm(part) == wanted for part in cls._split_values(value))

    @classmethod
    def _values(cls, stations: list[dict[str, Any]], key: str) -> list[str]:
        """Collect unique non-empty values for a key, splitting comma-separated fields."""
        values: dict[str, str] = {}
        for station in stations:
            for part in cls._split_values(station.get(key)):
                values.setdefault(part.casefold(), part)
        return sorted(values.values(), key=str.casefold)

    @classmethod
    def _list_values(cls, stations: list[dict[str, Any]], keys: tuple[str, ...]) -> list[str]:
        """Collect unique values from list-valued station fields."""
        values: set[str] = set()
        for station in stations:
            for key in keys:
                for value in station.get(key) or []:
                    text = str(value or "").strip()
                    if text:
                        values.add(text)
        return sorted(values, key=str.casefold)

    def _folders(self, base_path: str, names: list[str]) -> list[BrowseFolder]:
        """Build browse folders from names."""
        return [
            BrowseFolder(
                item_id=name,
                provider=self.domain,
                path=f"{base_path}/{name}",
                name=name,
            )
            for name in names
        ]
