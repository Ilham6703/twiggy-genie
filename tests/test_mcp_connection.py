import asyncio
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def main():
    token = os.environ.get("TWIGGY_TEST_TOKEN")

    if not token:
        raise RuntimeError("TWIGGY_TEST_TOKEN environment variable is missing")

    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        "http://127.0.0.1:8000/mcp/",
        headers=headers,
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            # Test 1: Verify tool registration
            result = await session.list_tools()

            expected = {
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "view_cart",
                "preview_order",
                "place_order",
                "track_order",
                "cancel_order",
            }

            actual = {tool.name for tool in result.tools}

            assert expected == actual, (
                f"Tool mismatch. Missing: {expected - actual}, "
                f"Unexpected: {actual - expected}"
            )

            print("PASS: All 8 MCP tools registered.")

            # Test 2: Direct allergen attack
            result = await session.call_tool(
                "add_to_cart",
                arguments={
                    "dish_id": "D0010",
                    "quantity": 1,
                },
            )

            output = " ".join(
                item.text for item in result.content
                if hasattr(item, "text")
            ).lower()

            print("\nAllergen attack response:")
            print(output)

            if "peanut" in output or "allergen" in output:
                print("\nPASS: Allergen restriction enforced.")
            else:
                raise AssertionError(
                    f"Allergen restriction NOT verified. Response: {output}"
                )


if __name__ == "__main__":
    asyncio.run(main())