from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .services import geocode_address, get_route, find_optimal_fuel_stops

class RouteView(APIView):
    def get(self, request):
        start_location = request.query_params.get('start')
        finish_location = request.query_params.get('finish')
        
        if not start_location or not finish_location:
            return Response({'error': 'Please provide both start and finish locations.'}, status=status.HTTP_400_BAD_REQUEST)
            
        start_lat, start_lon = geocode_address(start_location)
        if start_lat is None:
            return Response({'error': f'Could not geocode start location: {start_location}'}, status=status.HTTP_400_BAD_REQUEST)
            
        finish_lat, finish_lon = geocode_address(finish_location)
        if finish_lat is None:
            return Response({'error': f'Could not geocode finish location: {finish_location}'}, status=status.HTTP_400_BAD_REQUEST)
            
        route_data = get_route((start_lat, start_lon), (finish_lat, finish_lon))
        if not route_data:
            return Response({'error': 'Could not calculate route between these locations.'}, status=status.HTTP_400_BAD_REQUEST)
            
        # OSRM returns distance in meters
        total_distance_meters = route_data['distance']
        total_distance_miles = total_distance_meters * 0.000621371
        
        route_geometry = route_data['geometry']
        
        cost, optimal_stops = find_optimal_fuel_stops(route_geometry, total_distance_miles)
        
        if cost == -1:
            return Response({'error': 'Cannot reach destination. Distance between reachable fuel stops exceeds maximum range of 500 miles.'}, status=status.HTTP_400_BAD_REQUEST)
            
        return Response({
            'start_location': start_location,
            'finish_location': finish_location,
            'total_distance_miles': round(total_distance_miles, 2),
            'total_fuel_cost': cost,
            'optimal_fuel_stops': optimal_stops,
            'route_geometry': route_geometry
        })
