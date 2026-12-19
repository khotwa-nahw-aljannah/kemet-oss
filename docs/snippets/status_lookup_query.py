    result = await session.execute(
        text(
            """
            SELECT
                id,
                owner_id,
                provider,
                external_account_id,
                status
            FROM public.kemet_connector_accounts
            WHERE provider = 'telegram'
              AND status = 'active'
            ORDER BY created_at ASC
            LIMIT 2
            """
        )
    )

    accounts = result.mappings().all()

    if len(accounts) != 1:
        raise HTTPException(
            status_code=503,
            detail=(
                "Telegram webhook requires exactly one active "
                "Telegram connector account."
            ),
        )

    account = dict(accounts[0])