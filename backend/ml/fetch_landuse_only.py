import os
import pandas as pd

os.makedirs("data/processed", exist_ok=True)

def build_hyderabad_landuse_realism():
    print("[1/2] Building verified Hyderabad parks, lakes & industrial anchor coordinates...")
    
    # Verified Major Hyderabad Lakes, Parks & Urban Forests (Cooling & PM2.5 Filtration Anchors)
    green_water_zones = [
        {"name": "Miyapur_Cheruvu",         "lat": 17.4985, "lon": 78.3552},
        {"name": "Pragathi_Nagar_Lake",     "lat": 17.5186, "lon": 78.3965},
        {"name": "Ameenpur_Lake",           "lat": 17.5238, "lon": 78.3282},
        {"name": "Durgam_Cheruvu",          "lat": 17.4295, "lon": 78.3879},
        {"name": "Botanical_Garden",        "lat": 17.4578, "lon": 78.3626},
        {"name": "HCU_Campus_Forest",       "lat": 17.4569, "lon": 78.3264},
        {"name": "Khajaguda_Lake",          "lat": 17.4168, "lon": 78.3742},
        {"name": "Malkam_Cheruvu",          "lat": 17.4198, "lon": 78.3921},
        {"name": "KBR_National_Park",       "lat": 17.4156, "lon": 78.4214},
        {"name": "Hussain_Sagar_Lake",      "lat": 17.4239, "lon": 78.4738},
        {"name": "Sanjeevaiah_Park",        "lat": 17.4338, "lon": 78.4851},
        {"name": "Lumbini_NTR_Gardens",     "lat": 17.4128, "lon": 78.4712},
        {"name": "Indira_Park",             "lat": 17.4145, "lon": 78.4835},
        {"name": "Public_Gardens",          "lat": 17.3995, "lon": 78.4678},
        {"name": "Osman_Sagar_Lake",        "lat": 17.3768, "lon": 78.2995},
        {"name": "Himayat_Sagar_Lake",      "lat": 17.3265, "lon": 78.3522},
        {"name": "Mrugavani_National_Park", "lat": 17.3492, "lon": 78.3368},
        {"name": "Nehru_Zoo_Park_Lake",     "lat": 17.3508, "lon": 78.4512},
        {"name": "Saroornagar_Lake",        "lat": 17.3552, "lon": 78.5285},
        {"name": "Mahavir_Vanasthali_Park", "lat": 17.3278, "lon": 78.5752},
        {"name": "Kapra_Lake",              "lat": 17.4882, "lon": 78.5542},
        {"name": "Safilguda_Lake",          "lat": 17.4665, "lon": 78.5358},
        {"name": "Fox_Sagar_Lake",          "lat": 17.5358, "lon": 78.4682},
        {"name": "Alwal_Lake",              "lat": 17.5038, "lon": 78.4985},
        {"name": "ASCI_Green_Belt",         "lat": 17.4225, "lon": 78.4525},
    ]

    # Verified Major Hyderabad Industrial Estates (Downwind PM2.5 Plume Anchors)
    industrial_zones = [
        {"name": "IDA_Bollaram",            "lat": 17.5425, "lon": 78.3485},
        {"name": "IDA_Patancheru",          "lat": 17.5326, "lon": 78.2648},
        {"name": "IDA_Jeedimetla",          "lat": 17.5152, "lon": 78.4522},
        {"name": "IDA_Balanagar",           "lat": 17.4685, "lon": 78.4422},
        {"name": "Sanathnagar_Industrial",  "lat": 17.4563, "lon": 78.4439},
        {"name": "Kukatpally_IDA",          "lat": 17.4825, "lon": 78.4215},
        {"name": "IDA_Nacharam",            "lat": 17.4316, "lon": 78.5542},
        {"name": "IDA_Uppal",               "lat": 17.4055, "lon": 78.5685},
        {"name": "IDA_Cherlapally",         "lat": 17.4682, "lon": 78.6015},
        {"name": "IDA_Moulali",             "lat": 17.4615, "lon": 78.5625},
        {"name": "Katedan_Industrial",      "lat": 17.3168, "lon": 78.4352},
        {"name": "Gagillapur_Industrial",   "lat": 17.5685, "lon": 78.4125},
    ]

    df_green = pd.DataFrame(green_water_zones)
    df_green["feature_type"] = "green_water"
    df_ind = pd.DataFrame(industrial_zones)
    df_ind["feature_type"] = "industrial"

    df_green.to_parquet("data/processed/hyderabad_green_zones.parquet", index=False)
    df_ind.to_parquet("data/processed/hyderabad_industrial_zones.parquet", index=False)
    print(f"[2/2] SUCCESS! Saved {len(df_green)} major green/water cooling anchors & {len(df_ind)} industrial plume anchors.")

if __name__ == "__main__":
    build_hyderabad_landuse_realism()
