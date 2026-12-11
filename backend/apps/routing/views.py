from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .serializers import GeocodeQuerySerializer, SuggestionSerializer
from .providers import geocoding_provider


class GeocodeView(APIView):
    """Location autocomplete (proxied so the server-side Geoapify key is never needed for search in the browser)."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "geocode"

    @extend_schema(parameters=[GeocodeQuerySerializer], responses=SuggestionSerializer(many=True))
    def get(self, request):
        params = GeocodeQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        results = geocoding_provider().search_locations(params.validated_data["q"])
        return Response([r.as_dict() for r in results])
