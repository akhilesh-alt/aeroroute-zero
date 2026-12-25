const TOMTOM_KEY = (import.meta.env.VITE_TOMTOM_API_KEY || '').trim();

export function calcBearing(lat1, lon1, lat2, lon2) {
  const toRad = (d) => (d * Math.PI) / 180;
  const toDeg = (r) => (r * 180) / Math.PI;
  const y = Math.sin(toRad(lon2 - lon1)) * Math.cos(toRad(lat2));
  const x =
    Math.cos(toRad(lat1)) * Math.sin(toRad(lat2)) -
    Math.sin(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.cos(toRad(lon2 - lon1));
  return (toDeg(Math.atan2(y, x)) + 360) % 360;
}

export async function searchHyderabadMerged(query, refLat = 17.45, refLon = 78.39) {
  const q = query.trim();
  if (q.length < 2) return [];

  const results = [];
  const seen = new Set();

  // 1. TomTom Typeahead Fuzzy Search (POIs, Malls, Apartments, Streets)
  if (TOMTOM_KEY) {
    try {
      const ttBase = ['https://', 'api.tomtom.', 'com/search/2/search/'].join('');
      const url = `${ttBase}${encodeURIComponent(q)}.json?key=${TOMTOM_KEY}&typeahead=true&lat=${refLat}&lon=${refLon}&radius=45000&countrySet=IN&limit=6`;
      const res = await fetch(url);
      const data = await res.json();
      for (const r of data.results || []) {
        const poi = r.poi?.name;
        const addr = r.address?.freeformAddress || '';
        const name = poi && !addr.toLowerCase().startsWith(poi.toLowerCase()) ? `${poi}, ${addr}` : (addr || poi || q);
        const key = `${r.position.lat.toFixed(4)},${r.position.lon.toFixed(4)}`;
        if (!seen.has(key)) {
          seen.add(key);
          results.push({ name, lat: r.position.lat, lon: r.position.lon, source: 'TomTom' });
        }
      }
    } catch (e) { console.error(e); }
  }

  // 2. Photon OpenStreetMap Search (Local Colonies, Gates, Residential Blocks)
  try {
    const phBase = ['https://', 'photon.', 'komoot.', 'io/api/'].join('');
    const res = await fetch(`${phBase}?q=${encodeURIComponent(q + ' Hyderabad')}&lat=${refLat}&lon=${refLon}&limit=4`);
    const data = await res.json();
    for (const f of data.features || []) {
      const p = f.properties || {};
      const name = [p.name, p.street, p.suburb || p.district].filter(Boolean).slice(0, 3).join(', ');
      const lat = f.geometry.coordinates[1];
      const lon = f.geometry.coordinates[0];
      const key = `${lat.toFixed(4)},${lon.toFixed(4)}`;
      if (name && !seen.has(key)) {
        seen.add(key);
        results.push({ name, lat, lon, source: 'OSM' });
      }
    }
  } catch (e) { console.error(e); }

  return results.slice(0, 8);
}
