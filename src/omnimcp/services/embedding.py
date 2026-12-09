from openai import AsyncOpenAI
from openai.types.create_embedding_response import CreateEmbeddingResponse
from openai.types.embedding import Embedding

from typing import List, Optional, Self
from ..log import logger

class EmbeddingService:
    def __init__(self, api_key: Optional[str], embedding_model_name: str, dimension: int, base_url: Optional[str] = None, send_dimensions: bool = True):
        self.api_key = api_key
        self.embedding_model_name = embedding_model_name
        self.dimension = dimension
        self.base_url = base_url
        self.send_dimensions = send_dimensions

    @property
    def effective_api_key(self) -> str:
        """Endpoint locali spesso ignorano l'autenticazione: forniamo un placeholder."""
        return self.api_key or "not-needed"

    async def __aenter__(self) -> Self:
        self.client = AsyncOpenAI(api_key=self.effective_api_key, base_url=self.base_url)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            logger.error(f"Exception in EmbeddingService context manager: {exc_value}")
            logger.exception(traceback)

    async def create_embedding(self, texts: list[str], input_type: Optional[str] = None) -> List[List[float]]:
        # must use tiktoken to estimate token per input... max token per input <= 8192
        # total input tokens per request <= 300_000 tokens
        # a future implementation must handle chunking of inputs that exceed these limits
        # and batching of requests to stay within rate limits
        kwargs = {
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
        embeddings = [item.embedding for item in response.data]
        return embeddings

    def inject_base_into_corpus(self, base_embedding: List[float], corpus_embeddings: List[List[float]], alpha: float = 0.1) -> List[List[float]]:
        beta = 1.0 - alpha
        injected_corpus = []

        for corpus_vec in corpus_embeddings:
            # alpha * base + beta * corpus
            injected = [
                alpha * base_embedding[i] + beta * corpus_vec[i]
                for i in range(len(base_embedding))
            ]
            injected_corpus.append(injected)

        return injected_corpus