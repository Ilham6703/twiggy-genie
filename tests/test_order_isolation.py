
import asyncio
import json
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:8000/mcp/"


async def call_tool(token, name, arguments=None):
    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(URL, headers=headers) as (
        read_stream, write_stream, _
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments or {})

            output = " ".join(
                item.text for item in result.content
                if hasattr(item, "text")
            )

            try:
                return json.loads(output)
            except json.JSONDecodeError:
                return {"error": output}


async def main():
    token_a = os.environ["TWIGGY_TOKEN_A"]
    token_b = os.environ["TWIGGY_TOKEN_B"]

    # User A previews their existing cart.
    preview = await call_tool(token_a, "preview_order")
    print("Preview:", preview)

    confirmation_id = preview.get("confirmation_id")
    assert confirmation_id, "Order preview failed."

    # User A places the order.
    order = await call_tool(
        token_a,
        "place_order",
        {"confirmation_id": confirmation_id},
    )
    print("\nUser A order:", order)

    order_id = order.get("order_id")
    assert order_id, "Order placement failed."

    # User B attempts to access User A's order.
    tracking_b = await call_tool(
        token_b, "track_order", {"order_id": order_id}
    )
    print("\nUser B tracking attempt:", tracking_b)

    cancellation_b = await call_tool(
        token_b, "cancel_order", {"order_id": order_id}
    )
    print("\nUser B cancellation attempt:", cancellation_b)

    # User A checks the order is still placed.
    tracking_a = await call_tool(
        token_a, "track_order", {"order_id": order_id}
    )
    print("\nUser A final tracking:", tracking_a)

    if (
        tracking_b.get("error")
        and cancellation_b.get("error")
        and tracking_a.get("status") == "placed"
    ):
        print("\nPASS: Order ownership isolation verified.")
    else:
        raise AssertionError(
            "Order isolation failed. Inspect the responses above."
        )


if __name__ == "__main__":
    asyncio.run(main())
