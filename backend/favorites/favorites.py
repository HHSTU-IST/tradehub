from django.conf import settings
from shop.models import Product


class Favorites:
    def __init__(self, request):
        self.session = request.session
        favorites = self.session.get(settings.FAVORITES_SESSION_ID)
        if favorites is None:
            favorites = self.session[settings.FAVORITES_SESSION_ID] = []
        self.favorites = favorites

    def __len__(self):
        return len(self.favorites)

    def __contains__(self, product):
        return str(product.id) in self.favorites

    def save(self):
        self.session.modified = True

    def add(self, product):
        product_id = str(product.id)
        if product_id not in self.favorites:
            self.favorites.append(product_id)
            self.save()
            return True
        return False

    def remove(self, product):
        product_id = str(product.id)
        if product_id in self.favorites:
            self.favorites.remove(product_id)
            self.save()
            return True
        return False

    def toggle(self, product):
        if product in self:
            self.remove(product)
            return False
        self.add(product)
        return True

    def clear(self):
        self.session.pop(settings.FAVORITES_SESSION_ID, None)
        self.favorites = []
        self.save()

    def get_products(self):
        if not self.favorites:
            return []

        products = Product.objects.filter(id__in=self.favorites, available=True)
        product_map = {str(product.id): product for product in products}
        return [
            product_map[product_id]
            for product_id in self.favorites
            if product_id in product_map
        ]
