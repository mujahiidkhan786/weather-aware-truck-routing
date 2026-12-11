from django.db.models import Count
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.weather.services.heatmap_service import build_forecast

from .models import RouteAnalysis, RouteOption
from .serializers import (
    AnalysisListSerializer, AnalysisSerializer, AnalyzeRequestSerializer, CheckpointSerializer, RouteDetailSerializer,
)
from .services.route_analysis import AnalysisRequest, analyze


class AnalyzeRoutesView(APIView):
    """Generate route alternatives, weather checkpoints, risk metrics and a recommendation."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "analyze"

    @extend_schema(request=AnalyzeRequestSerializer, responses={201: AnalysisSerializer})
    def post(self, request):
        serializer = AnalyzeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        analysis, reused = analyze(AnalysisRequest(**serializer.validated_data))
        if not reused:
            analysis = RouteAnalysis.objects.prefetch_related("routes__checkpoints__weather").get(pk=analysis.pk)
        # 201 = newly computed; 200 = an identical recent analysis was reused.
        return Response(AnalysisSerializer(analysis).data, status=status.HTTP_200_OK if reused else status.HTTP_201_CREATED,
                        headers={"X-Analysis-Reused": "true" if reused else "false"})


class AnalysisListView(APIView):
    @extend_schema(responses=AnalysisListSerializer(many=True))
    def get(self, request):
        recent = RouteAnalysis.objects.annotate(route_count=Count("routes"))[:20]
        return Response(AnalysisListSerializer(recent, many=True).data)


class AnalysisDetailView(APIView):
    @extend_schema(responses=AnalysisSerializer)
    def get(self, request, pk):
        analysis = get_object_or_404(RouteAnalysis.objects.prefetch_related("routes__checkpoints__weather"), pk=pk)
        return Response(AnalysisSerializer(analysis).data)


class RouteDetailView(APIView):
    @extend_schema(responses=RouteDetailSerializer)
    def get(self, request, pk):
        return Response(RouteDetailSerializer(get_object_or_404(RouteOption, pk=pk)).data)


class RouteCheckpointsView(APIView):
    @extend_schema(responses=CheckpointSerializer(many=True))
    def get(self, request, pk):
        route = get_object_or_404(RouteOption.objects.prefetch_related("checkpoints__weather"), pk=pk)
        return Response(CheckpointSerializer(route.checkpoints.all(), many=True).data)


class RouteForecastView(APIView):
    """Hourly forecast (hours 0-48 after departure) at real sample points along the route corridor."""

    @extend_schema(responses={200: dict})
    def get(self, request, pk):
        route = get_object_or_404(RouteOption.objects.select_related("analysis").prefetch_related("checkpoints"), pk=pk)
        coords = [(c.latitude, c.longitude, c.distance_miles) for c in route.checkpoints.all()]
        return Response(build_forecast(coords, route.analysis.departure_time))
