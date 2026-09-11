from dataclasses import dataclass


@dataclass
class SearchResult:
    source: str
    title: str
    description: str
    url: str

@dataclass
class SearchResponse:
    results: list[SearchResult]
    failed_providers: list[str]