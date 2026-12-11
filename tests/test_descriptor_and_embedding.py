from types import SimpleNamespace
from unittest.mock import AsyncMock

from omnimcp.services.descriptor import DescriptorService, _extract_json
from omnimcp.services.embedding import EmbeddingService
from omnimcp.types import McpServerToolDescription


def test_extract_json_strips_fences_and_prose():
    raw = 'Here is the result:\n```json\n{"title": "T", "summary": "S", "utterances": ["u"]}\n```\nDone.'
    assert _extract_json(raw) == '{"title": "T", "summary": "S", "utterances": ["u"]}'


async def test_descriptor_service_fallback_and_reasoning_content():
    async with DescriptorService(
        openai_api_key=None,
        openai_model_name="test-model",
        structured_output=False,
    ) as ds:
        assert ds.effective_api_key == "not-needed"
        ds.client.chat.completions.create = AsyncMock(
            return_value=SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=None,
                            reasoning_content='{"title": "Read File", "summary": "Reads a file", "utterances": ["read x"]}',
                        )
                    )
                ]
            )
        )
        res = await ds.describe_mcp_server_tool(
            tool_name="read_file",
            tool_description="Read a file",
            tool_schema={"type": "object"},
            server_name="fs",
        )
        assert isinstance(res, McpServerToolDescription)
        assert res.title == "Read File"


async def test_embedding_service_options_and_empty_input():
    async with EmbeddingService(
        api_key=None,
        embedding_model_name="embed-model",
        dimension=4,
        send_dimensions=False,
    ) as es:
        assert es.effective_api_key == "not-needed"
        assert await es.create_embedding([]) == []

        es.client.embeddings.create = AsyncMock(
            return_value=SimpleNamespace(
                data=[SimpleNamespace(embedding=[1.0, 0.0, 0.0, 0.0])]
            )
        )
        vecs = await es.create_embedding(["hello"], input_type="query")
        assert vecs == [[1.0, 0.0, 0.0, 0.0]]
        call_kwargs = es.client.embeddings.create.call_args.kwargs
        assert "dimensions" not in call_kwargs
        assert call_kwargs["extra_body"] == {"input_type": "query"}

        blended = es.inject_base_into_corpus([1.0, 0.0], [[0.0, 1.0]], alpha=0.2)
        assert blended == [[0.2, 0.8]]
