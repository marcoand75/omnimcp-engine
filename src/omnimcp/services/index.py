from typing import Any, Dict, List, Optional, Tuple
from uuid import NAMESPACE_DNS, uuid5

from qdrant_client import AsyncQdrantClient, models

from ..log import logger
from ..types import McpServerDescription, McpServerToolDescription


class IndexService:
    """
    Vector index service with support for multiple Qdrant connection modes:

    1. Local file storage: IndexService(index_name, dimensions, qdrant_path="/path/to/data")
    2. In-memory storage: IndexService(index_name, dimensions, qdrant_path=":memory:")
    3. Remote server (Docker/Cloud): IndexService(index_name, dimensions, qdrant_url="http://...", qdrant_api_key="...")
    """

    def __init__(
        self,
        index_name: str,
        dimensions: int,
        qdrant_path: Optional[str] = None,
        qdrant_url: Optional[str] = None,
        qdrant_api_key: Optional[str] = None,
    ):
        self.index_name = index_name
        self.dimensions = dimensions
        self.qdrant_path = qdrant_path
        self.qdrant_url = qdrant_url
        self.qdrant_api_key = qdrant_api_key
        self.client: Optional[AsyncQdrantClient] = None

    async def __aenter__(self):
        if self.qdrant_url:
            logger.info(f"Connecting to remote Qdrant server: {self.qdrant_url}")
            self.client = AsyncQdrantClient(
                url=self.qdrant_url,
                api_key=self.qdrant_api_key,
            )
        elif self.qdrant_path == ":memory:":
            logger.info("Using in-memory Qdrant storage")
            self.client = AsyncQdrantClient(location=":memory:")
        else:
            logger.info(f"Using local Qdrant storage: {self.qdrant_path}")
            self.client = AsyncQdrantClient(path=self.qdrant_path)

        if not await self.client.collection_exists(collection_name=self.index_name):
            await self.client.create_collection(
                collection_name=self.index_name,
                vectors_config=models.VectorParams(
                    size=self.dimensions,
                    distance=models.Distance.COSINE,
                ),
            )
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            logger.error(
                f"Exception in IndexService context manager: {exc_value}",
                exc_info=(exc_type, exc_value, traceback),
            )
        if self.client is not None:
            await self.client.close()

    async def add_server(
        self,
        server_name: str,
        mcp_server_description: McpServerDescription,
        embedding: List[float],
        nb_tools: int,
    ):
        await self.client.upsert(
            collection_name=self.index_name,
            points=[
                models.PointStruct(
                    id=str(uuid5(namespace=NAMESPACE_DNS, name=server_name)),
                    vector=embedding,
                    payload={
                        "type": "server",
                        "server_name": server_name,
                        "title": mcp_server_description.title,
                        "summary": mcp_server_description.summary,
                        "capabilities": mcp_server_description.capabilities,
                        "limitations": mcp_server_description.limitations,
                        "nb_tools": nb_tools,
                    },
                )
            ],
        )

    async def add_tool(
        self,
        server_name: str,
        tool_name: str,
        tool_description: Optional[str],
        tool_schema: Dict[str, Any],
        embedding: List[float],
        enhanced_tool: McpServerToolDescription,
    ):
        tool_id = f"{server_name}::{tool_name}"
        await self.client.upsert(
            collection_name=self.index_name,
            points=[
                models.PointStruct(
                    id=str(uuid5(namespace=NAMESPACE_DNS, name=tool_id)),
                    vector=embedding,
                    payload={
                        "type": "tool",
                        "server_name": server_name,
                        "title": enhanced_tool.title,
                        "summary": enhanced_tool.summary,
                        "utterances": enhanced_tool.utterances,
                        "tool_name": tool_name,
                        "tool_description": tool_description,
                        "tool_schema": tool_schema,
                    },
                )
            ],
        )

    async def get_server(self, server_name: str) -> Optional[Dict[str, Any]]:
        server_id = str(uuid5(namespace=NAMESPACE_DNS, name=server_name))
        result = await self.client.retrieve(
            collection_name=self.index_name,
            ids=[server_id],
            with_payload=True,
            with_vectors=False,
        )
        if not result:
            return None
        return result[0].payload

    async def get_tool(self, server_name: str, tool_name: str) -> Optional[Dict[str, Any]]:
        tool_id = str(uuid5(namespace=NAMESPACE_DNS, name=f"{server_name}::{tool_name}"))
        result = await self.client.retrieve(
            collection_name=self.index_name,
            ids=[tool_id],
            with_payload=True,
            with_vectors=False,
        )
        if not result:
            return None
        return result[0].payload

    async def delete_server(self, server_name: str) -> Optional[Dict[str, Any]]:
        server_id = str(uuid5(namespace=NAMESPACE_DNS, name=server_name))
        server_data = await self.get_server(server_name)
        if server_data is None:
            return None

        point_ids: List[Any] = [server_id]
        scroll_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="server_name",
                    match=models.MatchValue(value=server_name),
                ),
                models.FieldCondition(
                    key="type",
                    match=models.MatchValue(value="tool"),
                ),
            ]
        )

        next_offset = None
        while True:
            records, next_offset = await self.client.scroll(
                collection_name=self.index_name,
                scroll_filter=scroll_filter,
                with_payload=False,
                with_vectors=False,
                limit=100,
                offset=next_offset,
            )
            point_ids.extend(point.id for point in records)
            if next_offset is None:
                break

        await self.client.delete(
            collection_name=self.index_name,
            points_selector=models.PointIdsList(points=point_ids),
        )
        return server_data

    async def search(
        self,
        embedding: List[float],
        top_k: int = 5,
        server_names: Optional[List[str]] = None,
        scope: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        if top_k <= 0:
            return []

        query_filter = []
        if server_names and scope is not None and "server" in scope:
            raise ValueError("Cannot filter by server_name when searching for servers.")

        if server_names:
            query_filter.append(
                models.FieldCondition(
                    key="server_name",
                    match=models.MatchAny(any=server_names),
                )
            )
        if scope:
            query_filter.append(
                models.FieldCondition(
                    key="type",
                    match=models.MatchAny(any=scope),
                )
            )

        compiled_filter = models.Filter(must=query_filter) if query_filter else None

        records = await self.client.query_points(
            collection_name=self.index_name,
            query=embedding,
            query_filter=compiled_filter,
            limit=top_k,
        )

        return [
            {
                "id": point.id,
                "score": point.score,
                "payload": point.payload,
            }
            for point in records.points
        ]

    async def list_servers(
        self,
        limit: int = 100,
        offset: Optional[str] = None,
        ignore_servers: Optional[List[str]] = None,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        if limit <= 0:
            return [], None

        scroll_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="type",
                    match=models.MatchValue(value="server"),
                )
            ]
        )
        if ignore_servers:
            scroll_filter.must_not = [
                models.FieldCondition(
                    key="server_name",
                    match=models.MatchAny(any=ignore_servers),
                )
            ]

        records, next_point_id = await self.client.scroll(
            collection_name=self.index_name,
            scroll_filter=scroll_filter,
            with_payload=True,
            with_vectors=False,
            limit=limit,
            offset=offset,
        )
        return [point.payload for point in records], next_point_id

    async def list_tools(
        self,
        server_name: str,
        limit: int = 20,
        offset: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        if limit <= 0:
            return [], None

        records, next_point_id = await self.client.scroll(
            collection_name=self.index_name,
            scroll_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="type",
                        match=models.MatchValue(value="tool"),
                    ),
                    models.FieldCondition(
                        key="server_name",
                        match=models.MatchValue(value=server_name),
                    ),
                ]
            ),
            with_payload=True,
            with_vectors=False,
            limit=limit,
            offset=offset,
        )
        return [point.payload for point in records], next_point_id

    async def _count_by_type(
        self,
        item_type: str,
        ignore_servers: Optional[List[str]] = None,
    ) -> int:
        count_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="type",
                    match=models.MatchValue(value=item_type),
                )
            ]
        )
        if ignore_servers:
            count_filter.must_not = [
                models.FieldCondition(
                    key="server_name",
                    match=models.MatchAny(any=ignore_servers),
                )
            ]

        count_result = await self.client.count(
            collection_name=self.index_name,
            count_filter=count_filter,
        )
        return count_result.count

    async def nb_servers(self, ignore_servers: Optional[List[str]] = None) -> int:
        return await self._count_by_type("server", ignore_servers=ignore_servers)

    async def nb_tools(self, ignore_servers: Optional[List[str]] = None) -> int:
        return await self._count_by_type("tool", ignore_servers=ignore_servers)
