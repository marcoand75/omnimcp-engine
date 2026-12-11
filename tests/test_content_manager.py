from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from omnimcp.services.content_manager import ContentManager


async def test_content_manager_short_and_long_utf8_text(tmp_path):
    async with ContentManager(
        storage_path=str(tmp_path),
        openai_api_key=None,
        max_tokens=10,
        describe_images=False,
    ) as cm:
        short = await cm.process_content([{"type": "text", "text": "hello"}])
        assert short == [{"type": "text", "text": "hello"}]

        long_text = "Città più veloce del mondo " * 15
        offloaded = await cm.process_content([{"type": "text", "text": long_text}])
        assert len(offloaded) == 1
        assert "[CONTENT OFFLOADED]" in offloaded[0]["text"]

        ref_id = cm.list_refs()[0]
        full = cm.get_content(ref_id)
        assert full["type"] == "text"
        assert full["text"] == long_text
        assert full["total_chunks"] > 1

        chunk0 = cm.get_content(ref_id, chunk_index=0)
        assert chunk0["chunk_index"] == 0

        with pytest.raises(IndexError):
            cm.get_content(ref_id, chunk_index=999)

        assert cm.delete_content(ref_id) is True
        assert cm.delete_content(ref_id) is False


async def test_content_manager_blocks_path_traversal(tmp_path):
    async with ContentManager(storage_path=str(tmp_path), openai_api_key=None) as cm:
        with pytest.raises(ValueError, match="Invalid content reference ID"):
            cm.get_content("../secret")
        with pytest.raises(ValueError, match="Invalid content reference ID"):
            cm.delete_content("sub/file")


async def test_content_manager_image_and_audio_offload(tmp_path):
    async with ContentManager(
        storage_path=str(tmp_path),
        openai_api_key="test",
        describe_images=True,
    ) as cm:
        cm.client.chat.completions.create = AsyncMock(
            return_value=SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=None))]
            )
        )
        img_out = await cm.process_content([{"type": "image", "data": "QUJD", "mimeType": "image/png"}])
        assert "[IMAGE OFFLOADED]" in img_out[0]["text"]
        assert "Image (description unavailable)" in img_out[0]["text"]

        audio_out = await cm.process_content([{"type": "audio", "data": "QUJD", "mimeType": "audio/wav"}])
        assert "[AUDIO OFFLOADED]" in audio_out[0]["text"]
        assert cm.clear_storage() == 2
