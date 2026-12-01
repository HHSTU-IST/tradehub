from decimal import Decimal

from django.conf import settings
from shop.models import Product


class Cart:
    def __init__(self, request):
        """
        Initialize the cart.
        """
        self.session = request.session
        cart = self.session.get(settings.CART_SESSION_ID)
        if not cart:
            # save an empty cart in the session
            cart = self.session[settings.CART_SESSION_ID] = {}
        self.cart = cart

    def __iter__(self):
        """
        Iterate over the items in the cart and get the products
        from the database.

        Yields freshly built item dicts rather than mutating the
        session-backed entries: attaching Product instances or Decimal
        prices onto the stored dicts would leak non-JSON-serializable
        objects into the session whenever a later save() runs.
        """
        product_ids = self.cart.keys()
        products = {
            str(product.id): product for product in Product.objects.filter(
                id__in=product_ids
            )
        }
        # purge session entries whose product no longer exists in the DB,
        # otherwise downstream consumers blow up on the missing "product" key
        stale_ids = [key for key in self.cart if key not in products]
        if stale_ids:
            for key in stale_ids:
                del self.cart[key]
            self.save()
        for key in list(self.cart.keys()):
            product = products.get(key)
            if product is None:
                continue
            stored = self.cart[key]
            price = Decimal(stored["price"])
            yield {
                "product": product,
                "quantity": stored["quantity"],
                "price": price,
                "total_price": price * stored["quantity"],
            }

    def __len__(self):
        """
        Count all items in the cart.
        """
        return sum(item["quantity"] for item in self.cart.values())

    def add(self, product, quantity=1, override_quantity=False):
        """
        Add a product to the cart or update its quantity.
        """
        product_id = str(product.id)
        if product_id not in self.cart:
            self.cart[product_id] = {"quantity": 0, "price": str(product.price)}
        if override_quantity:
            self.cart[product_id]["quantity"] = quantity
        else:
            self.cart[product_id]["quantity"] += quantity
        self.save()

    def save(self):
        # mark the session as "modified" to make sure it gets saved
        self.session.modified = True

    def remove(self, product):
        """
        Remove a product from the cart.
        """
        product_id = str(product.id)
        if product_id in self.cart:
            del self.cart[product_id]
            self.save()

    def clear(self):
        # remove cart from session
        self.session.pop(settings.CART_SESSION_ID, None)
        self.save()

    def get_total_price(self):
        return sum(
            Decimal(item["price"]) * item["quantity"] for item in self.cart.values()
        )
