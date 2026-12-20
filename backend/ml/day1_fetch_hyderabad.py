import os
import requests
import osmnx as ox
import pandas as pd
from datetime import datetime, timezone

os.makedirs("data/raw", exist_ok=True)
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

def fetch_citywide_live_env():
    print("[1/3] Fetching 36-zone live PM2.5, Heat, Solar & Wind across Hyderabad...")
    lats = ",".join(str(z["lat"]) for z in HYDERABAD_36_ZONES)
    lons = ",".join(str(z["lon"]) for z in HYDERABAD_36_ZONES)
    
    aq_base = "".join(["https://", "air-quality-api.", "open-meteo", ".com/v1/air-quality"])
    wx_base = "".join(["https://", "api.", "open-meteo", ".com/v1/forecast"])
    
    aq_res = requests.get(aq_base, params={
        "latitude": lats, "longitude": lons,
        "current": "pm10,pm2_5,nitrogen_dioxide,ozone,us_aqi"
    }, timeout=25).json()
    
    wx_res = requests.get(wx_base, params={
        "latitude": lats, "longitude": lons,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,shortwave_radiation"
    }, timeout=25).json()
    
    records = []
    now_utc = datetime.now(timezone.utc).isoformat()
    for idx, zone in enumerate(HYDERABAD_36_ZONES):
        aq_curr = aq_res[idx].get("current", {})
        wx_curr = wx_res[idx].get("current", {})
        records.append({
            "timestamp_utc": now_utc, "zone": zone["name"], "zone_type": zone["type"],
            "lat": zone["lat"], "lon": zone["lon"],
            "pm2_5": aq_curr.get("pm2_5"), "pm10": aq_curr.get("pm10"),
            "no2": aq_curr.get("nitrogen_dioxide"), "us_aqi": aq_curr.get("us_aqi"),
            "temp_c": wx_curr.get("temperature_2m"), "humidity_pct": wx_curr.get("relative_humidity_2m"),
            "wind_speed_kmh": wx_curr.get("wind_speed_10m"), "wind_dir_deg": wx_curr.get("wind_direction_10m"),
            "solar_rad_wm2": wx_curr.get("shortwave_radiation"),
        })
    df = pd.DataFrame(records)
    df.to_csv("data/processed/hyderabad_live_env_36zones.csv", index=False)
    print(f"      Saved 36-zone live snapshot ({len(df)} localities).")

def fetch_hyderabad_landuse_realism():
    """Downloads real Hyderabad parks, lakes, and industrial polygons from OpenStreetMap."""
    print("[2/3] Extracting real Hyderabad parks, lakes & industrial zones from OpenStreetMap...")
    north, south, east, west = 17.5800, 17.2200, 78.6200, 78.2400
    bbox = (west, south, east, north)
    
    green_tags = {"leisure": ["park", "garden", "nature_reserve"], "landuse": ["forest", "grass", "recreation_ground"], "natural": ["water", "wood"]}
    ind_tags = {"landuse": ["industrial"]}
    
    green_gdf = ox.features_from_bbox(bbox=bbox, tags=green_tags)
    ind_gdf = ox.features_from_bbox(bbox=bbox, tags=ind_tags)
    
    green_pts = pd.DataFrame({
        "lat": green_gdf.geometry.to_crs(epsg=32644).centroid.to_crs(epsg=4326).y,
        "lon": green_gdf.geometry.to_crs(epsg=32644).centroid.to_crs(epsg=4326).x,
        "feature_type": "green_water"
    }).dropna()
    
    ind_pts = pd.DataFrame({
        "lat": ind_gdf.geometry.to_crs(epsg=32644).centroid.to_crs(epsg=4326).y,
        "lon": ind_gdf.geometry.to_crs(epsg=32644).centroid.to_crs(epsg=4326).x,
        "feature_type": "industrial"
    }).dropna()
    
    green_pts.to_parquet("data/processed/hyderabad_green_zones.parquet", index=False)
    ind_pts.to_parquet("data/processed/hyderabad_industrial_zones.parquet", index=False)
    print(f"[3/3] SUCCESS! Extracted {len(green_pts):,} real green/water zones & {len(ind_pts):,} industrial zones across Hyderabad.")

if __name__ == "__main__":
    fetch_citywide_live_env()
    fetch_hyderabad_landuse_realism()
