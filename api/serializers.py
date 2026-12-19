from rest_framework import serializers
from catalog.models import Brand, Category, Product
from orders.models import Order, OrderItem


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ('id', 'name', 'slug', 'description', 'icon_class')


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ('id', 'name', 'slug')


class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    brand = BrandSerializer(read_only=True)
    image_url = serializers.CharField(source='display_image_url', read_only=True)
    url = serializers.CharField(source='get_absolute_url', read_only=True)

    class Meta:
        model = Product
        fields = (
            'id', 'name', 'slug', 'sku', 'category', 'brand', 'short_description',
            'description', 'specifications', 'price', 'mrp', 'discount_pct',
            'stock_qty', 'in_stock', 'is_demo', 'rating_avg', 'review_count',
            'image_url', 'url',
        )


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ('product_name', 'sku', 'unit_price', 'quantity', 'line_total')


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            'order_number', 'status', 'payment_method', 'payment_status',
            'subtotal', 'discount_amount', 'shipping_fee', 'cod_fee',
            'total_amount', 'courier_name', 'tracking_number', 'created_at', 'items',
        )
