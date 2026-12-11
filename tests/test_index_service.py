import pytest

from omnimcp.services.index import IndexService
from omnimcp.types import McpServerDescription, McpServerToolDescription


async def test_index_service_crud_search_pagination_and_delete():
    async with IndexService(
        index_name="test_idx",
        dimensions=4,
        qdrant_path=":memory:",
    ) as idx:
        srv_desc = McpServerDescription(
            title="Filesystem Server",
            summary="File operations",
            capabilities=["read", "write"],
            limitations=["local only"],
        )
        await idx.add_server("fs", srv_desc, [1.0, 0.0, 0.0, 0.0], nb_tools=2)

        for name, vec in [("read_file", [0.9, 0.1, 0.0, 0.0]), ("write_file", [0.8, 0.2, 0.0, 0.0]), ("list_dir", [0.7, 0.3, 0.0, 0.0])]:
            await idx.add_tool(
                server_name="fs",
                tool_name=name,
                tool_description=f"{name} desc",
                tool_schema={"type": "object"},
                embedding=vec,
                enhanced_tool=McpServerToolDescription(title=name, summary=name, utterances=[name]),
            )

        assert await idx.nb_servers() == 1
        assert await idx.nb_tools() == 3
        assert await idx.nb_servers(ignore_servers=["fs"]) == 0
        assert await idx.nb_tools(ignore_servers=["fs"]) == 0

        # Pagination in list_tools
        page1, offset1 = await idx.list_tools("fs", limit=2)
        assert len(page1) == 2
        assert offset1 is not None
        page2, offset2 = await idx.list_tools("fs", limit=2, offset=offset1)
        assert len(page2) == 1
        assert offset2 is None

        # Guards for limit <= 0 / top_k <= 0
        assert await idx.list_tools("fs", limit=0) == ([], None)
        assert await idx.list_servers(limit=0) == ([], None)
        assert await idx.search([1.0, 0.0, 0.0, 0.0], top_k=0) == []

        # Search filtering
        hits = await idx.search([1.0, 0.0, 0.0, 0.0], top_k=2, server_names=["fs"], scope=["tool"])
        assert len(hits) == 2
        with pytest.raises(ValueError):
            await idx.search([1.0, 0.0, 0.0, 0.0], server_names=["fs"], scope=["server"])

        # Delete even when actual tool count (3) > stored nb_tools (2)
        deleted = await idx.delete_server("fs")
        assert deleted is not None
        assert await idx.nb_servers() == 0
        assert await idx.nb_tools() == 0

        # Deleting missing server returns None
        assert await idx.delete_server("missing") is None
