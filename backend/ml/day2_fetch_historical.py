import os
import requests
import pandas as pd
from datetime import datetime, timedelta, timezone

os.makedirs("data/processed", exist_ok=True)

HYDERABAD_36_ZONES = [
    {"name": "Miyapur",           "lat": 17.4968, "lon": 78.3614, "type": "arterial"},
    {"name": "Nizampet",          "lat": 17.5169, "lon": 78.3816, "type": "residential"},
    {"name": "Bachupally",        "lat": 17.5450, "lon": 78.3850, "type": "peri_urban"},
    {"name": "Kukatpally_JNTU",   "lat": 17.4933, "lon": 78.3914, "type": "heavy_traffic"},
    {"name": "Balanagar",         "lat": 17.4665, "lon": 78.4422, "type": "industrial"},
    {"name": "Sanathnagar_CPCB",  "lat": 17.4563, "lon": 78.4439, "type": "cpcb_station"},
    {"name": "Bollaram_CPCB",     "lat": 17.5408, "lon": 78.3485, "type": "cpcb_station"},
    {"name": "Patancheru",        "lat": 17.5326, "lon": 78.2648, "type": "industrial"},
    {"name": "Kondapur",          "lat": 17.4622, "lon": 78.3568, "type": "it_traffic"},
    {"name": "Madhapur",          "lat": 17.4483, "lon": 78.3915, "type": "it_traffic"},
    {"name": "HITEC_City",        "lat": 17.4435, "lon": 78.3772, "type": "it_traffic"},
    {"name": "Gachibowli",        "lat": 17.4401, "lon": 78.3489, "type": "it_traffic"},
    {"name": "HCU_CPCB",          "lat": 17.4569, "lon": 78.3264, "type": "cpcb_green"},
    {"name": "Financial_Dist",    "lat": 17.4116, "lon": 78.3422, "type": "it_corridor"},
    {"name": "Manikonda",         "lat": 17.4015, "lon": 78.3810, "type": "residential"},
    {"name": "Tolichowki",        "lat": 17.3996, "lon": 78.4144, "type": "heavy_traffic"},
    {"name": "Mehdipatnam",       "lat": 17.3958, "lon": 78.4312, "type": "transit_hub"},
    {"name": "Banjara_Hills",     "lat": 17.4126, "lon": 78.4392, "type": "urban_green"},
    {"name": "Jubilee_Hills",     "lat": 17.4311, "lon": 78.4112, "type": "urban_green"},
    {"name": "Ameerpet",          "lat": 17.4375, "lon": 78.4483, "type": "heavy_traffic"},
    {"name": "Begumpet",          "lat": 17.4447, "lon": 78.4664, "type": "arterial"},
    {"name": "Secunderabad",      "lat": 17.4399, "lon": 78.4983, "type": "transit_hub"},
    {"name": "Kompally",          "lat": 17.5436, "lon": 78.4897, "type": "highway"},
    {"name": "Alwal",             "lat": 17.5015, "lon": 78.5085, "type": "residential"},
    {"name": "Sainikpuri",        "lat": 17.4832, "lon": 78.5412, "type": "green_res"},
    {"name": "Tarnaka",           "lat": 17.4278, "lon": 78.5326, "type": "arterial"},
    {"name": "Uppal",             "lat": 17.4018, "lon": 78.5602, "type": "heavy_traffic"},
    {"name": "Nacharam_CPCB",     "lat": 17.4316, "lon": 78.5542, "type": "cpcb_industrial"},
    {"name": "Dilsukhnagar",      "lat": 17.3688, "lon": 78.5247, "type": "heavy_traffic"},
    {"name": "LB_Nagar",          "lat": 17.3457, "lon": 78.5522, "type": "highway_junction"},
    {"name": "Vanasthalipuram",   "lat": 17.3235, "lon": 78.5698, "type": "residential"},
    {"name": "Charminar",         "lat": 17.3616, "lon": 78.4747, "type": "dense_core"},
    {"name": "ZooPark_CPCB",      "lat": 17.3497, "lon": 78.4513, "type": "cpcb_green"},
    {"name": "Attapur",           "lat": 17.3685, "lon": 78.4265, "type": "arterial"},
    {"name": "Rajendranagar",     "lat": 17.3204, "lon": 78.4018, "type": "green_peri"},
    {"name": "Shamshabad",        "lat": 17.2403, "lon": 78.4294, "type": "airport_zone"},
]

def fetch_historical_training_data(days_back=90):
    end_date = datetime.now(timezone.utc).date() - timedelta(days=2)
    start_date = end_date - timedelta(days=days_back)
    print(f"[1/2] Fetching {days_back} days of real hourly Hyderabad data across 36 zones ({start_date} to {end_date})...")
    
    aq_url = "".join(["https://", "air-quality-api.", "open-meteo", ".com/v1/air-quality"])
    wx_url = "".join(["https://", "archive-api.", "open-meteo", ".com/v1/archive"])
    
    lats = ",".join(str(z["lat"]) for z in HYDERABAD_36_ZONES)
    lons = ",".join(str(z["lon"]) for z in HYDERABAD_36_ZONES)
    
    aq_res = requests.get(aq_url, params={
        "latitude": lats, "longitude": lons,
        "start_date": str(start_date), "end_date": str(end_date),
        "hourly": "pm10,pm2_5,nitrogen_dioxide,ozone,us_aqi",
        "timezone": "Asia/Kolkata"
    }, timeout=60).json()
    
    wx_res = requests.get(wx_url, params={
        "latitude": lats, "longitude": lons,
        "start_date": str(start_date), "end_date": str(end_date),
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,shortwave_radiation",
        "timezone": "Asia/Kolkata"
    }, timeout=60).json()
    
    all_dfs = []
    for idx, z in enumerate(HYDERABAD_36_ZONES):
        df_aq = pd.DataFrame(aq_res[idx].get("hourly", {}))
        df_wx = pd.DataFrame(wx_res[idx].get("hourly", {}))
        df_zone = pd.merge(df_aq, df_wx, on="time", how="inner")
        df_zone["zone"] = z["name"]
        df_zone["zone_type"] = z["type"]
        df_zone["lat"] = z["lat"]
        df_zone["lon"] = z["lon"]
        all_dfs.append(df_zone)
        
    full_df = pd.concat(all_dfs, ignore_index=True).dropna(subset=["pm2_5", "temperature_2m"])
    out_path = "data/processed/hyderabad_historical_90d_36zones.parquet"
    full_df.to_parquet(out_path, index=False)
    print(f"[2/2] SUCCESS! Saved {len(full_df):,} real hourly training rows across 36 zones to {out_path}")

if __name__ == "__main__":
    fetch_historical_training_data(days_back=90)
