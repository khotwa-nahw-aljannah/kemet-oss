from app.routes.account_routes import router as account_router
from app.routes.connector_routes import router as connector_router

app.include_router(account_router)
app.include_router(connector_router)