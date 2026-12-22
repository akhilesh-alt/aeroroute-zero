import React, { useState, useEffect } from 'react';
import { MapContainer, TileLayer, Polyline, CircleMarker, Circle, Popup, useMap, useMapEvents } from 'react-leaflet';
import {
  Wind, ShieldCheck, Sparkles, Radio, CheckCircle2, RefreshCw, Flame,
  AlertTriangle, Volume2, Navigation, LocateFixed, Trash2, MapPin
} from 'lucide-react';

const TOMTOM_KEY = (import.meta.env.VITE_TOMTOM_API_KEY || '').trim();

const QUICK_SPOTS = [
  { name: 'GRIET College, Bachupally/Nizampet', lat: 17.5203, lon: 78.3674 },
  { name: 'HITEC City (Mindspace)', lat: 17.4435, lon: 78.3772 },
  { name: 'Kukatpally JNTU', lat: 17.4933, lon: 78.3914 },
  { name: 'Gachibowli ORR Junction', lat: 17.4401, lon: 78.3489 },
  { name: 'Secunderabad Station', lat: 17.4399, lon: 78.4983 },
  { name: 'Charminar / Old City', lat: 17.3616, lon: 78.4747 },
  { name: 'Uppal X Roads', lat: 17.4018, lon: 78.5602 },
];

function FitRouteBounds({ baseCoords, paretoCoords, lockBounds }) {
  const map = useMap();
  useEffect(() => {
    if (!lockBounds) return;
    const all = [...(baseCoords || []), ...(paretoCoords || [])];
    if (all.length > 1) map.fitBounds(all, { padding: [45, 45] });
  }, [baseCoords, paretoCoords, lockBounds, map]);
  return null;
}

function MapClickHandler({ mapClickMode, onDropHazard, onSetPoint }) {
  useMapEvents({
    click(e) {
      if (mapClickMode === 'hazard') onDropHazard(e.latlng.lat, e.latlng.lng);
      else if (mapClickMode === 'origin') onSetPoint('origin', e.latlng.lat, e.latlng.lng);
      else if (mapClickMode === 'dest') onSetPoint('dest', e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

export default function App() {
  const [origin, setOrigin] = useState(QUICK_SPOTS[0]);
  const [dest, setDest] = useState(QUICK_SPOTS[1]);
  const [origQuery, setOrigQuery] = useState(QUICK_SPOTS[0].name);
  const [destQuery, setDestQuery] = useState(QUICK_SPOTS[1].name);
  const [origResults, setOrigResults] = useState([]);
  const [destResults, setDestResults] = useState([]);
  const [gpsStatus, setGpsStatus] = useState('');
  const [mapStyle, setMapStyle] = useState('street');
  const [showLiveTraffic, setShowLiveTraffic] = useState(true);
  const [profile, setProfile] = useState('asthmatic');
  const [vehicle, setVehicle] = useState('two_wheeler');
  const [useCustomWeights, setUseCustomWeights] = useState(false);
  const [weights, setWeights] = useState({ w_time: 0.20, w_pm: 0.60, w_heat: 0.20 });
  const [mapClickMode, setMapClickMode] = useState('none');
  const [hazardType, setHazardType] = useState('construction_dust');
  const [voiceAlert, setVoiceAlert] = useState('');
  const [activeStepIdx, setActiveStepIdx] = useState(0);
  const [showZones, setShowZones] = useState(true);
  const [layerMetric, setLayerMetric] = useState('pm25');
  const [lockBounds, setLockBounds] = useState(true);
  const [routeData, setRouteData] = useState(null);
  const [liveLayers, setLiveLayers] = useState({ zones: [], hazard_pins: [], traffic_mode: '' });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const speakText = (text) => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.rate = 1.05;
      window.speechSynthesis.speak(u);
    }
  };

  const searchHyderabadPlace = async (query, target) => {
    if (target === 'origin') setOrigQuery(query);
    else setDestQuery(query);
    if (query.trim().length < 2) {
      target === 'origin' ? setOrigResults([]) : setDestResults([]);
      return;
    }
    try {
      if (TOMTOM_KEY) {
        const ttBase = ['https://', 'api.tomtom.', 'com/search/2/search/'].join('');
        const url = `${ttBase}${encodeURIComponent(query)}.json?key=${TOMTOM_KEY}&lat=17.44&lon=78.42&radius=40000&countrySet=IN&limit=6`;
        const res = await fetch(url);
        const data = await res.json();
        const mapped = (data.results || []).map((r) => {
          const poi = r.poi?.name;
          const addr = r.address?.freeformAddress || '';
          const label = poi && !addr.toLowerCase().startsWith(poi.toLowerCase()) ? `${poi}, ${addr}` : (addr || poi || query);
          return { name: label, lat: r.position.lat, lon: r.position.lon };
        });
        target === 'origin' ? setOrigResults(mapped) : setDestResults(mapped);
      } else {
        const apiBase = ['https://', 'photon.', 'komoot.', 'io/api/'].join('');
        const res = await fetch(`${apiBase}?q=${encodeURIComponent(query + ' Hyderabad')}&lat=17.44&lon=78.42&limit=5`);
        const data = await res.json();
        const mapped = (data.features || []).map((f) => {
          const p = f.properties || {};
          const label = [p.name, p.street, p.suburb || p.district, p.city].filter(Boolean).slice(0, 3).join(', ');
          return { name: label || query, lat: f.geometry.coordinates[1], lon: f.geometry.coordinates[0] };
        });
        target === 'origin' ? setOrigResults(mapped) : setDestResults(mapped);
      }
    } catch (e) { console.error(e); }
  };

  const detectUserGPS = () => {
    if (!navigator.geolocation) {
      setGpsStatus('GPS not supported');
      return;
    }
    setGpsStatus('Detecting GPS & resolving address...');
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(5));
        const lon = Number(pos.coords.longitude.toFixed(5));
        let label = `My Location (${lat}, ${lon})`;
        try {
          if (TOMTOM_KEY) {
            const revBase = ['https://', 'api.tomtom.', 'com/search/2/reverseGeocode/'].join('');
            const res = await fetch(`${revBase}${lat},${lon}.json?key=${TOMTOM_KEY}`);
            const data = await res.json();
            const addr = data.addresses?.[0]?.address?.freeformAddress;
            if (addr) label = `${addr} (Live GPS)`;
          }
        } catch (e) { console.error(e); }
        setOrigin({ name: label, lat, lon });
        setOrigQuery(label);
        setOrigResults([]);
        setGpsStatus('GPS & address locked!');
        setTimeout(() => setGpsStatus(''), 3000);
      },
      () => {
        const fallback = QUICK_SPOTS[0];
        setOrigin(fallback);
        setOrigQuery(fallback.name);
        setGpsStatus('Snapped to GRIET Campus');
        setTimeout(() => setGpsStatus(''), 3500);
      },
      { enableHighAccuracy: true, timeout: 6000 }
    );
  };

  const fetchLiveLayers = async () => {
    try {
      const res = await fetch('/api/live-layers');
      if (res.ok) setLiveLayers(await res.json());
    } catch (e) { console.error(e); }
  };

  const computeRoute = async (shouldFit = true, customOrig = origin, customDest = dest) => {
    setLoading(true);
    setError('');
    setLockBounds(shouldFit);
    setActiveStepIdx(0);
    try {
      const payload = {
        origin_lat: customOrig.lat, origin_lon: customOrig.lon,
        dest_lat: customDest.lat, dest_lon: customDest.lon,
        profile, vehicle,
      };
      if (useCustomWeights) payload.custom_weights = weights;
      const res = await fetch('/api/route', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error((await res.json()).detail || 'Route calculation failed');
      setRouteData(await res.json());
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDropHazard = async (lat, lon) => {
    setMapClickMode('none');
    try {
      const res = await fetch('/api/report-hazard', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lat, lon, hazard_type: hazardType, severity: 1.5 }),
      });
      if (res.ok) {
        const d = await res.json();
        setVoiceAlert(`Hazard pinned (${hazardType.replace('_', ' ')}). Rerouted around ${d.affected_road_segments} road segments.`);
        speakText('Hazard reported ahead. Recalculating cleanest bypass route.');
        await fetchLiveLayers();
        await computeRoute(false);
      }
    } catch (e) { console.error(e); }
  };

  const handleClearHazards = async () => {
    await fetch('/api/hazards', { method: 'DELETE' });
    setVoiceAlert('');
    await fetchLiveLayers();
    await computeRoute(false);
  };

  const handleSimulateMissedTurn = async () => {
    if (!routeData?.aeroroute_pareto?.coordinates?.length) return;
    const coords = routeData.aeroroute_pareto.coordinates;
    const mid = coords[Math.floor(coords.length * 0.35)] || coords[0];
    setLoading(true);
    try {
      const res = await fetch('/api/reroute', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_lat: mid[0] + 0.0018, current_lon: mid[1] + 0.0018, heading_deg: 145,
          dest_lat: dest.lat, dest_lon: dest.lon,
          profile, vehicle, active_polyline: coords,
          custom_weights: useCustomWeights ? weights : null,
        }),
      });
      const updated = await res.json();
      if (updated.rerouted) {
        setRouteData(updated);
        setVoiceAlert(`${updated.voice_alert} (${updated.deviation_m}m off route)`);
        speakText(updated.voice_alert);
      }
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  };

  const handleSetPoint = (target, lat, lon) => {
    setMapClickMode('none');
    const pt = { name: `Pinned (${lat.toFixed(4)}, ${lon.toFixed(4)})`, lat, lon };
    if (target === 'origin') {
      setOrigin(pt); setOrigQuery(pt.name);
      computeRoute(true, pt, dest);
    } else {
      setDest(pt); setDestQuery(pt.name);
      computeRoute(true, origin, pt);
    }
  };

  useEffect(() => { fetchLiveLayers(); computeRoute(true); }, []);

  const getZoneColor = (z) => {
    if (layerMetric === 'pm25') {
      const pm = z.pm2_5_live || 30;
      return pm > 90 ? '#ef4444' : pm > 55 ? '#f97316' : pm > 35 ? '#eab308' : '#10b981';
    }
    const t = z.temperature_2m || 28;
    return t > 36 ? '#dc2626' : t > 32 ? '#f97316' : t > 28 ? '#eab308' : '#0ea5e9';
  };

  const prov = routeData?.realtime_provenance;
  const esriStreetUrl = ['https://', 'server.arcgisonline.', 'com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}'].join('');
  const esriSatUrl = ['https://', 'server.arcgisonline.', 'com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'].join('');
  const cartoCleanUrl = ['https://', '{s}.basemaps.cartocdn.', 'com/rastertiles/voyager/{z}/{x}/{y}{r}.png'].join('');
  const tomtomTrafficUrl = ['https://', 'api.tomtom.', 'com/traffic/map/4/tile/flow/relative0/{z}/{x}/{y}.png?key=', TOMTOM_KEY].join('');

  return (
    <div className="flex flex-col h-screen bg-slate-950 text-slate-100 font-sans overflow-hidden">
      <header className="flex flex-wrap items-center justify-between px-5 py-2.5 bg-slate-900 border-b border-slate-800 gap-3">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-emerald-500/15 border border-emerald-500/40 rounded-xl">
            <Wind className="w-6 h-6 text-emerald-400" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-white flex items-center gap-2">
              AeroRoute-Zero
              <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                Hybrid Map + 582k OSM Pareto Engine
              </span>
            </h1>
            <p className="text-xs text-slate-400">TomTom Live Traffic + Spatial XGBoost PM2.5 & Heat Routing</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-emerald-300">
            <Radio className="w-3.5 h-3.5 animate-pulse" /> Open-Meteo 36 Zones: Live
          </span>
          <span className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-slate-300">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> CPCB Anchors: {prov?.cpcb_ground_stations_active ?? 0}/6
          </span>
          <span className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-amber-300">
            <Flame className="w-3.5 h-3.5" /> Solar: {prov?.solar_elevation_deg ?? '--'}°
          </span>
          {routeData && (
            <span className="px-2.5 py-1 rounded-lg bg-indigo-950/70 border border-indigo-700/60 text-indigo-300 font-mono">
              {routeData.compute_ms} ms
            </span>
          )}
        </div>
      </header>

      <div className="flex flex-1 overflow-hidden">
        <aside className="w-[435px] bg-slate-900/95 border-r border-slate-800 overflow-y-auto p-4 space-y-3.5">
          <div className="p-3.5 rounded-xl bg-slate-800/60 border border-slate-700/70 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Origin & Destination</span>
              <button onClick={detectUserGPS} className="flex items-center gap-1 text-xs px-2 py-1 rounded-lg bg-sky-600/30 hover:bg-sky-600/50 border border-sky-500/50 text-sky-200 cursor-pointer">
                <LocateFixed className="w-3.5 h-3.5" /> Use My GPS
              </button>
            </div>
            {gpsStatus && <div className="text-[11px] text-sky-300 font-medium">{gpsStatus}</div>}

            <div className="relative">
              <div className="flex items-center gap-1.5">
                <input type="text" value={origQuery} onChange={(e) => searchHyderabadPlace(e.target.value, 'origin')} placeholder="Search Origin (e.g., GRIET College...)" className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white" />
                <button onClick={() => setMapClickMode('origin')} title="Pick Origin on Map" className={`p-1.5 rounded-lg border ${mapClickMode === 'origin' ? 'bg-sky-600 border-sky-400' : 'bg-slate-900 border-slate-700 text-slate-300'}`}>
                  <MapPin className="w-4 h-4" />
                </button>
              </div>
              {origResults.length > 0 && (
                <div className="absolute z-50 w-full mt-1 bg-slate-900 border border-slate-600 rounded-lg shadow-xl max-h-40 overflow-y-auto">
                  {origResults.map((r, i) => (
                    <button key={i} onClick={() => { setOrigin(r); setOrigQuery(r.name); setOrigResults([]); }} className="w-full text-left px-3 py-1.5 text-xs hover:bg-slate-800 border-b border-slate-800">
                      {r.name}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="relative">
              <div className="flex items-center gap-1.5">
                <input type="text" value={destQuery} onChange={(e) => searchHyderabadPlace(e.target.value, 'dest')} placeholder="Search Apartment, Mall, Office..." className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white" />
                <button onClick={() => setMapClickMode('dest')} title="Pick Destination on Map" className={`p-1.5 rounded-lg border ${mapClickMode === 'dest' ? 'bg-emerald-600 border-emerald-400' : 'bg-slate-900 border-slate-700 text-slate-300'}`}>
                  <MapPin className="w-4 h-4" />
                </button>
              </div>
              {destResults.length > 0 && (
                <div className="absolute z-50 w-full mt-1 bg-slate-900 border border-slate-600 rounded-lg shadow-xl max-h-40 overflow-y-auto">
                  {destResults.map((r, i) => (
                    <button key={i} onClick={() => { setDest(r); setDestQuery(r.name); setDestResults([]); }} className="w-full text-left px-3 py-1.5 text-xs hover:bg-slate-800 border-b border-slate-800">
                      {r.name}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="flex flex-wrap gap-1 pt-0.5">
              {QUICK_SPOTS.slice(0, 4).map((s) => (
                <button key={s.name} onClick={() => { setDest(s); setDestQuery(s.name); }} className="text-[10px] px-2 py-0.5 rounded bg-slate-900 hover:bg-slate-700 border border-slate-700 text-slate-300">
                  → {s.name.split(',')[0]}
                </button>
              ))}
            </div>

            <div>
              <label className="text-[11px] text-slate-400 block mb-1">Commuter Physiology Mode</label>
              <div className="grid grid-cols-3 gap-1.5">
                {[{ id: 'two_wheeler', label: 'Two-Wheeler' }, { id: 'pedestrian', label: 'Pedestrian' }, { id: 'ev_ac_car', label: 'EV / AC Car' }].map((v) => (
                  <button key={v.id} onClick={() => setVehicle(v.id)} className={`py-1.5 px-2 rounded-lg text-xs font-medium border transition ${vehicle === v.id ? 'bg-emerald-600 border-emerald-500 text-white' : 'bg-slate-900 border-slate-700 text-slate-300'}`}>
                    {v.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-[11px] text-slate-400">Health Profile</label>
                <button onClick={() => setUseCustomWeights(!useCustomWeights)} className="text-[10px] text-indigo-300 underline">
                  {useCustomWeights ? 'Use Presets' : 'Custom Sliders'}
                </button>
              </div>
              {!useCustomWeights ? (
                <div className="grid grid-cols-3 gap-1.5">
                  {[{ id: 'balanced', label: 'Balanced' }, { id: 'asthmatic', label: 'Asthmatic' }, { id: 'heat_sensitive', label: 'Heat-Safe' }].map((p) => (
                    <button key={p.id} onClick={() => setProfile(p.id)} className={`py-1.5 px-2 rounded-lg text-xs font-medium border transition ${profile === p.id ? 'bg-sky-600 border-sky-500 text-white' : 'bg-slate-900 border-slate-700 text-slate-300'}`}>
                      {p.label}
                    </button>
                  ))}
                </div>
              ) : (
                <div className="space-y-1.5 bg-slate-900/90 p-2.5 rounded-lg border border-slate-700 text-[11px]">
                  <div className="flex justify-between"><span>Time Priority</span><b>{Math.round(weights.w_time * 100)}%</b></div>
                  <input type="range" min="0" max="1" step="0.05" value={weights.w_time} onChange={(e) => setWeights({ ...weights, w_time: parseFloat(e.target.value) })} className="w-full accent-amber-400" />
                  <div className="flex justify-between"><span>Clean Air (PM2.5)</span><b>{Math.round(weights.w_pm * 100)}%</b></div>
                  <input type="range" min="0" max="1" step="0.05" value={weights.w_pm} onChange={(e) => setWeights({ ...weights, w_pm: parseFloat(e.target.value) })} className="w-full accent-emerald-400" />
                  <div className="flex justify-between"><span>Cool Shade (Heat)</span><b>{Math.round(weights.w_heat * 100)}%</b></div>
                  <input type="range" min="0" max="1" step="0.05" value={weights.w_heat} onChange={(e) => setWeights({ ...weights, w_heat: parseFloat(e.target.value) })} className="w-full accent-sky-400" />
                </div>
              )}
            </div>

            <button onClick={() => computeRoute(true)} disabled={loading} className="w-full py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-slate-950 font-bold text-sm flex items-center justify-center gap-2 transition cursor-pointer">
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              {loading ? 'Computing Pareto Path...' : 'Compute Clean & Cool Route'}
            </button>
            {error && <div className="text-xs text-rose-400 bg-rose-950/50 border border-rose-800 rounded-lg p-2">{error}</div>}
          </div>

          <div className="p-3.5 rounded-xl bg-slate-800/60 border border-slate-700/70 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-amber-300 flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5" /> Live HITL Hazard & Voice HUD
              </span>
              {liveLayers.hazard_pins?.length > 0 && (
                <button onClick={handleClearHazards} className="text-[11px] text-rose-300 hover:text-rose-200 flex items-center gap-1">
                  <Trash2 className="w-3 h-3" /> Clear ({liveLayers.hazard_pins.length})
                </button>
              )}
            </div>
            <div className="flex gap-1.5">
              <select value={hazardType} onChange={(e) => setHazardType(e.target.value)} className="bg-slate-900 border border-slate-700 rounded-lg px-2 py-1.5 text-xs text-white flex-1">
                <option value="construction_dust">Construction Dust</option>
                <option value="open_burning">Open Waste Burning</option>
                <option value="traffic_jam">Severe Traffic Jam</option>
                <option value="road_closure">Road Closure</option>
              </select>
              <button onClick={() => setMapClickMode(mapClickMode === 'hazard' ? 'none' : 'hazard')} className={`px-3 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer ${mapClickMode === 'hazard' ? 'bg-amber-500 text-slate-950 border-amber-300 animate-pulse' : 'bg-slate-900 border-slate-700 text-amber-300'}`}>
                {mapClickMode === 'hazard' ? 'Click Map Now!' : '+ Pin Hazard'}
              </button>
            </div>
            <button onClick={handleSimulateMissedTurn} disabled={loading || !routeData} className="w-full py-2 rounded-lg bg-indigo-600/30 hover:bg-indigo-600/50 border border-indigo-500/50 text-indigo-200 text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer">
              <Navigation className="w-3.5 h-3.5" /> Simulate Missed Turn (Auto-Reroute + Voice)
            </button>
            {voiceAlert && (
              <div className="p-2 rounded-lg bg-indigo-950/70 border border-indigo-600/50 text-xs text-indigo-200 flex items-center justify-between gap-2">
                <span>{voiceAlert}</span>
                <button onClick={() => speakText(voiceAlert)} className="p-1 rounded bg-indigo-600/40 text-white shrink-0"><Volume2 className="w-3.5 h-3.5" /></button>
              </div>
            )}
          </div>

          {routeData && (
            <>
              <div className="grid grid-cols-2 gap-2.5">
                <div className="p-3 rounded-xl bg-rose-950/30 border border-rose-800/50 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold uppercase text-rose-400">Red Baseline</span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300">Fastest</span>
                  </div>
                  <div className="text-xl font-extrabold text-white">{routeData.baseline_fastest.inhaled_pm25_ug} <span className="text-xs font-normal text-slate-400">µg PM2.5</span></div>
                  <div className="text-xs text-slate-300 space-y-0.5 pt-1 border-t border-rose-900/50">
                    <div className="flex justify-between"><span>Time / Dist:</span><b>{routeData.baseline_fastest.duration_min}m / {routeData.baseline_fastest.distance_km}km</b></div>
                    <div className="flex justify-between"><span>Avg PM2.5:</span><b>{routeData.baseline_fastest.avg_pm25_ugm3} µg/m³</b></div>
                    <div className="flex justify-between"><span>Street Heat:</span><b>{routeData.baseline_fastest.avg_heat_c}°C</b></div>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-emerald-950/35 border border-emerald-700/60 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold uppercase text-emerald-400">AeroRoute-Zero</span>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300">Pareto AI</span>
                  </div>
                  <div className="text-xl font-extrabold text-emerald-300">{routeData.aeroroute_pareto.inhaled_pm25_ug} <span className="text-xs font-normal text-slate-400">µg PM2.5</span></div>
                  <div className="text-xs text-slate-300 space-y-0.5 pt-1 border-t border-emerald-900/50">
                    <div className="flex justify-between"><span>Time / Dist:</span><b>{routeData.aeroroute_pareto.duration_min}m / {routeData.aeroroute_pareto.distance_km}km</b></div>
                    <div className="flex justify-between"><span>Avg PM2.5:</span><b>{routeData.aeroroute_pareto.avg_pm25_ugm3} µg/m³</b></div>
                    <div className="flex justify-between"><span>Street Heat:</span><b>{routeData.aeroroute_pareto.avg_heat_c}°C</b></div>
                  </div>
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-gradient-to-br from-emerald-950/70 to-slate-900 border border-emerald-700/50 space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-emerald-300">
                  <ShieldCheck className="w-4 h-4" /> CUMULATIVE HEALTH & THERMAL BENEFIT
                </div>
                <div className="grid grid-cols-3 gap-2 text-center">
                  <div className="bg-slate-950/70 rounded-lg p-2">
                    <div className="text-base font-extrabold text-emerald-400">-{routeData.savings.inhaled_pm25_saved_pct}%</div>
                    <div className="text-[10px] text-slate-400">Inhaled PM2.5</div>
                  </div>
                  <div className="bg-slate-950/70 rounded-lg p-2">
                    <div className="text-base font-extrabold text-sky-400">-{routeData.savings.thermal_cooling_c}°C</div>
                    <div className="text-[10px] text-slate-400">Heat Drop</div>
                  </div>
                  <div className="bg-slate-950/70 rounded-lg p-2">
                    <div className="text-base font-extrabold text-amber-300">+{routeData.savings.time_tradeoff_min}m</div>
                    <div className="text-[10px] text-slate-400">Time Trade-off</div>
                  </div>
                </div>
                <div className="text-[11px] text-slate-300 pt-1">
                  Weekly Commute Equivalent: Avoids <b className="text-emerald-300">{routeData.savings.weekly_cigarette_equiv_avoided}</b> passive cigarettes of particulate load.
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-800/60 border border-slate-700/70 space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-indigo-300">
                  <Sparkles className="w-4 h-4" /> EXPLAINABLE AI (XAI) & TURN-BY-TURN
                </div>
                <ul className="space-y-1 text-xs text-slate-300 list-disc pl-4">
                  {routeData.xai_explanations.map((reason, idx) => <li key={idx}>{reason}</li>)}
                </ul>
                {routeData.turn_by_turn?.length > 0 && (
                  <div className="pt-2 border-t border-slate-700/70 max-h-36 overflow-y-auto space-y-1">
                    {routeData.turn_by_turn.map((step, i) => (
                      <button key={i} onClick={() => { setActiveStepIdx(i); speakText(`${step.instruction} in ${step.distance_m} meters`); }} className={`w-full text-left px-2 py-1 rounded text-[11px] flex justify-between ${activeStepIdx === i ? 'bg-emerald-950/70 text-emerald-200 border border-emerald-700/60' : 'text-slate-300 hover:bg-slate-800'}`}>
                        <span>{i + 1}. {step.instruction}</span>
                        <span className="font-mono text-slate-400">{step.distance_m}m</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </aside>

        <main className="flex-1 relative">
          {mapClickMode !== 'none' && (
            <div className="absolute top-3 left-1/2 -translate-x-1/2 z-[1000] px-4 py-2 rounded-full bg-amber-500 text-slate-950 font-bold text-xs shadow-xl animate-bounce">
              Click anywhere on the Hyderabad map to place {mapClickMode.toUpperCase()}
            </div>
          )}

          <div className="absolute top-3 right-3 z-[1000] flex flex-wrap items-center gap-2 bg-slate-900/90 backdrop-blur border border-slate-700 p-2 rounded-xl text-xs shadow-lg">
            <div className="flex rounded-lg overflow-hidden border border-slate-700">
              <button onClick={() => setMapStyle('street')} className={`px-2 py-1.5 ${mapStyle === 'street' ? 'bg-sky-600 text-white font-semibold' : 'bg-slate-800 text-slate-300'}`}>Street</button>
              <button onClick={() => setMapStyle('voyager')} className={`px-2 py-1.5 ${mapStyle === 'voyager' ? 'bg-sky-600 text-white font-semibold' : 'bg-slate-800 text-slate-300'}`}>Clean</button>
              <button onClick={() => setMapStyle('satellite')} className={`px-2 py-1.5 ${mapStyle === 'satellite' ? 'bg-sky-600 text-white font-semibold' : 'bg-slate-800 text-slate-300'}`}>Satellite</button>
            </div>

            {TOMTOM_KEY && (
              <button onClick={() => setShowLiveTraffic(!showLiveTraffic)} className={`px-2.5 py-1.5 rounded-lg font-medium transition ${showLiveTraffic ? 'bg-rose-600 text-white' : 'bg-slate-800 text-slate-300'}`}>
                Live Traffic: {showLiveTraffic ? 'ON' : 'OFF'}
              </button>
            )}

            <button onClick={() => setShowZones(!showZones)} className={`px-2.5 py-1.5 rounded-lg font-medium transition ${showZones ? 'bg-indigo-600 text-white' : 'bg-slate-800 text-slate-300'}`}>
              36-Zone AI: {showZones ? 'ON' : 'OFF'}
            </button>
            {showZones && (
              <div className="flex rounded-lg overflow-hidden border border-slate-700">
                <button onClick={() => setLayerMetric('pm25')} className={`px-2 py-1.5 ${layerMetric === 'pm25' ? 'bg-emerald-600 text-white font-semibold' : 'bg-slate-800 text-slate-300'}`}>PM2.5</button>
                <button onClick={() => setLayerMetric('heat')} className={`px-2 py-1.5 ${layerMetric === 'heat' ? 'bg-orange-600 text-white font-semibold' : 'bg-slate-800 text-slate-300'}`}>Heat °C</button>
              </div>
            )}
          </div>

          <div className="absolute bottom-5 left-4 z-[1000] bg-slate-900/90 backdrop-blur border border-slate-700 px-3 py-2 rounded-xl text-xs space-y-1 shadow-lg">
            <div className="font-bold text-slate-200">Hybrid Map Legend</div>
            <div className="flex items-center gap-2 text-rose-300"><span className="w-4 h-1 bg-rose-500 inline-block"></span> Red Baseline (Shortest Time)</div>
            <div className="flex items-center gap-2 text-emerald-300"><span className="w-4 h-1 bg-emerald-400 inline-block"></span> Green AeroRoute-Zero (582k OSM Pareto AI)</div>
          </div>

          <MapContainer center={[17.455, 78.415]} zoom={12} preferCanvas={true} className="w-full h-full">
            {mapStyle === 'street' && <TileLayer attribution='&copy; Esri &copy; OpenStreetMap' url={esriStreetUrl} keepBuffer={6} />}
            {mapStyle === 'voyager' && <TileLayer attribution='&copy; OpenStreetMap &copy; CARTO' url={cartoCleanUrl} subdomains="abcd" keepBuffer={6} />}
            {mapStyle === 'satellite' && <TileLayer attribution='&copy; Esri World Imagery' url={esriSatUrl} keepBuffer={6} />}
            {TOMTOM_KEY && showLiveTraffic && <TileLayer url={tomtomTrafficUrl} opacity={0.8} />}
            <MapClickHandler mapClickMode={mapClickMode} onDropHazard={handleDropHazard} onSetPoint={handleSetPoint} />

            <CircleMarker center={[origin.lat, origin.lon]} radius={8} pathOptions={{ color: '#38bdf8', fillColor: '#0284c7', fillOpacity: 1, weight: 2 }}>
              <Popup><div className="text-xs text-slate-900"><b>Origin:</b> {origin.name}</div></Popup>
            </CircleMarker>
            <CircleMarker center={[dest.lat, dest.lon]} radius={8} pathOptions={{ color: '#a855f7', fillColor: '#7e22ce', fillOpacity: 1, weight: 2 }}>
              <Popup><div className="text-xs text-slate-900"><b>Destination:</b> {dest.name}</div></Popup>
            </CircleMarker>

            {routeData && (
              <>
                <FitRouteBounds baseCoords={routeData.baseline_fastest.coordinates} paretoCoords={routeData.aeroroute_pareto.coordinates} lockBounds={lockBounds} />
                <Polyline positions={routeData.baseline_fastest.coordinates} pathOptions={{ color: '#f43f5e', weight: 5, opacity: 0.75, dashArray: '8, 8' }} />
                <Polyline positions={routeData.aeroroute_pareto.coordinates} pathOptions={{ color: '#10b981', weight: 6, opacity: 0.95 }} />
              </>
            )}

            {liveLayers.hazard_pins?.map((pin) => (
              <Circle key={pin.id} center={[pin.lat, pin.lon]} radius={pin.radius_m || 600} pathOptions={{ color: '#f59e0b', fillColor: '#f59e0b', fillOpacity: 0.3, weight: 2 }}>
                <Popup><div className="text-xs text-slate-900"><b>Hazard:</b> {pin.description}</div></Popup>
              </Circle>
            ))}

            {showZones && liveLayers.zones?.map((z) => (
              <CircleMarker key={z.zone} center={[z.lat, z.lon]} radius={8} pathOptions={{ color: getZoneColor(z), fillColor: getZoneColor(z), fillOpacity: 0.45, weight: 1.5 }}>
                <Popup>
                  <div className="text-xs text-slate-900 space-y-1">
                    <div className="font-bold text-sm">{z.zone.replace('_', ' ')}</div>
                    <div>Live PM2.5: <b>{z.pm2_5_live} µg/m³</b> (US AQI: {z.us_aqi_live})</div>
                    <div>Temp: <b>{z.temperature_2m}°C</b> | Humidity: {z.relative_humidity_2m}%</div>
                  </div>
                </Popup>
              </CircleMarker>
            ))}
          </MapContainer>
        </main>
      </div>
    </div>
  );
}
