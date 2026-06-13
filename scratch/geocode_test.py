import pandas as pd
import requests
import io
import time

def geocode_census_batch():
    df = pd.read_csv('../fuel-prices-for-be-assessment.csv', encoding='latin1')
    # Census Geocoder batch format: Unique ID, Street address, City, State, ZIP
    # We don't have ZIP, but we can leave it blank.
    batch_df = df[['OPIS Truckstop ID', 'Address', 'City', 'State']].copy()
    batch_df['ZIP'] = ''
    
    # Take first 9900 as Census has limit of 10k
    batch_df = batch_df.head(9900)
    
    csv_buffer = io.StringIO()
    batch_df.to_csv(csv_buffer, header=False, index=False)
    csv_buffer.seek(0)
    
    url = 'https://geocoding.geo.census.gov/geocoder/locations/addressbatch'
    files = {'addressFile': ('batch.csv', csv_buffer.getvalue())}
    data = {'benchmark': 'Public_AR_Current'}
    
    print("Sending batch to Census Geocoder...")
    start_time = time.time()
    response = requests.post(url, files=files, data=data)
    print("Received response in {:.2f}s".format(time.time() - start_time))
    
    if response.status_code == 200:
        with open('census_response.csv', 'w') as f:
            f.write(response.text)
        print("Wrote response to census_response.csv")
    else:
        print("Error:", response.status_code, response.text)

if __name__ == "__main__":
    geocode_census_batch()
