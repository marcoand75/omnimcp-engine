from typing import Any, Dict, List, Optional, Self

from openai import AsyncOpenAI
from openai.types.create_embedding_response import CreateEmbeddingResponse

from ..log import logger


class EmbeddingService:
    """Creates dense vector embeddings via OpenAI or OpenAI-compatible endpoints."""

    def __init__(
        self,
        api_key: Optional[str],
        embedding_model_name: str,
        dimension: int,
        base_url: Optional[str] = None,
        send_dimensions: bool = True,
    ):
        self.api_key = api_key
        self.embedding_model_name = embedding_model_name
        self.dimension = dimension
        self.base_url = base_url
        self.send_dimensions = send_dimensions
        self.client: Optional[AsyncOpenAI] = None

    @property
    def effective_api_key(self) -> str:
        """Local endpoints often ignore auth; provide a non-empty placeholder."""
        return self.api_key or "not-needed"

    async def __aenter__(self) -> Self:
        self.client = AsyncOpenAI(api_key=self.effective_api_key, base_url=self.base_url)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            logger.error(
                f"Exception in EmbeddingService context manager: {exc_value}",
                exc_info=(exc_type, exc_value, traceback),
            )
        if self.client is not None:
            await self.client.close()

    async def create_embedding(self, texts: list[str], input_type: Optional[str] = None) -> List[List[float]]:
        if not texts:
            return []

        kwargs: Dict[str, Any] = {
            "input": texts,
            "model": self.embedding_model_name,
        }
        # Some OpenAI-compatible servers (e.g. NVIDIA nemotron) require an explicit
        # input_type and/or reject the `dimensions` parameter.
        if self.send_dimensions:
            kwargs["dimensions"] = self.dimension
        if input_type:
            kwargs["extra_body"] = {"input_type": input_type}

        response: CreateEmbeddingResponse = await self.client.embeddings.create(**kwargs)
        return [item.embedding for item in response.data]

    def inject_base_into_corpus(
        self,
        base_embedding: List[float],
        corpus_embeddings: List[List[float]],
        alpha: float = 0.1,
    ) -> List[List[float]]:
        beta = 1.0 - alpha
        injected_corpus = []

        for corpus_vec in corpus_embeddings:
            injected = [
                alpha * base_embedding[i] + beta * corpus_vec[i]
                for i in range(len(base_embedding))
            ]
            injected_corpus.append(injected)

        return injected_corpus
