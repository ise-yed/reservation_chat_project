from django.core.cache import cache
from rest_framework import filters, generics, permissions
from rest_framework.response import Response

from apps.categories.models import Category
from ..serializers import CategorySerializer

CATEGORY_LIST_CACHE_KEY = "categories:active:list"
CATEGORY_LIST_CACHE_TIMEOUT = 60 * 60


class CategoryListView(generics.ListAPIView):
    """List all active categories."""
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = CategorySerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def get_queryset(self):
        return Category.objects.filter(is_active=True)

    def list(self, request, *args, **kwargs):
        if not request.query_params:
            cached_data = cache.get(CATEGORY_LIST_CACHE_KEY)
            if cached_data is not None:
                return Response(cached_data)

            response = super().list(request, *args, **kwargs)
            cache.set(
                CATEGORY_LIST_CACHE_KEY,
                response.data,
                timeout=CATEGORY_LIST_CACHE_TIMEOUT,
            )
            return response

        return super().list(request, *args, **kwargs)
