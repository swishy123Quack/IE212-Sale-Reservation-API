from rest_framework import viewsets
from rest_framework import permissions
from rest_framework import generics
from rest_framework import status
from rest_framework import mixins
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.authtoken.models import Token
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError

from shop.models import User
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404

from .models import (
    Product, 
    Category, 
    Campaign, 
    Order,
    OrderItem,
    Coupon,
    Review,
    Payment
)

from .serializers import (
    CategorySerializer,
    RegisterSerializer,
    ProductSerializer,
    ProductOrderItemSerializer,
    UserSerializer,
    CampaignSerializer,
    OrderCreateSerializer,
    OrderSerializer,
    CouponSerializer,
    PaymentSerializer,
    ReviewSerializer,
    SellerOrderSerializer
)

from .services import create_order, process_payment, cancel_order, expire_orders

class IsAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.method in permissions.SAFE_METHODS
            or (request.user and request.user.is_staff)
        )

class IsSellerOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):    
        if view.action in ["my_products", "product_orders", "post_review", "manage_review"]:
            return request.user.is_authenticated
        if request.method in permissions.SAFE_METHODS:
            return True
        return (
            request.user.is_authenticated
            and (
                request.user.is_staff
                or request.user.role == "SELLER"
            )
        )
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        if request.user.is_staff:
            return True
        if view.action in ["post_review", "manage_review"]:
            return True
        return obj.seller_id == request.user.id

class ProtectedDestroyMixin:
    def perform_destroy(self, instance):
        try:
            super().perform_destroy(instance)
        except ProtectedError:
            name = instance._meta.verbose_name.lower()
            raise ValidationError(f"This {name} is in use and cannot be deleted.")

class ProductViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [IsSellerOrAdmin]

    def perform_create(self, serializer):
        if self.request.user.is_staff:
            serializer.save()
        else:
            serializer.save(seller=self.request.user)

    @action(detail=False, methods=["get"], url_path="my")
    def my_products(self, request):
        if not request.user.is_staff and request.user.role != "SELLER":
            return Response(
                {"error": "Only sellers can access this endpoint."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if request.user.is_staff:
            products = Product.objects.all()
        else:
            products = Product.objects.filter(seller=request.user)

        serializer = self.get_serializer(products, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="orders")
    def product_orders(self, request, pk=None):
        product = self.get_object()

        if not request.user.is_staff and product.seller_id != request.user.id:
            return Response(
                {"error": "You do not own this product."},
                status=status.HTTP_403_FORBIDDEN,
            )

        order_items = OrderItem.objects.filter(product=product).select_related("order")
        serializer = ProductOrderItemSerializer(order_items, many=True)

        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="reviews")
    def reviews(self, request, pk=None):
        product = self.get_object()
        reviews = Review.objects.filter(order_item__product=product)
        serializer = ReviewSerializer(reviews, many=True)

        return Response(serializer.data)


    @action(detail=True, methods=["post"], url_path="reviews/post")
    def post_review(self, request, pk=None):
        product = self.get_object()
        serializer = ReviewSerializer(
            data=request.data,
            context={
                **self.get_serializer_context(),
                "product": product,
            },
        )
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return Response(data=serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["patch", "delete"], url_path=r"reviews/(?P<review_id>[0-9]+)")
    def manage_review(self, request, pk=None, review_id=None):
        product = self.get_object()
        review = get_object_or_404(Review, pk=review_id, order_item__product=product)

        if not request.user.is_staff and review.user_id != request.user.id:
            return Response(
                {"error": "You can only manage your own reviews."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if request.method == "DELETE":
            review.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        serializer = ReviewSerializer(
            review,
            data=request.data,
            partial=True,
            context={
                **self.get_serializer_context(),
                "product": product,
            },
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="orders", permission_classes=[permissions.IsAuthenticated])
    def my_product_orders(self, request):
        if not request.user.is_staff and request.user.role != "SELLER":
            return Response(
                {"detail": "Only sellers can view these orders."},
                status=403
            )

        orders = Order.objects.filter(items__product__seller=request.user).distinct()
        serializer = SellerOrderSerializer(orders, many=True, context={"request": request})
        
        return Response(serializer.data)

class CategoryViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]

class CampaignViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    queryset = Campaign.objects.all()
    serializer_class = CampaignSerializer
    permission_classes = [IsAdminOrReadOnly]

class UserViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAdminUser]

class OrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        if self.request.user.is_staff:
            expire_orders()
            return Order.objects.all()

        expire_orders(user=self.request.user)
        return Order.objects.filter(user=self.request.user)

    def get_serializer_class(self):
        if self.action == "create":
            return OrderCreateSerializer

        return OrderSerializer

    def create(self, request):
        if request.user.role == "SELLER":
            return Response(
                {"detail": "Sellers cannot place orders."},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = create_order(
            user=request.user,
            items=serializer.validated_data["items"],
            address=serializer.validated_data["address"],
            coupon=serializer.validated_data.get("coupon"),
        )

        return Response(
            OrderSerializer(order).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        order = self.get_object()
        result = request.data.get("result")

        if result not in ["SUCCESS", "FAILED"]:
            return Response(
                {"error": "Result must be SUCCESS or FAILED"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payment = process_payment(order, result)
        except ValueError as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "payment": PaymentSerializer(payment).data,
                "order": OrderSerializer(order.__class__.objects.get(pk=order.pk)).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["get"])
    def payments(self, request, pk=None):
        order = self.get_object()
        payments = Payment.objects.filter(order=order)

        serializer = PaymentSerializer(payments, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        order = self.get_object()

        try:
            order = cancel_order(order)
        except ValueError as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            OrderSerializer(order).data,
            status=status.HTTP_200_OK,
        )

class CouponViewSet(ProtectedDestroyMixin, viewsets.ModelViewSet):
    def get_queryset(self):
        if self.request.user.is_staff:
            return Coupon.objects.all()

        return Coupon.objects.filter(Q(user=self.request.user) | Q(user__isnull=True))
    
    serializer_class = CouponSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrReadOnly]

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

class LoginView(ObtainAuthToken):
    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data,
                                           context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        token, created = Token.objects.get_or_create(user=user)
        return Response({
            'token': token.key,
            'user_id': user.pk,
            'email': user.email
        })
        