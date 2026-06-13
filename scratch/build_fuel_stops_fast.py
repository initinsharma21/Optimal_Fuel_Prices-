import pandas as pd
import sqlite3
import json

def build_fuel_stops_json():
    df = pd.read_csv('../fuel-prices-for-be-assessment.csv', encoding='latin1')
    
    # Try to connect to sqlite db
    db_path = '/home/hanuai/.uszipcode/simple_db.sqlite'
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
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
            
        # exact match query
        cursor.execute("SELECT lat, lng FROM simple_zipcode WHERE major_city LIKE ? AND state=? LIMIT 1", (city, state))
        res = cursor.fetchone()
        if res and res[0] is not None:
            lat, lng = res[0], res[1]
            city_cache[key] = (lat, lng)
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
            # fallback: ignore case
            cursor.execute("SELECT lat, lng FROM simple_zipcode WHERE LOWER(major_city)=LOWER(?) AND LOWER(state)=LOWER(?) LIMIT 1", (city, state))
            res2 = cursor.fetchone()
            if res2 and res2[0] is not None:
                lat, lng = res2[0], res2[1]
                city_cache[key] = (lat, lng)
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
                city_cache[key] = (None, None)
                fail += 1
            
    print(f"Success: {success}, Fail: {fail}")
    
    with open('../fuel_stops.json', 'w') as f:
        json.dump(results, f, indent=2)
    print("Saved to ../fuel_stops.json")

if __name__ == '__main__':
    build_fuel_stops_json()
