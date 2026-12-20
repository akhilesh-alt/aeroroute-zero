import os
import requests
import pandas as pd
from datetime import datetime, timezone

os.makedirs("data/raw", exist_ok=True)
os.makedirs("data/processed", exist_ok=True)

HYDERABAD_ZONES = [
    {"name": "Miyapur",           "lat": 17.4968, "lon": 78.3614},
    {"name": "Nizampet",          "lat": 17.5169, "lon": 78.3816},
    {"name": "Sanathnagar_CPCB",  "lat": 17.4563, "lon": 78.4439},
    {"name": "Bollaram_CPCB",     "lat": 17.5408, "lon": 78.3485},
    {"name": "HITEC_City",        "lat": 17.4435, "lon": 78.3772},
    {"name": "Gachibowli_HCU",    "lat": 17.4569, "lon": 78.3264},
    {"name": "Banjara_Hills",     "lat": 17.4126, "lon": 78.4392},
    {"name": "Secunderabad",      "lat": 17.4399, "lon": 78.4983},
    {"name": "Uppal_Nacharam",    "lat": 17.4018, "lon": 78.5602},
    {"name": "LB_Nagar",          "lat": 17.3457, "lon": 78.5522},
    {"name": "ZooPark_CPCB",      "lat": 17.3497, "lon": 78.4513},
    {"name": "Shamshabad",        "lat": 17.2403, "lon": 78.4294},
]

def fetch_citywide_live_env():
    """Fetches live hourly AQ + Weather for all 12 Hyderabad zones in a SINGLE batch API call."""
    print("[2/3] Fetching city-wide live PM2.5, Heat, Solar & Wind across 12 Hyderabad zones...")
    
    lats = ",".join(str(z["lat"]) for z in HYDERABAD_ZONES)
    lons = ",".join(str(z["lon"]) for z in HYDERABAD_ZONES)
    
    aq_base = "".join(["https://", "air-quality-api.", "open-meteo", ".com/v1/air-quality"])
    wx_base = "".join(["https://", "api.", "open-meteo", ".com/v1/forecast"])
    
    aq_params = {
        "latitude": lats,
        "longitude": lons,
        "current": "pm10,pm2_5,nitrogen_dioxide,ozone,us_aqi"
    }
    wx_params = {
        "latitude": lats,
        "longitude": lons,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,shortwave_radiation"
    }
    
    aq_res = requests.get(aq_base, params=aq_params, timeout=20).json()
    wx_res = requests.get(wx_base, params=wx_params, timeout=20).json()
    
    records = []
    now_utc = datetime.now(timezone.utc).isoformat()
    
    for idx, zone in enumerate(HYDERABAD_ZONES):
        aq_curr = aq_res[idx].get("current", {})
        wx_curr = wx_res[idx].get("current", {})
        
        records.append({
            "timestamp_utc": now_utc,
            "zone": zone["name"],
            "lat": zone["lat"],
            "lon": zone["lon"],
            "pm2_5": aq_curr.get("pm2_5"),
            "pm10": aq_curr.get("pm10"),
            "no2": aq_curr.get("nitrogen_dioxide"),
            "us_aqi": aq_curr.get("us_aqi"),
            "temp_c": wx_curr.get("temperature_2m"),
            "humidity_pct": wx_curr.get("relative_humidity_2m"),
            "wind_speed_kmh": wx_curr.get("wind_speed_10m"),
            "wind_dir_deg": wx_curr.get("wind_direction_10m"),
            "solar_rad_wm2": wx_curr.get("shortwave_radiation"),
        })
        
    df = pd.DataFrame(records)
    csv_path = "data/processed/hyderabad_live_env.csv"
    df.to_csv(csv_path, index=False)
    print(f"[3/3] Saved 12-zone city-wide environmental snapshot to {csv_path}:\n")
    print(df[["zone", "pm2_5", "us_aqi", "temp_c", "wind_speed_kmh", "wind_dir_deg"]].to_string(index=False))

if __name__ == "__main__":
    fetch_citywide_live_env()
