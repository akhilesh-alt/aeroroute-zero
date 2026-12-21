import os
import time
import math
import requests
import numpy as np
import pandas as pd
import networkx as nx
import xgboost as xgb
from scipy.spatial import cKDTree
from datetime import datetime

HYDERABAD_36_ZONES = [
    {"name": "Miyapur", "lat": 17.4968, "lon": 78.3614},
    {"name": "Nizampet", "lat": 17.5169, "lon": 78.3816},
    {"name": "Bachupally", "lat": 17.5450, "lon": 78.3850},
    {"name": "Kukatpally_JNTU", "lat": 17.4933, "lon": 78.3914},
    {"name": "Balanagar", "lat": 17.4665, "lon": 78.4422},
    {"name": "Sanathnagar_CPCB", "lat": 17.4563, "lon": 78.4439},
    {"name": "Bollaram_CPCB", "lat": 17.5408, "lon": 78.3485},
    {"name": "Patancheru", "lat": 17.5326, "lon": 78.2648},
    {"name": "Kondapur", "lat": 17.4622, "lon": 78.3568},
    {"name": "Madhapur", "lat": 17.4483, "lon": 78.3915},
    {"name": "HITEC_City", "lat": 17.4435, "lon": 78.3772},
    {"name": "Gachibowli", "lat": 17.4401, "lon": 78.3489},
    {"name": "HCU_CPCB", "lat": 17.4569, "lon": 78.3264},
    {"name": "Financial_Dist", "lat": 17.4116, "lon": 78.3422},
    {"name": "Manikonda", "lat": 17.4015, "lon": 78.3810},
    {"name": "Tolichowki", "lat": 17.3996, "lon": 78.4144},
    {"name": "Mehdipatnam", "lat": 17.3958, "lon": 78.4312},
    {"name": "Banjara_Hills", "lat": 17.4126, "lon": 78.4392},
    {"name": "Jubilee_Hills", "lat": 17.4311, "lon": 78.4112},
    {"name": "Ameerpet", "lat": 17.4375, "lon": 78.4483},
    {"name": "Begumpet", "lat": 17.4447, "lon": 78.4664},
    {"name": "Secunderabad", "lat": 17.4399, "lon": 78.4983},
    {"name": "Kompally", "lat": 17.5436, "lon": 78.4897},
    {"name": "Alwal", "lat": 17.5015, "lon": 78.5085},
    {"name": "Sainikpuri", "lat": 17.4832, "lon": 78.5412},
    {"name": "Tarnaka", "lat": 17.4278, "lon": 78.5326},
    {"name": "Uppal", "lat": 17.4018, "lon": 78.5602},
    {"name": "Nacharam_CPCB", "lat": 17.4316, "lon": 78.5542},
    {"name": "Dilsukhnagar", "lat": 17.3688, "lon": 78.5247},
    {"name": "LB_Nagar", "lat": 17.3457, "lon": 78.5522},
    {"name": "Vanasthalipuram", "lat": 17.3235, "lon": 78.5698},
    {"name": "Charminar", "lat": 17.3616, "lon": 78.4747},
    {"name": "ZooPark_CPCB", "lat": 17.3497, "lon": 78.4513},
    {"name": "Attapur", "lat": 17.3685, "lon": 78.4265},
    {"name": "Rajendranagar", "lat": 17.3204, "lon": 78.4018},
    {"name": "Shamshabad", "lat": 17.2403, "lon": 78.4294},
]

VEHICLE_MODES = {
    "two_wheeler": {"ventilation_m3_min": 0.025, "cabin_filter": 1.00, "heat_exposure": 1.00, "label": "Two-Wheeler"},
    "pedestrian": {"ventilation_m3_min": 0.028, "cabin_filter": 1.00, "heat_exposure": 1.15, "label": "Pedestrian"},
    "ev_ac_car": {"ventilation_m3_min": 0.012, "cabin_filter": 0.35, "heat_exposure": 0.25, "label": "EV / AC Car"},
}

HEALTH_PROFILES = {
    "balanced": (0.50, 0.30, 0.20),
    "asthmatic": (0.20, 0.70, 0.10),
    "heat_sensitive": (0.25, 0.15, 0.60),
}


class AeroRouteEngine:
    def __init__(self):
        t0 = time.time()
        print("[Engine Init] Loading enriched Hyderabad street network (582k edges) & fine-tuned XGBoost models...")
        self.edges_df = pd.read_parquet("data/processed/hyderabad_edges_enriched.parquet")
        u_coords = self.edges_df[["u", "mid_lat", "mid_lon"]].drop_duplicates("u").rename(columns={"u": "node", "mid_lat": "lat", "mid_lon": "lon"})
        v_coords = self.edges_df[["v", "mid_lat", "mid_lon"]].drop_duplicates("v").rename(columns={"v": "node", "mid_lat": "lat", "mid_lon": "lon"})
        self.nodes_df = pd.concat([u_coords, v_coords]).drop_duplicates("node").reset_index(drop=True)
        lat_to_m, lon_to_m = 110680.0, 106200.0
        self.node_tree = cKDTree(np.column_stack([self.nodes_df["lat"].values * lat_to_m, self.nodes_df["lon"].values * lon_to_m]))
        self.node_lat_map = dict(zip(self.nodes_df["node"], self.nodes_df["lat"]))
        self.node_lon_map = dict(zip(self.nodes_df["node"], self.nodes_df["lon"]))
        self.pm_model = xgb.XGBRegressor()
        self.pm_model.load_model("data/processed/spatial_xgb_pm25_finetuned.json")
        self.heat_model = xgb.XGBRegressor()
        self.heat_model.load_model("data/processed/spatial_xgb_heat_finetuned.json")
        self.live_env_df = None
        self.last_env_fetch = 0.0
        self.refresh_live_environment()
        print(f"[Engine Init] Ready in {time.time() - t0:.2f}s!")

    def refresh_live_environment(self, force=False):
        if not force and self.live_env_df is not None and (time.time() - self.last_env_fetch) < 1800:
            return self.live_env_df
        try:
            lats = ",".join(str(z["lat"]) for z in HYDERABAD_36_ZONES)
            lons = ",".join(str(z["lon"]) for z in HYDERABAD_36_ZONES)
            aq_url = "".join(["https://", "air-quality-api.", "open-meteo", ".com/v1/air-quality"])
            wx_url = "".join(["https://", "api.", "open-meteo", ".com/v1/forecast"])
            aq_res = requests.get(aq_url, params={"latitude": lats, "longitude": lons, "current": "pm10,pm2_5,nitrogen_dioxide,us_aqi"}, timeout=10).json()
            wx_res = requests.get(wx_url, params={"latitude": lats, "longitude": lons, "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,shortwave_radiation"}, timeout=10).json()
            rows = list()
            for idx, z in enumerate(HYDERABAD_36_ZONES):
                aq_c = aq_res[idx].get("current", {})
                wx_c = wx_res[idx].get("current", {})
                rows.append({
                    "zone": z["name"], "pm2_5_live": aq_c.get("pm2_5", 35.0), "us_aqi_live": aq_c.get("us_aqi", 110),
                    "temperature_2m": wx_c.get("temperature_2m", 28.0), "relative_humidity_2m": wx_c.get("relative_humidity_2m", 55.0),
                    "wind_speed_10m": wx_c.get("wind_speed_10m", 8.0), "wind_direction_10m": wx_c.get("wind_direction_10m", 60.0),
                    "shortwave_radiation": wx_c.get("shortwave_radiation", 250.0),
                })
            self.live_env_df = pd.DataFrame(rows)
            self.last_env_fetch = time.time()
        except Exception as e:
            print(f"[Live Env Warning] Using local cached snapshot ({e})")
            fallback = pd.read_csv("data/processed/hyderabad_live_env_36zones.csv")
            self.live_env_df = fallback.rename(columns={
                "pm2_5": "pm2_5_live", "us_aqi": "us_aqi_live", "temp_c": "temperature_2m",
                "humidity_pct": "relative_humidity_2m", "wind_speed_kmh": "wind_speed_10m",
                "wind_dir_deg": "wind_direction_10m", "solar_rad_wm2": "shortwave_radiation"
            })
        return self.live_env_df

    def _fetch_tomtom_corridor_incidents(self, min_lat, min_lon, max_lat, max_lon):
        api_key = os.getenv("TOMTOM_API_KEY", "").strip()
        if not api_key:
            return list()
        try:
            url = "".join(["https://", "api.", "tomtom", ".com/traffic/services/5/incidentDetails"])
            params = {"key": api_key, "bbox": f"{min_lon},{min_lat},{max_lon},{max_lat}", "fields": "{incidents{geometry{coordinates},properties{iconCategory,magnitudeOfDelay}}}"}
            res = requests.get(url, params=params, timeout=5).json()
            incidents = list()
            for inc in res.get("incidents", list()):
                coords = inc.get("geometry", {}).get("coordinates", list())
                if coords and isinstance(coords[0], list):
                    lon, lat = coords[0][0], coords[0][1]
                    incidents.append({"lat": lat, "lon": lon, "severity": 0.95})
            return incidents
        except Exception:
            return list()

    def snap_to_nearest_node(self, lat, lon):
        lat_to_m, lon_to_m = 110680.0, 106200.0
        _, idx = self.node_tree.query([lat * lat_to_m, lon * lon_to_m], k=1)
        return int(self.nodes_df.iloc[idx]["node"])

    def compute_dual_routes(self, orig_lat, orig_lon, dest_lat, dest_lon, profile="balanced", vehicle="two_wheeler", hazard_pins=None):
        t_start = time.time()
        hazard_pins = hazard_pins if hazard_pins is not None else list()
        env_df = self.refresh_live_environment()
        buf = 0.035
        min_lat, max_lat = min(orig_lat, dest_lat) - buf, max(orig_lat, dest_lat) + buf
        min_lon, max_lon = min(orig_lon, dest_lon) - buf, max(orig_lon, dest_lon) + buf

        corridor = self.edges_df[
            (self.edges_df["mid_lat"] >= min_lat) & (self.edges_df["mid_lat"] <= max_lat) &
            (self.edges_df["mid_lon"] >= min_lon) & (self.edges_df["mid_lon"] <= max_lon)
        ].copy()
        corridor = corridor.merge(env_df, left_on="nearest_zone", right_on="zone", how="left")

        now_ist = datetime.now()
        hour_float = now_ist.hour + now_ist.minute / 60.0
        is_weekend = int(now_ist.weekday() >= 5)
        corridor["hour_sin"] = np.sin(2 * np.pi * hour_float / 24.0)
        corridor["hour_cos"] = np.cos(2 * np.pi * hour_float / 24.0)
        corridor["is_weekend"] = is_weekend

        morning_peak = np.exp(-0.5 * ((hour_float - 9.5) / 1.5) ** 2)
        evening_peak = np.exp(-0.5 * ((hour_float - 18.5) / 1.8) ** 2)
        rush_mult = (0.75 if is_weekend else 1.0) * (0.35 + 0.65 * max(morning_peak, evening_peak))
        corridor["traffic_index"] = np.clip(corridor["road_emission_factor"].values * rush_mult * 1.18, 0.10, 0.98)

        tomtom_pins = self._fetch_tomtom_corridor_incidents(min_lat, min_lon, max_lat, max_lon)
        all_pins = hazard_pins + [{"lat": p["lat"], "lon": p["lon"], "type": "traffic", "radius_m": 450} for p in tomtom_pins]

        pin_pm_penalty = np.zeros(len(corridor))
        if all_pins:
            lat_to_m, lon_to_m = 110680.0, 106200.0
            road_xy = np.column_stack([corridor["mid_lat"].values * lat_to_m, corridor["mid_lon"].values * lon_to_m])
            for pin in all_pins:
                p_xy = np.array([[pin["lat"] * lat_to_m, pin["lon"] * lon_to_m]])
                dists = np.linalg.norm(road_xy - p_xy, axis=1)
                rad = pin.get("radius_m", 500.0)
                mask = dists <= rad
                decay = np.exp(-dists[mask] / (rad * 0.6))
                corridor.loc[corridor.index[mask], "traffic_index"] = np.maximum(corridor.loc[corridor.index[mask], "traffic_index"], 0.92 * decay)
                pin_pm_penalty[mask] += 55.0 * decay

        wind_to_deg = (corridor["wind_direction_10m"].values + 180.0) % 360.0
        angle_diff = np.radians(wind_to_deg - corridor["ind_bearing_deg"].values)
        corridor["downwind_plume_score"] = np.cos(angle_diff) * np.exp(-corridor["dist_ind_m"].values / 3000.0)

        feature_cols = [
            "mid_lat", "mid_lon", "temperature_2m", "relative_humidity_2m",
            "wind_speed_10m", "wind_direction_10m", "shortwave_radiation",
            "hour_sin", "hour_cos", "is_weekend",
            "dist_green_m", "green_cooling_factor", "dist_ind_m",
            "downwind_plume_score", "road_emission_factor", "traffic_index"
        ]
        X_live = corridor[feature_cols].rename(columns={"mid_lat": "lat", "mid_lon": "lon"})

        pred_pm25 = self.pm_model.predict(X_live)
        street_pm25 = (
            0.55 * corridor["pm2_5_live"].values + 0.45 * pred_pm25 +
            14.0 * corridor["road_emission_factor"].values * corridor["traffic_index"].values -
            6.5 * corridor["green_cooling_factor"].values + pin_pm_penalty
        )
        corridor["pred_pm25"] = np.clip(street_pm25, 8.0, 350.0)

        pred_heat = self.heat_model.predict(X_live)
        asphalt_heat_boost = (corridor["shortwave_radiation"].values / 350.0) * corridor["road_emission_factor"].values * (1.0 - corridor["green_cooling_factor"].values)
        corridor["pred_heat_c"] = pred_heat + asphalt_heat_boost

        veh = VEHICLE_MODES.get(vehicle, VEHICLE_MODES["two_wheeler"])
        w_time, w_pm, w_heat = HEALTH_PROFILES.get(profile, HEALTH_PROFILES["balanced"])

        actual_time_s = corridor["travel_time"].values / (1.0 - 0.55 * corridor["traffic_index"].values)
        corridor["actual_time_s"] = actual_time_s
        inhaled_pm_ug = corridor["pred_pm25"].values * veh["ventilation_m3_min"] * veh["cabin_filter"] * (actual_time_s / 60.0)
        corridor["inhaled_pm_ug"] = inhaled_pm_ug

        norm_time = actual_time_s / (np.mean(actual_time_s) + 1e-6)
        norm_pm = inhaled_pm_ug / (np.mean(inhaled_pm_ug) + 1e-6)
        heat_excess = np.maximum(0.0, corridor["pred_heat_c"].values - 22.0) * veh["heat_exposure"]
        norm_heat = (heat_excess * actual_time_s) / (np.mean(heat_excess * actual_time_s) + 1e-6)
        corridor["pareto_cost"] = w_time * norm_time + w_pm * norm_pm + w_heat * norm_heat

        G_sub = nx.DiGraph()
        for row in corridor.itertuples(index=False):
            u, v = int(row.u), int(row.v)
            if G_sub.has_edge(u, v) and G_sub[u][v]["actual_time_s"] <= row.actual_time_s:
                continue
            G_sub.add_edge(
                u, v, actual_time_s=float(row.actual_time_s), pareto_cost=float(row.pareto_cost),
                length_m=float(row.length), pred_pm25=float(row.pred_pm25), inhaled_pm_ug=float(row.inhaled_pm_ug),
                pred_heat_c=float(row.pred_heat_c), traffic_index=float(row.traffic_index), name=str(row.name)
            )

        orig_node = self.snap_to_nearest_node(orig_lat, orig_lon)
        dest_node = self.snap_to_nearest_node(dest_lat, dest_lon)

        def heuristic(a, b):
            d_lat = (self.node_lat_map.get(a, orig_lat) - self.node_lat_map.get(b, dest_lat)) * 110680.0
            d_lon = (self.node_lon_map.get(a, orig_lon) - self.node_lon_map.get(b, dest_lon)) * 106200.0
            return math.hypot(d_lat, d_lon) / 16.67

        baseline_nodes = nx.astar_path(G_sub, orig_node, dest_node, heuristic=heuristic, weight="actual_time_s")
        pareto_nodes = nx.astar_path(G_sub, orig_node, dest_node, weight="pareto_cost")

        def summarize_path(node_list):
            tot_dist_m, tot_time_s, tot_inhaled_ug, weighted_pm, weighted_heat = 0.0, 0.0, 0.0, 0.0, 0.0
            coords = list()
            for i in range(len(node_list) - 1):
                u, v = node_list[i], node_list[i + 1]
                edge = G_sub[u][v]
                tot_dist_m += edge["length_m"]
                tot_time_s += edge["actual_time_s"]
                tot_inhaled_ug += edge["inhaled_pm_ug"]
                weighted_pm += edge["pred_pm25"] * edge["actual_time_s"]
                weighted_heat += edge["pred_heat_c"] * edge["actual_time_s"]
                coords.append([self.node_lat_map[u], self.node_lon_map[u]])
            coords.append([self.node_lat_map[node_list[-1]], self.node_lon_map[node_list[-1]]])
            return {
                "distance_km": round(tot_dist_m / 1000.0, 2),
                "duration_min": round(tot_time_s / 60.0, 1),
                "inhaled_pm25_ug": round(tot_inhaled_ug, 2),
                "avg_pm25_ugm3": round(weighted_pm / max(tot_time_s, 1.0), 1),
                "avg_heat_c": round(weighted_heat / max(tot_time_s, 1.0), 1),
                "coordinates": coords
            }

        base_stats = summarize_path(baseline_nodes)
        pareto_stats = summarize_path(pareto_nodes)
        pm_saved_pct = round(((base_stats["inhaled_pm25_ug"] - pareto_stats["inhaled_pm25_ug"]) / max(base_stats["inhaled_pm25_ug"], 0.01)) * 100, 1)
        heat_diff_c = round(base_stats["avg_heat_c"] - pareto_stats["avg_heat_c"], 2)
        time_diff_min = round(pareto_stats["duration_min"] - base_stats["duration_min"], 1)

        return {
            "compute_ms": round((time.time() - t_start) * 1000, 1),
            "profile": profile,
            "vehicle": veh["label"],
            "baseline_fastest": base_stats,
            "aeroroute_pareto": pareto_stats,
            "savings": {
                "inhaled_pm25_saved_pct": pm_saved_pct,
                "thermal_cooling_c": heat_diff_c,
                "time_tradeoff_min": time_diff_min
            }
        }


if __name__ == "__main__":
    engine = AeroRouteEngine()
    print("\n" + "=" * 72)
    print("  LIVE ROUTE TEST 1: NIZAMPET -> HITEC CITY (Asthmatic Two-Wheeler)")
    print("=" * 72)
    res1 = engine.compute_dual_routes(17.5169, 78.3816, 17.4435, 78.3772, profile="asthmatic", vehicle="two_wheeler")
    print(f"  Computed in {res1['compute_ms']} ms")
    print(f"  [RED BASELINE]  Dist: {res1['baseline_fastest']['distance_km']} km | Time: {res1['baseline_fastest']['duration_min']} min | Inhaled PM2.5: {res1['baseline_fastest']['inhaled_pm25_ug']} ug | Avg Heat: {res1['baseline_fastest']['avg_heat_c']} C")
    print(f"  [GREEN PARETO]  Dist: {res1['aeroroute_pareto']['distance_km']} km | Time: {res1['aeroroute_pareto']['duration_min']} min | Inhaled PM2.5: {res1['aeroroute_pareto']['inhaled_pm25_ug']} ug | Avg Heat: {res1['aeroroute_pareto']['avg_heat_c']} C")
    print(f"  [NET BENEFIT]   PM2.5 Saved: {res1['savings']['inhaled_pm25_saved_pct']}% | Cooling: {res1['savings']['thermal_cooling_c']} C | Time Diff: +{res1['savings']['time_tradeoff_min']} min")

    print("\n" + "=" * 72)
    print("  LIVE ROUTE TEST 2: MIYAPUR -> MGBS BUS STAND (Balanced Two-Wheeler)")
    print("=" * 72)
    res2 = engine.compute_dual_routes(17.4968, 78.3614, 17.3775, 78.4801, profile="balanced", vehicle="two_wheeler")
    print(f"  Computed in {res2['compute_ms']} ms")
    print(f"  [RED BASELINE]  Dist: {res2['baseline_fastest']['distance_km']} km | Time: {res2['baseline_fastest']['duration_min']} min | Inhaled PM2.5: {res2['baseline_fastest']['inhaled_pm25_ug']} ug | Avg Heat: {res2['baseline_fastest']['avg_heat_c']} C")
    print(f"  [GREEN PARETO]  Dist: {res2['aeroroute_pareto']['distance_km']} km | Time: {res2['aeroroute_pareto']['duration_min']} min | Inhaled PM2.5: {res2['aeroroute_pareto']['inhaled_pm25_ug']} ug | Avg Heat: {res2['aeroroute_pareto']['avg_heat_c']} C")
    print(f"  [NET BENEFIT]   PM2.5 Saved: {res2['savings']['inhaled_pm25_saved_pct']}% | Cooling: {res2['savings']['thermal_cooling_c']} C | Time Diff: +{res2['savings']['time_tradeoff_min']} min")
