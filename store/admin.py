
from django.contrib import admin
from .models import Category, Product, Order, OrderItem, Wishlist


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'category',
        'price',
        'stock',
        'is_available'
    )

    list_filter = ('category', 'is_available')
    search_fields = ('name',)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        'product_name',
        'price',
        'quantity',
    )


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'user',
        'full_name',
        'total_amount',
        'status',
        'created_at'
    )

    list_filter = ('status', 'created_at')
    search_fields = (
        'full_name',
        'email',
        'phone',
        'user__username'
    )

    readonly_fields = (
        'created_at',
        'updated_at'
    )

    inlines = [OrderItemInline]


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):

    list_display = (
        'user',
        'product',
        'created_at'
    )

    list_filter = ('created_at',)
    search_fields = (
        'user__username',
        'product__name'
    )

    readonly_fields = ('created_at',)
