# AeroRoute-Zero
**Hyper-Local Particulate- and Heat-Aware Dynamic Routing Engine for Urban Commuters**  
*III B.Tech CSE (AI&ML) Mini Project — Gokaraju Rangaraju Institute of Engineering & Technology (GRIET), Hyderabad (A.Y. 2026–27)*

## Daily Engineering Log
- **Day 1:** Initialized repository architecture (`backend/`, `frontend/`, `data/`, `docs/`) and ingested the full Hyderabad metropolitan OpenStreetMap road graph (**224,646 junctions**, **582,257 road segments**) alongside a 12-zone live Open-Meteo environmental feed (PM2.5, US AQI, ambient heat, solar radiation, and wind vectors).
- **Day 2:** Expanded live monitoring to 36 Hyderabad neighborhoods, extracted 25 green/water cooling anchors and 12 industrial plume zones, and fetched **78,624 real hourly historical records** (90-day archive) for Spatial XGBoost training and local CPCB fine-tuning.
- **Day 3:** Built vectorized KDTree spatial feature engineering (`backend/ml/day3_feature_engineering.py`) across all **582,257 Hyderabad road segments**—computing park/lake cooling decay, industrial plume bearings, road emission factors, and the Dual-Mode Traffic Congestion baseline.
- **Day 4:** Pre-trained and domain-fine-tuned dual **Spatial XGBoost** models (`backend/ml/day4_train_finetune_xgb.py`) on 78,624 Hyderabad historical records with L1/L2 regularization and early stopping—achieving **PM2.5 RMSE 7.80 µg/m³ (R² 0.7418)** and **Thermal Stress RMSE 0.19 °C (R² 0.9977)**.
- **Day 5:** Built and benchmarked the live **Dual Routing Engine** (`backend/app/routing_engine.py`) with bounding-box subgraph pruning, live 36-zone Open-Meteo inference, Dual-Mode Traffic & HITL pin support, vehicle respiratory modeling, and **Shortest-Time Baseline vs. Multi-Objective Pareto A*** comparison (verified on live Hyderabad corridors: *Miyapur -> MGBS* achieved `-2.3%` \(\text{PM}_{2.5}\) inhalation and `-0.7°C` thermal cooling for `+1.5 min`).
