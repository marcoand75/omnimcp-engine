import json
from typing import Any, Dict, List, Optional, Self, Type, TypeVar

from openai import AsyncOpenAI
from openai.types.chat import ParsedChatCompletion
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from ..log import logger
from ..types import McpServerDescription, McpServerToolDescription

T = TypeVar("T", bound=BaseModel)


def _extract_json(text: str) -> str:
    """Best-effort extraction of a JSON object from model output (strips code fences/prose)."""
    text = (text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    return text


class DescriptorService:
    """Generates semantic descriptions and query expansions via OpenAI-compatible chat models."""

    def __init__(
        self,
        openai_api_key: Optional[str],
        openai_model_name: str,
        base_url: Optional[str] = None,
        structured_output: bool = True,
        request_timeout: float = 30.0,
        max_retries: int = 1,
    ):
        self.api_key = openai_api_key
        self.openai_model_name = openai_model_name
        self.base_url = base_url
        self.structured_output = structured_output
        self.request_timeout = request_timeout
        self.max_retries = max_retries
        self._json_object_supported: Optional[bool] = None
        self.client: Optional[AsyncOpenAI] = None

    @property
    def effective_api_key(self) -> str:
        return self.api_key or "not-needed"

    async def __aenter__(self) -> Self:
        self.client = AsyncOpenAI(
            api_key=self.effective_api_key,
            base_url=self.base_url,
            timeout=self.request_timeout,
            max_retries=self.max_retries,
        )
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        if exc_type is not None:
            logger.error(
                f"Exception in DescriptorService context manager: {exc_value}",
                exc_info=(exc_type, exc_value, traceback),
            )
        if self.client is not None:
            await self.client.close()

    @staticmethod
    def _message_text(message) -> str:
        """Return usable text from a chat message, handling reasoning models with empty content."""
        content = getattr(message, "content", None)
        if content:
            return content
        reasoning = getattr(message, "reasoning_content", None)
        if reasoning:
            return reasoning
        return ""

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
        reraise=True,
    )
    async def _structured_completion(
        self,
        response_model: Type[T],
        messages: List[Dict[str, Any]],
        max_tokens: int,
    ) -> T:
        # 1) Native structured output (OpenAI and compatible servers that support json_schema)
        if self.structured_output:
            try:
                resp: ParsedChatCompletion = await self.client.beta.chat.completions.parse(
                    messages=messages,
                    model=self.openai_model_name,
                    max_tokens=max_tokens,
                    response_format=response_model,
                )
                parsed = resp.choices[0].message.parsed
                if isinstance(parsed, response_model):
                    return parsed
                logger.warning("Structured output returned an unexpected type; falling back to JSON mode.")
            except Exception as e:
                logger.warning(f"Structured output unavailable ({type(e).__name__}: {e}); falling back to JSON mode.")

        # 2) Fallback: ask for JSON explicitly, then validate with the pydantic model
        schema_hint = json.dumps(response_model.model_json_schema(), indent=2)
        fallback_messages = list(messages) + [{
            "role": "system",
            "content": (
                "Respond ONLY with a single JSON object that validates against this JSON schema. "
                "Do not include explanations, markdown or code fences.\n"
                f"Schema:\n{schema_hint}"
            ),
        }]

        last_err: Optional[Exception] = None
        modes = (False,) if self._json_object_supported is False else (True, False)
        for use_json_object in modes:
            try:
                kwargs: Dict[str, Any] = dict(
                    messages=fallback_messages,
                    model=self.openai_model_name,
                    max_tokens=max_tokens,
                )
                if use_json_object:
                    kwargs["response_format"] = {"type": "json_object"}
                resp = await self.client.chat.completions.create(**kwargs)
                if use_json_object and self._json_object_supported is None:
                    self._json_object_supported = True
                text = self._message_text(resp.choices[0].message)
                data = json.loads(_extract_json(text))
                return response_model.model_validate(data)
            except Exception as e:
                if use_json_object and ("response_format" in str(e).lower() or "json_object" in str(e).lower()):
                    self._json_object_supported = False
                last_err = e
                continue

        raise RuntimeError(f"Unable to obtain a structured completion: {last_err}")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
        reraise=True,
    )
    async def enhance_query_with_llm(self, query: str) -> str:
        prompt = f"""You are a query enhancement system for semantic tool search.
        Each tool is a function with specific input and output types, a defined process, and a clear purpose.
        Transform this user query into a detailed technical description that will match tool documentation better.
        Example of tools: web_search, file reader, audio processing etc...
        Our index contains several tools(thousands) with various capabilities.

        User Query: "{query}"

        Instructions:
        1. Identify the implicit conversion or transformation needed
        2. Make explicit: input type, output type, process, and purpose
        3. Add relevant technical terms and synonyms
        4. Expand to 60-100 words
        5. DO NOT mention specific tools or brands
        6. Focus on capabilities and processes

        Enhanced Query (single paragraph, no explanations):"""
        completion_response = await self.client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=self.openai_model_name,
            max_tokens=512,
        )
        return self._message_text(completion_response.choices[0].message).strip()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
        reraise=True,
    )
    async def describe_mcp_server_tool(
        self,
        tool_name: str,
        tool_description: str,
        tool_schema: Dict[str, Any],
        server_name: str,
    ) -> McpServerToolDescription:
        system_prompt = """
        Generate a comprehensive tool description for semantic search and retrieval with:
        - title: Clear, specific technical title
        - summary: detailed paragraph summarizing the tool's purpose and functionality
        - utterances: 5-7 example commands or queries that would invoke this tool
        Be specific, clear, and include relevant keywords for search matching."""
        user_prompt = f"""Server: {server_name}
        Tool Name: {tool_name}
        Description: {tool_description}
        Schema: {json.dumps(tool_schema, indent=2)}
        Generate the enhanced description.
        """
        return await self._structured_completion(
            McpServerToolDescription,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=1024,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
        reraise=True,
    )
    async def describe_mcp_server(
        self,
        server_name: str,
        enhanced_tools: List[McpServerToolDescription],
    ) -> McpServerDescription:
        system_prompt = """
        Generate a concise MCP server description with:
        - title: Clear, specific sentence that describes the server
        - summary: detailed paragraph summarizing the server's purpose and functionality
        - capabilities: List of key features. do not exceed 10 items
        - limitations: 3-5 notable constraints
        Be accurate and direct.
        """
        user_content = [
            {
                "type": "text",
                "text": f"Generate a comprehensive description of the server {server_name} based on the following information.",
            },
            *[{"type": "text", "text": item.model_dump_json(indent=2)} for item in enhanced_tools],
        ]
        return await self._structured_completion(
            McpServerDescription,
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            max_tokens=2048,
        )
