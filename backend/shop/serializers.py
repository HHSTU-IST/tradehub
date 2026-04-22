from rest_framework import serializers

from .models import Category, Product, ProductComment


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ("id", "name", "slug", "product_count")


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    image_url = serializers.SerializerMethodField()
    comment_count = serializers.IntegerField(read_only=True)
    average_rating = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "slug",
            "category",
            "category_name",
            "image",
            "image_url",
            "description",
            "price",
            "comment_count",
            "average_rating",
            "available",
            "created",
            "updated",
        )

    def get_image_url(self, obj):
        request = self.context.get("request")
        if obj.image and request:
            return request.build_absolute_uri(obj.image.url)
        return None

    def get_average_rating(self, obj):
        average = getattr(obj, "average_rating", None)
        if average is None:
            return None
        return round(float(average), 2)


class ProductCommentSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source="product.id", read_only=True)

    class Meta:
        model = ProductComment
        fields = (
            "id",
            "product_id",
            "author_name",
            "rating",
            "content",
            "created",
        )


class ProductCommentCreateSerializer(serializers.Serializer):
    author_name = serializers.CharField(max_length=100)
    rating = serializers.IntegerField(min_value=1, max_value=5)
    content = serializers.CharField(max_length=2000)
