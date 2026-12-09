import json
import logging
from typing import TypeVar

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from openai import AsyncOpenAI
from pydantic import BaseModel

from app import config

logger = logging.getLogger(__name__)

OutputT = TypeVar("OutputT", bound=BaseModel)


async def generate_with_mcp(prompt: str, model: str, output_type: type[OutputT]) -> OutputT:
    """Run the OpenAI tool-calling loop with MCP tools.

    The final answer must match `output_type` (a Pydantic model): OpenAI
    "structured outputs" guarantee JSON in that shape, and the SDK parses it.
    """

    client = AsyncOpenAI()

    logger.info("Connecting to MCP server: %s", config.MCP_SERVER_URL)

    try:
        async with streamable_http_client(config.MCP_SERVER_URL) as (
            read_stream,
            write_stream,
            get_session_id,
        ):
            logger.info("MCP HTTP connection established")

            async with ClientSession(read_stream, write_stream) as session:

                await session.initialize()
                logger.info("MCP session initialized")

                # Discover MCP tools
                tool_result = await session.list_tools()

                logger.info(
                    "Available MCP tools: %s",
                    [tool.name for tool in tool_result.tools],
                )

                openai_tools = []

                for tool in tool_result.tools:
                    schema = tool.model_dump(by_alias=True)

                    openai_tools.append({
                        "type": "function",
                        "name": tool.name,
                        "description": tool.description or "",
                        "parameters": schema.get("inputSchema", {}),
                        "strict": False,
                    })

                if not openai_tools:
                    raise RuntimeError("No MCP tools were discovered.")

                input_items = [
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ]

                # Allow the model to call MCP tools
                for round_number in range(6):

                    logger.info(
                        "Starting OpenAI tool-call round %s",
                        round_number + 1,
                    )

                    try:
                        # parse() = create() + "the final answer must match output_type"
                        response = await client.responses.parse(
                            model=model,
                            input=input_items,
                            tools=openai_tools,
                            text_format=output_type,
                        )
                    except Exception:
                        logger.exception(
                            "OpenAI Responses API request failed"
                        )
                        raise

                    calls = [
                        item for item in response.output
                        if item.type == "function_call"
                    ]

                    if not calls:
                        # No more tool calls: this is the final answer, already parsed
                        parsed = response.output_parsed
                        if parsed is None:
                            raise RuntimeError(
                                "OpenAI did not return a valid itinerary."
                            )

                        logger.info("Itinerary generated successfully")
                        return parsed

                    input_items.extend(response.output)

                    for call in calls:
                        logger.info(
                            "Executing MCP tool: %s",
                            call.name,
                        )

                        arguments = json.loads(call.arguments)

                        try:
                            result = await session.call_tool(
                                call.name,
                                arguments=arguments,
                            )
                        except Exception:
                            logger.exception(
                                "MCP tool execution failed: %s",
                                call.name,
                            )
                            raise

                        if result.isError:
                            output = {
                                "error": "MCP tool execution failed",
                                "details": [
                                    getattr(item, "text", "")
                                    for item in result.content
                                ],
                            }
                        else:
                            output = [
                                getattr(item, "text", str(item))
                                for item in result.content
                            ]

                        input_items.append({
                            "type": "function_call_output",
                            "call_id": call.call_id,
                            "output": json.dumps(output),
                        })

                raise RuntimeError(
                    "Maximum MCP tool-call rounds reached."
                )

    except Exception:
        logger.exception("MCP itinerary generation failed")
        raise

    finally:
        await client.close()