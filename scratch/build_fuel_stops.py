from uszipcode import SearchEngine
import pandas as pd
import json

def build_fuel_stops_json():
    df = pd.read_csv('../fuel-prices-for-be-assessment.csv', encoding='latin1')
    search = SearchEngine()
    
    success = 0
    fail = 0
    results = []
    city_cache = {}
    
    for idx, row in df.iterrows():
        city = row['City']
        state = row['State']
        
        if isinstance(city, str):
            city = city.strip()
        if isinstance(state, str):
            state = state.strip()
            
        key = f"{city},{state}"
        
        if key in city_cache:
            lat, lng = city_cache[key]
            if lat is not None:
                results.append({
                    'id': row['OPIS Truckstop ID'],
                    'name': row['Truckstop Name'],
                    'address': row['Address'],
                    'city': row['City'],
                    'state': row['State'],
                    'lat': lat,
                    'lng': lng,
                    'price': row['Retail Price']
                })
                success += 1
            else:
                fail += 1
            continue
            
        try:
            res = search.by_city_and_state(city, state)
        except ValueError:
            res = None
            
        if res:
            lat, lng = res[0].lat, res[0].lng
            city_cache[key] = (lat, lng)
            if lat is not None:
                results.append({
                    'id': row['OPIS Truckstop ID'],
                    'name': row['Truckstop Name'],
                    'address': row['Address'],
                    'city': row['City'],
                    'state': row['State'],
                    'lat': lat,
                    'lng': lng,
                    'price': row['Retail Price']
                })
                success += 1
            else:
                fail += 1
        else:
            city_cache[key] = (None, None)
            fail += 1
            
    print(f"Success: {success}, Fail: {fail}")
    
    with open('../fuel_stops.json', 'w') as f:
        json.dump(results, f, indent=2)
    print("Saved to ../fuel_stops.json")

if __name__ == '__main__':
    build_fuel_stops_json()
