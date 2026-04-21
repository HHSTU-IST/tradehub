from django.contrib import admin

# Register your models here.
from .models import Category, Product, ProductComment


class ProductCommentInline(admin.TabularInline):
    model = ProductComment
    extra = 0
    fields = ["author_name", "rating", "content", "is_public", "created"]
    readonly_fields = ["created"]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "price", "available", "created", "updated"]
    list_filter = ["available", "created", "updated"]
    list_editable = ["price", "available"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [ProductCommentInline]


@admin.register(ProductComment)
class ProductCommentAdmin(admin.ModelAdmin):
    list_display = ["id", "product", "author_name", "rating", "is_public", "created"]
    list_filter = ["is_public", "rating", "created"]
    search_fields = ["author_name", "content", "product__name"]
