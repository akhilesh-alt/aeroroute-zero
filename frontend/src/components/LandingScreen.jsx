import React from 'react';
import { Wind, ShieldCheck, Flame, Navigation, ArrowRight, Sparkles } from 'lucide-react';

export default function LandingScreen({ onLaunch, presets, onSelectPreset }) {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col justify-between relative overflow-hidden">
      {/* Ambient Glowing Background Orbs */}
      <div className="absolute -top-32 -left-32 w-96 h-96 bg-emerald-500/15 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute top-1/3 -right-32 w-96 h-96 bg-sky-500/15 rounded-full blur-3xl pointer-events-none" />

      <header className="px-8 py-5 flex items-center justify-between border-b border-slate-800/80 z-10">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-emerald-500/15 border border-emerald-500/40">
            <Wind className="w-6 h-6 text-emerald-400" />
          </div>
          <span className="font-bold text-lg tracking-tight text-white">AeroRoute-Zero</span>
        </div>
        <span className="text-xs px-3 py-1 rounded-full bg-slate-900 border border-slate-700 text-emerald-300">
          Hyderabad Urban Digital Twin • 582,257 Road Segments
        </span>
      </header>

      <main className="max-w-5xl mx-auto px-6 py-12 z-10 space-y-10 animate-hero">
        <div className="space-y-4 text-center max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-emerald-950/70 border border-emerald-700/60 text-emerald-300 text-xs font-semibold">
            <Sparkles className="w-3.5 h-3.5" /> Physiology-Aware Clean Air & Thermal Street Navigation
          </div>
          <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-white leading-tight">
            Breathe Cleaner. <span className="text-transparent bg-clip-text bg-gradient-to-r from-emerald-400 to-sky-400">Ride Cooler.</span>
          </h1>
          <p className="text-base sm:text-lg text-slate-300 leading-relaxed">
            Standard navigation pushes two-wheelers and pedestrians through high-PM<sub>2.5</sub> traffic canyons and heat islands.
            <b> AeroRoute-Zero</b> fuses real-time Hyderabad weather, live traffic, and Spatial XGBoost to minimize cumulative inhaled particulate dose.
          </p>
          <div className="pt-3 flex flex-wrap items-center justify-center gap-4">
            <button
              onClick={onLaunch}
              className="px-7 py-3.5 rounded-2xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-extrabold text-sm sm:text-base flex items-center gap-2.5 shadow-xl shadow-emerald-500/20 transition cursor-pointer"
            >
              Launch Live Route Navigator <ArrowRight className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* 3 Core Innovation Pillars */}
        <div className="grid md:grid-cols-3 gap-4">
          <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-2">
            <ShieldCheck className="w-6 h-6 text-emerald-400" />
            <h3 className="font-bold text-white text-sm">Inhaled Dose (µg) Optimization</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Scales street-level PM<sub>2.5</sub> by commuter minute-ventilation (Two-Wheeler, Pedestrian, EV/AC Car) and Asthmatic sensitivity.
            </p>
          </div>
          <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-2">
            <Flame className="w-6 h-6 text-amber-400" />
            <h3 className="font-bold text-white text-sm">Lake & Canopy Micro-Climate</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Exploits cooling buffers around Hyderabad parks and lakes while avoiding downwind industrial emission plumes.
            </p>
          </div>
          <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-2">
            <Navigation className="w-6 h-6 text-sky-400" />
            <h3 className="font-bold text-white text-sm">Turn-by-Turn & HITL Rerouting</h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Real-time voice guidance, live TomTom traffic tiles, and instant off-route & hazard-pin bypass calculation.
            </p>
          </div>
        </div>

        {/* Instant Corridor Launchers */}
        <div className="p-5 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-3">
          <div className="text-xs font-bold uppercase tracking-wider text-slate-400">Quick-Launch Hyderabad Commute Corridors</div>
          <div className="grid sm:grid-cols-3 gap-2.5">
            {[
              { title: 'GRIET Campus → HITEC City', orig: presets[0], dest: presets[1] },
              { title: 'Kukatpally JNTU → Gachibowli', orig: presets[2], dest: presets[3] },
              { title: 'GRIET Campus → Secunderabad', orig: presets[0], dest: presets[4] },
            ].map((c) => (
              <button
                key={c.title}
                onClick={() => onSelectPreset(c.orig, c.dest)}
                className="p-3 rounded-xl bg-slate-800/80 hover:bg-slate-800 border border-slate-700 text-left flex items-center justify-between text-xs font-semibold text-slate-200 cursor-pointer"
              >
                <span>{c.title}</span>
                <ArrowRight className="w-4 h-4 text-emerald-400 shrink-0" />
              </button>
            ))}
          </div>
        </div>
      </main>

      <footer className="px-8 py-4 border-t border-slate-900 text-center text-xs text-slate-500 z-10">
        AeroRoute-Zero • Gokaraju Rangaraju Institute of Engineering and Technology (GRIET)
      </footer>
    </div>
  );
}
