from cart.api_ninja import router as cart_router
from favorites.api_ninja import router as favorites_router
from ninja import NinjaAPI
from orders.api_ninja import router as orders_router
from shop.api_ninja import router as shop_router
from users.api_ninja import router as users_router

api = NinjaAPI()
api.add_router("", shop_router)
api.add_router("cart", cart_router)
api.add_router("favorites", favorites_router)
api.add_router("orders", orders_router)
api.add_router("auth", users_router)
