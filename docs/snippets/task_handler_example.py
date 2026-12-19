async def example_handler(
    payload: dict,
    owner_id,
) -> dict:
    # Validate the payload and enforce owner-scoped access.
    # Perform only the operation assigned to this task type.
    return {"completed": True}