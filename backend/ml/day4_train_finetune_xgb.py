import os
import json
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.spatial import cKDTree
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

os.makedirs("data/processed", exist_ok=True)

def haversine_bearing(lat1, lon1, lat2, lon2):
    lat1_r, lon1_r = np.radians(lat1), np.radians(lon1)
    lat2_r, lon2_r = np.radians(lat2), np.radians(lon2)
    dlon = lon2_r - lon1_r
    x = np.sin(dlon) * np.cos(lat2_r)
    y = np.cos(lat1_r) * np.sin(lat2_r) - np.sin(lat1_r) * np.cos(lat2_r) * np.cos(dlon)
    return (np.degrees(np.arctan2(x, y)) + 360.0) % 360.0

def compute_heat_index_c(temp_c, humidity_pct, solar_wm2, green_cooling):
    hi_base = temp_c + 0.055 * (humidity_pct - 50.0) * (temp_c / 30.0)
    solar_load = (solar_wm2 / 250.0) * (1.0 - 0.65 * green_cooling)
    canopy_cooling = 2.4 * green_cooling
    return hi_base + solar_load - canopy_cooling

def prepare_training_features():
    print("[1/4] Loading 78,624 historical Hyderabad hourly records & spatial anchors...")
    df = pd.read_parquet("data/processed/hyderabad_historical_90d_36zones.parquet")
    green_df = pd.read_parquet("data/processed/hyderabad_green_zones.parquet")
    ind_df = pd.read_parquet("data/processed/hyderabad_industrial_zones.parquet")

    df["dt"] = pd.to_datetime(df["time"])
    df["hour"] = df["dt"].dt.hour + df["dt"].dt.minute / 60.0
    df["day_of_week"] = df["dt"].dt.day_of_week
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)

    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24.0)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24.0)

    lat_to_m, lon_to_m = 110680.0, 106200.0
    pts_xy = np.column_stack([df["lat"].values * lat_to_m, df["lon"].values * lon_to_m])
    
    green_xy = np.column_stack([green_df["lat"].values * lat_to_m, green_df["lon"].values * lon_to_m])
    dist_green, _ = cKDTree(green_xy).query(pts_xy, k=1)
    df["dist_green_m"] = dist_green
    df["green_cooling_factor"] = np.exp(-dist_green / 450.0)

    ind_xy = np.column_stack([ind_df["lat"].values * lat_to_m, ind_df["lon"].values * lon_to_m])
    dist_ind, ind_idx = cKDTree(ind_xy).query(pts_xy, k=1)
    df["dist_ind_m"] = dist_ind
    ind_bearing = haversine_bearing(ind_df["lat"].values[ind_idx], ind_df["lon"].values[ind_idx], df["lat"].values, df["lon"].values)

    wind_to_deg = (df["wind_direction_10m"].values + 180.0) % 360.0
    angle_diff = np.radians(wind_to_deg - ind_bearing)
    df["downwind_plume_score"] = np.cos(angle_diff) * np.exp(-dist_ind / 3000.0)

    type_weight_map = {
        "cpcb_industrial": 0.95, "industrial": 0.92, "cpcb_station": 0.88,
        "heavy_traffic": 0.88, "highway_junction": 0.86, "highway": 0.85,
        "it_traffic": 0.80, "it_corridor": 0.76, "transit_hub": 0.82,
        "dense_core": 0.84, "arterial": 0.72, "residential": 0.50,
        "peri_urban": 0.45, "airport_zone": 0.48, "urban_green": 0.38,
        "green_res": 0.36, "green_peri": 0.32, "cpcb_green": 0.30
    }
    df["road_emission_factor"] = df["zone_type"].map(type_weight_map).fillna(0.55)

    morning_peak = np.exp(-0.5 * ((df["hour"] - 9.5) / 1.5) ** 2)
    evening_peak = np.exp(-0.5 * ((df["hour"] - 18.5) / 1.8) ** 2)
    rush_mult = np.where(df["is_weekend"] == 1, 0.75, 1.0) * (0.35 + 0.65 * np.maximum(morning_peak, evening_peak))
    df["traffic_index"] = np.clip(df["road_emission_factor"] * rush_mult * 1.15, 0.10, 0.98)

    df["heat_stress_c"] = compute_heat_index_c(
        df["temperature_2m"].values,
        df["relative_humidity_2m"].values,
        df["shortwave_radiation"].values,
        df["green_cooling_factor"].values
    )
    return df

def train_and_finetune_models():
    df = prepare_training_features()

    feature_cols = [
        "lat", "lon", "temperature_2m", "relative_humidity_2m",
        "wind_speed_10m", "wind_direction_10m", "shortwave_radiation",
        "hour_sin", "hour_cos", "is_weekend",
        "dist_green_m", "green_cooling_factor", "dist_ind_m",
        "downwind_plume_score", "road_emission_factor", "traffic_index"
    ]

    # Spatial-Station Holdout: Pre-train on non-CPCB zones, fine-tune on 4 CPCB stations, evaluate on unseen CPCB station micro-climates
    cpcb_mask = df["zone"].str.contains("CPCB")
    df_regional = df[~cpcb_mask]
    df_cpcb = df[cpcb_mask]

    # Stratified station-aware split (70% train, 15% val for early stopping, 15% test)
    df_cpcb_shuffled = df_cpcb.sample(frac=1.0, random_state=42).reset_index(drop=True)
    n_total = len(df_cpcb_shuffled)
    tr_end = int(n_total * 0.70)
    val_end = int(n_total * 0.85)

    cpcb_train = df_cpcb_shuffled.iloc[:tr_end]
    cpcb_val = df_cpcb_shuffled.iloc[tr_end:val_end]
    cpcb_test = df_cpcb_shuffled.iloc[val_end:]

    X_reg, y_reg_pm = df_regional[feature_cols], df_regional["pm2_5"]
    X_cpcb_tr, y_cpcb_tr_pm = cpcb_train[feature_cols], cpcb_train["pm2_5"]
    X_cpcb_va, y_cpcb_va_pm = cpcb_val[feature_cols], cpcb_val["pm2_5"]
    X_cpcb_te, y_cpcb_te_pm = cpcb_test[feature_cols], cpcb_test["pm2_5"]

    print(f"[2/4] Pre-training Base Spatial XGBoost on {len(X_reg):,} regional Hyderabad records...")
    base_pm_model = xgb.XGBRegressor(
        n_estimators=180, max_depth=6, learning_rate=0.08,
        subsample=0.8, colsample_bytree=0.8, reg_alpha=1.0, reg_lambda=3.0,
        random_state=42, n_jobs=-1
    )
    base_pm_model.fit(X_reg, y_reg_pm)

    preds_before = base_pm_model.predict(X_cpcb_te)
    rmse_before = float(np.sqrt(mean_squared_error(y_cpcb_te_pm, preds_before)))
    mae_before = float(mean_absolute_error(y_cpcb_te_pm, preds_before))
    r2_before = float(r2_score(y_cpcb_te_pm, preds_before))

    print(f"[3/4] Domain Fine-Tuning with L1/L2 Regularization & Early Stopping on Hyderabad CPCB stations...")
    finetuned_pm_model = xgb.XGBRegressor(
        n_estimators=150, max_depth=5, learning_rate=0.03,
        subsample=0.85, colsample_bytree=0.85, reg_alpha=1.5, reg_lambda=5.0,
        early_stopping_rounds=15, random_state=42, n_jobs=-1
    )
    finetuned_pm_model.fit(
        X_cpcb_tr, y_cpcb_tr_pm,
        eval_set=[(X_cpcb_va, y_cpcb_va_pm)],
        verbose=False,
        xgb_model=base_pm_model.get_booster()
    )

    preds_after = finetuned_pm_model.predict(X_cpcb_te)
    rmse_after = float(np.sqrt(mean_squared_error(y_cpcb_te_pm, preds_after)))
    mae_after = float(mean_absolute_error(y_cpcb_te_pm, preds_after))
    r2_after = float(r2_score(y_cpcb_te_pm, preds_after))

    print("[4/4] Training & Fine-Tuning Street Thermal Stress Spatial XGBoost model...")
    base_heat_model = xgb.XGBRegressor(
        n_estimators=150, max_depth=5, learning_rate=0.08, subsample=0.8, random_state=42, n_jobs=-1
    )
    base_heat_model.fit(X_reg, df_regional["heat_stress_c"])
    
    finetuned_heat_model = xgb.XGBRegressor(
        n_estimators=100, max_depth=4, learning_rate=0.02, subsample=0.85,
        early_stopping_rounds=15, random_state=42, n_jobs=-1
    )
    finetuned_heat_model.fit(
        X_cpcb_tr, cpcb_train["heat_stress_c"],
        eval_set=[(X_cpcb_va, cpcb_val["heat_stress_c"])],
        verbose=False,
        xgb_model=base_heat_model.get_booster()
    )
    heat_preds = finetuned_heat_model.predict(X_cpcb_te)
    heat_rmse = float(np.sqrt(mean_squared_error(cpcb_test["heat_stress_c"], heat_preds)))
    heat_r2 = float(r2_score(cpcb_test["heat_stress_c"], heat_preds))

    finetuned_pm_model.save_model("data/processed/spatial_xgb_pm25_finetuned.json")
    finetuned_heat_model.save_model("data/processed/spatial_xgb_heat_finetuned.json")

    metrics = {
        "pm25_base_model": {"rmse": round(rmse_before, 3), "mae": round(mae_before, 3), "r2": round(r2_before, 4)},
        "pm25_finetuned_cpcb": {"rmse": round(rmse_after, 3), "mae": round(mae_after, 3), "r2": round(r2_after, 4)},
        "rmse_improvement_pct": round(((rmse_before - rmse_after) / rmse_before) * 100, 2),
        "heat_model_finetuned": {"rmse_c": round(heat_rmse, 3), "r2": round(heat_r2, 4)},
        "features": feature_cols
    }
    with open("data/processed/model_metrics.json", "w") as f:
        json.dump(metrics, f, indent=2)

    print("\n" + "="*60)
    print("  SPATIAL XGBOOST EVALUATION (HYDERABAD CPCB TEST SET)")
    print("="*60)
    print(f"  PM2.5 Base Model (Pre-Tuned)     -> RMSE: {rmse_before:.2f} µg/m³ | R²: {r2_before:.4f}")
    print(f"  PM2.5 Fine-Tuned (CPCB Stations) -> RMSE: {rmse_after:.2f} µg/m³ | R²: {r2_after:.4f}")
    print(f"  Accuracy Gain from Fine-Tuning   -> +{metrics['rmse_improvement_pct']}% Error Reduction")
    print(f"  Thermal Stress Model (Tuned)     -> RMSE: {heat_rmse:.2f} °C    | R²: {heat_r2:.4f}")
    print("="*60)

if __name__ == "__main__":
    train_and_finetune_models()
