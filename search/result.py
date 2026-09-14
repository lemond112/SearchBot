from dataclasses import dataclass


@dataclass
class SearchResult:
    source: str
    title: str
    description: str
    url: str
