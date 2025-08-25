from ninja import NinjaAPI
from users.api.v1.routers import router as users_router
from transactions.api.v1.routers import router as transactions_router

api = NinjaAPI(
    title='SentinelGlobal API',
    version='1.0.0',
    description='Financial Platform API'
)

api.add_router('/users', users_router)
api.add_router('/transactions', transactions_router)