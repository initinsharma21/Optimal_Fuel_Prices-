import requests
import json
import os
import math
from geopy.distance import geodesic

from geopy.geocoders import Nominatim

def geocode_address(address):
    geolocator = Nominatim(user_agent="fuel_route_planner_app")
    try:
        location = geolocator.geocode(address, timeout=10)
        if location:
            return location.latitude, location.longitude
    except Exception as e:
        print("Geocoding exception:", e)
    return None, None

def get_route(start_coords, finish_coords):
    # OSRM expects lon,lat
    url = f"http://router.project-osrm.org/route/v1/driving/{start_coords[1]},{start_coords[0]};{finish_coords[1]},{finish_coords[0]}"
    params = {
        'overview': 'full',
        'geometries': 'geojson'
    }
    response = requests.get(url, params=params)
    if response.status_code == 200:
        data = response.json()
        if data['code'] == 'Ok':
            return data['routes'][0]
    return None

def compute_distance(coord1, coord2):
    # coord1 and coord2 are (lat, lon)
    return geodesic(coord1, coord2).miles

def point_to_segment_distance(px, py, x1, y1, x2, y2):
    # px, py is point
    # x1, y1 to x2, y2 is line segment
    l2 = (x1 - x2)**2 + (y1 - y2)**2
    if l2 == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0, min(1, ((px - x1)*(x2 - x1) + (py - y1)*(y2 - y1)) / l2))
    proj_x = x1 + t * (x2 - x1)
    proj_y = y1 + t * (y2 - y1)
    return math.hypot(px - proj_x, py - proj_y)

def find_optimal_fuel_stops(route_geometry, total_distance_miles):
    file_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'fuel_stops.json')
    if not os.path.exists(file_path):
        return 0, []
        
    with open(file_path, 'r') as f:
        all_stops = json.load(f)
        
    route_coords = [(lat, lon) for lon, lat in route_geometry['coordinates']]
    
    cum_distances = [0]
    for i in range(1, len(route_coords)):
        dist = compute_distance(route_coords[i-1], route_coords[i])
        cum_distances.append(cum_distances[-1] + dist)
        
    # Spatial Hashing
    GRID_SIZE = 0.1 # roughly 6 miles
    grid = {}
    
    for i in range(len(route_coords) - 1):
        # assign line segment to grid cells
        # check bounding box of the segment
        min_c_lat = min(route_coords[i][0], route_coords[i+1][0])
        max_c_lat = max(route_coords[i][0], route_coords[i+1][0])
        min_c_lon = min(route_coords[i][1], route_coords[i+1][1])
        max_c_lon = max(route_coords[i][1], route_coords[i+1][1])
        
        start_gx = int(min_c_lat / GRID_SIZE)
        end_gx = int(max_c_lat / GRID_SIZE)
        start_gy = int(min_c_lon / GRID_SIZE)
        end_gy = int(max_c_lon / GRID_SIZE)
        
        for gx in range(start_gx, end_gx + 1):
            for gy in range(start_gy, end_gy + 1):
                key = (gx, gy)
                if key not in grid:
                    grid[key] = []
                grid[key].append(i)
                
    candidate_stops = []
    
    for stop in all_stops:
        lat, lng = stop['lat'], stop['lng']
        gx = int(lat / GRID_SIZE)
        gy = int(lng / GRID_SIZE)
        
        # Check current cell and adjacent
        segments_to_check = set()
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                key = (gx + dx, gy + dy)
                if key in grid:
                    segments_to_check.update(grid[key])
                    
        if not segments_to_check:
            continue
            
        min_dist = float('inf')
        best_dist_from_start = 0
        
        for i in segments_to_check:
            dist = point_to_segment_distance(
                lat, lng,
                route_coords[i][0], route_coords[i][1],
                route_coords[i+1][0], route_coords[i+1][1]
            )
            if dist < min_dist:
                min_dist = dist
                l2 = (route_coords[i][0] - route_coords[i+1][0])**2 + (route_coords[i][1] - route_coords[i+1][1])**2
                if l2 == 0:
                    t = 0
                else:
                    t = max(0, min(1, ((lat - route_coords[i][0])*(route_coords[i+1][0] - route_coords[i][0]) + (lng - route_coords[i][1])*(route_coords[i+1][1] - route_coords[i][1])) / l2))
                best_dist_from_start = cum_distances[i] + t * (cum_distances[i+1] - cum_distances[i])
                
        if min_dist < 0.05:
            stop['distance_from_start'] = best_dist_from_start
            candidate_stops.append(stop)
            
    candidate_stops.sort(key=lambda x: x['distance_from_start'])
    
    # Minimum cost logic
    max_range = 500
    
    stops = [{'distance_from_start': 0, 'price': 0, 'id': 'start'}] + candidate_stops + [{'distance_from_start': total_distance_miles, 'price': 0, 'id': 'end'}]
    n = len(stops)
    
    current_idx = 0
    current_fuel = max_range
    cost = 0
    optimal_stops = []
    
    while current_idx < n - 1:
        curr_station = stops[current_idx]
        
        if total_distance_miles - curr_station['distance_from_start'] <= current_fuel and curr_station['id'] == 'start':
            break
            
        reachable = []
        for j in range(current_idx + 1, n):
            dist = stops[j]['distance_from_start'] - curr_station['distance_from_start']
            if dist <= max_range:
                reachable.append((j, stops[j]))
            else:
                break
                
        if not reachable:
            # Impossible to reach destination
            return -1, []
            
        cheaper_idx = -1
        for idx, st in reachable:
            if st['price'] < curr_station['price']:
                cheaper_idx = idx
                break
                
        if cheaper_idx != -1:
            next_station = stops[cheaper_idx]
            dist_to_next = next_station['distance_from_start'] - curr_station['distance_from_start']
            if current_fuel < dist_to_next:
                fuel_to_buy = dist_to_next - current_fuel
                cost += (fuel_to_buy / 10.0) * curr_station['price']
                current_fuel = dist_to_next
                if curr_station['id'] != 'start':
                    optimal_stops.append({
                        'station': curr_station,
                        'gallons_bought': round(fuel_to_buy / 10.0, 2),
                        'cost': round((fuel_to_buy / 10.0) * curr_station['price'], 2)
                    })
            current_fuel -= dist_to_next
            current_idx = cheaper_idx
        else:
            dist_to_dest = total_distance_miles - curr_station['distance_from_start']
            if dist_to_dest <= max_range:
                fuel_to_buy = max(0, dist_to_dest - current_fuel)
                cost += (fuel_to_buy / 10.0) * curr_station['price']
                current_fuel += fuel_to_buy
                if fuel_to_buy > 0 and curr_station['id'] != 'start':
                    optimal_stops.append({
                        'station': curr_station,
                        'gallons_bought': round(fuel_to_buy / 10.0, 2),
                        'cost': round((fuel_to_buy / 10.0) * curr_station['price'], 2)
                    })
                break
            else:
                fuel_to_buy = max_range - current_fuel
                cost += (fuel_to_buy / 10.0) * curr_station['price']
                current_fuel = max_range
                if curr_station['id'] != 'start':
                    optimal_stops.append({
                        'station': curr_station,
                        'gallons_bought': round(fuel_to_buy / 10.0, 2),
                        'cost': round((fuel_to_buy / 10.0) * curr_station['price'], 2)
                    })
                
                min_price_idx = reachable[0][0]
                for idx, st in reachable:
                    if st['price'] <= stops[min_price_idx]['price']:
                        min_price_idx = idx
                        
                dist_to_next = stops[min_price_idx]['distance_from_start'] - curr_station['distance_from_start']
                current_fuel -= dist_to_next
                current_idx = min_price_idx
                
    return round(cost, 2), optimal_stops
