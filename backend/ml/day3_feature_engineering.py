import os
import numpy as np
import pandas as pd
import osmnx as ox
from scipy.spatial import cKDTree
from datetime import datetime

os.makedirs("data/processed", exist_ok=True)

def haversine_bearing(lat1, lon1, lat2, lon2):
    """Vectorized compass bearing (0-360 deg) from source (lat1,lon1) to road (lat2,lon2)."""
    lat1_r, lon1_r = np.radians(lat1), np.radians(lon1)
    lat2_r, lon2_r = np.radians(lat2), np.radians(lon2)
    dlon = lon2_r - lon1_r
    x = np.sin(dlon) * np.cos(lat2_r)
    y = np.cos(lat1_r) * np.sin(lat2_r) - np.sin(lat1_r) * np.cos(lat2_r) * np.cos(dlon)
    return (np.degrees(np.arctan2(x, y)) + 360.0) % 360.0

def build_street_spatial_features():
    print("[1/4] Loading full Hyderabad road graph & spatial anchor datasets...")
    G = ox.load_graphml("data/raw/hyderabad_full.graphml")
    nodes_gdf, edges_gdf = ox.graph_to_gdfs(G)
    
    zones_df = pd.read_csv("data/processed/hyderabad_live_env_36zones.csv")
    green_df = pd.read_parquet("data/processed/hyderabad_green_zones.parquet")
    ind_df = pd.read_parquet("data/processed/hyderabad_industrial_zones.parquet")

    node_coords = nodes_gdf[["y", "x"]].to_dict("index")
    edges = edges_gdf.reset_index()
    
    print(f"[2/4] Computing spatial midpoints & KDTree distances for {len(edges):,} road segments...")
    u_lat = edges["u"].map(lambda n: node_coords[n]["y"]).values
    u_lon = edges["u"].map(lambda n: node_coords[n]["x"]).values
    v_lat = edges["v"].map(lambda n: node_coords[n]["y"]).values
    v_lon = edges["v"].map(lambda n: node_coords[n]["x"]).values
    
    mid_lat = 0.5 * (u_lat + v_lat)
    mid_lon = 0.5 * (u_lon + v_lon)
    edges["mid_lat"] = mid_lat
    edges["mid_lon"] = mid_lon

    lat_to_m = 110680.0
    lon_to_m = 106200.0
    road_xy = np.column_stack([mid_lat * lat_to_m, mid_lon * lon_to_m])

    # 1. Nearest Hyderabad Zone (out of 36)
    zone_xy = np.column_stack([zones_df["lat"].values * lat_to_m, zones_df["lon"].values * lon_to_m])
    _, zone_idx = cKDTree(zone_xy).query(road_xy, k=1)
    edges["nearest_zone"] = zones_df["zone"].values[zone_idx]

    # 2. Distance to nearest Green Park / Lake (Cooling & PM2.5 Filtration)
    green_xy = np.column_stack([green_df["lat"].values * lat_to_m, green_df["lon"].values * lon_to_m])
    dist_green, _ = cKDTree(green_xy).query(road_xy, k=1)
    edges["dist_green_m"] = np.round(dist_green, 1)
    edges["green_cooling_factor"] = np.round(np.exp(-dist_green / 450.0), 4)

    # 3. Distance & Bearing from nearest Industrial Estate
    ind_xy = np.column_stack([ind_df["lat"].values * lat_to_m, ind_df["lon"].values * lon_to_m])
    dist_ind, ind_idx = cKDTree(ind_xy).query(road_xy, k=1)
    edges["dist_ind_m"] = np.round(dist_ind, 1)
    edges["ind_bearing_deg"] = np.round(
        haversine_bearing(ind_df["lat"].values[ind_idx], ind_df["lon"].values[ind_idx], mid_lat, mid_lon), 1
    )

    print("[3/4] Encoding road hierarchy & Dual-Mode Traffic baseline (OSM + Rush-Hour prior)...")
    hw_str = edges["highway"].astype(str).str.lower()
    
    road_weight = np.full(len(edges), 0.35)
    road_weight = np.where(hw_str.str.contains("tertiary"), 0.55, road_weight)
    road_weight = np.where(hw_str.str.contains("secondary"), 0.72, road_weight)
    road_weight = np.where(hw_str.str.contains("primary"), 0.88, road_weight)
    road_weight = np.where(hw_str.str.contains("trunk|motorway"), 1.00, road_weight)
    edges["road_emission_factor"] = road_weight

    now_ist = datetime.now()
    hour_float = now_ist.hour + now_ist.minute / 60.0
    is_weekend = now_ist.weekday() >= 5
    
    morning_peak = np.exp(-0.5 * ((hour_float - 9.5) / 1.5) ** 2)
    evening_peak = np.exp(-0.5 * ((hour_float - 18.5) / 1.8) ** 2)
    rush_multiplier = (0.75 if is_weekend else 1.0) * (0.35 + 0.65 * max(morning_peak, evening_peak))
    
    traffic_idx = np.clip(road_weight * rush_multiplier * 1.15, 0.10, 0.98)
    edges["traffic_index"] = np.round(traffic_idx, 3)
    edges["traffic_color"] = np.where(
        traffic_idx > 0.70, "red",
        np.where(traffic_idx > 0.42, "amber", "green")
    )

    keep_cols = [
        "u", "v", "key", "osmid", "name", "highway", "length", "speed_kph", "travel_time",
        "mid_lat", "mid_lon", "nearest_zone", "dist_green_m", "green_cooling_factor",
        "dist_ind_m", "ind_bearing_deg", "road_emission_factor", "traffic_index", "traffic_color"
    ]
    available = [c for c in keep_cols if c in edges.columns]
    out_edges = edges[available].copy()
    for c in ["osmid", "name", "highway"]:
        if c in out_edges.columns:
            out_edges[c] = out_edges[c].astype(str)

    out_path = "data/processed/hyderabad_edges_enriched.parquet"
    out_edges.to_parquet(out_path, index=False)
    print(f"[4/4] SUCCESS! Enriched {len(out_edges):,} Hyderabad road segments saved to {out_path}")
    print("\nDual-Mode Traffic Baseline Breakdown Right Now:")
    print(out_edges["traffic_color"].value_counts().to_string())

if __name__ == "__main__":
    build_street_spatial_features()
