from rest_framework.pagination import PageNumberPagination


class FlexiblePagination(PageNumberPagination):
    """Default 50 per page; the UI can ask for more with ?page_size=200 (max 500)
    so pickers (products, customers) can load a full list in one call."""

    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 500
