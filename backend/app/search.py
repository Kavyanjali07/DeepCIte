"""Web search through Tavily."""

import httpx


class SearchError(Exception):
    pass


class Search:
    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.client = httpx.AsyncClient(
            base_url="https://api.tavily.com",
            headers={"Authorization": f"Bearer {api_key}"},
            transport=transport,
            timeout=15,
        )

    async def aclose(self) -> None:
        await self.client.aclose()

    async def find(self, query: str) -> list[dict[str, str]]:
        try:
            response = await self.client.post("/search", json={"query": query[:380], "max_results": 5})
            response.raise_for_status()
            rows = response.json()["results"]
            return [
                {
                    "url": str(r["url"]),
                    "title": str(r.get("title") or r["url"]),
                    "snippet": str(r.get("content") or ""),
                }
                for r in rows
            ]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise SearchError(type(exc).__name__) from exc
