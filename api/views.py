from django.db.models import Q, Sum
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from catalog.models import Brand, Category, Product
from orders.models import Order
from .serializers import BrandSerializer, CategorySerializer, OrderSerializer, ProductSerializer


class ProductListAPI(generics.ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        qs = Product.objects.filter(is_active=True).select_related('category', 'brand')
        q = self.request.query_params.get('q', '').strip()
        cat = self.request.query_params.get('category', '').strip()
        brand = self.request.query_params.get('brand', '').strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(category__name__icontains=q) | Q(brand__name__icontains=q))
        if cat:
            qs = qs.filter(category__slug=cat)
        if brand:
            qs = qs.filter(brand__slug=brand)
        return qs


class ProductDetailAPI(generics.RetrieveAPIView):
    serializer_class = ProductSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'slug'
    queryset = Product.objects.filter(is_active=True).select_related('category', 'brand')


class CategoryListAPI(generics.ListAPIView):
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None
    queryset = Category.objects.filter(is_active=True)


class BrandListAPI(generics.ListAPIView):
    serializer_class = BrandSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None
    queryset = Brand.objects.filter(is_active=True)


class MyOrdersAPI(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related('items')


class AdminStatsAPI(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        revenue = Order.objects.exclude(
            status__in=[Order.STATUS_CANCELLED, Order.STATUS_REFUNDED]
        ).aggregate(total=Sum('total_amount'))['total'] or 0
        return Response({
            'total_products': Product.objects.count(),
            'total_orders': Order.objects.count(),
            'total_revenue': str(revenue),
            'out_of_stock': Product.objects.filter(stock_qty=0).count(),
        })
