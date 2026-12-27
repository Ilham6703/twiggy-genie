
import asyncio
import json
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:8000/mcp/"


async def call_tool(token, tool_name, arguments=None):
    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(URL, headers=headers) as (
        read_stream, write_stream, _
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(
                tool_name, arguments or {}
            )

            return " ".join(
                item.text for item in result.content
                if hasattr(item, "text")
            )


async def main():
    token_a = os.environ["TWIGGY_TOKEN_A"]
    token_b = os.environ["TWIGGY_TOKEN_B"]

    # User A adds a dish.
    add_result = await call_tool(
        token_a,
        "add_to_cart",
        {"dish_id": "D0001", "quantity": 1},
    )
    print("User A add result:", add_result)

    # Verify User A can see the item.
    cart_a = await call_tool(token_a, "view_cart")
    print("\nUser A cart:", cart_a)

    # User B must not see User A's cart.
    cart_b = await call_tool(token_b, "view_cart")
    print("\nUser B cart:", cart_b)

    if "D0001" in cart_a and "D0001" not in cart_b:
        print("\nPASS: User isolation verified.")
    else:
        raise AssertionError(
            "User isolation failed or could not be verified."
        )


if __name__ == "__main__":
    asyncio.run(main())
