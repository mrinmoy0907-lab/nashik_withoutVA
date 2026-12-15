"""Assumption Register, Synthetic Data Register and model cards – the single source used by the models,
the portal and the explainer document. Every number a model uses is declared here with its basis.

Values marked "brief" come from the NTKMA POC brief (data package / slides); "assumed" values are the bidder's
declared assumptions until the issued data or NTKMA confirms them."""

A = {}          # id -> assumption dict
_ORDER = []


def _a(id_, group, item, value, unit, basis, source="assumed", sensitive=False):
    A[id_] = {"id": id_, "group": group, "item": item, "value": value, "unit": unit, "basis": basis, "source": source,
              "sensitive": sensitive}
    _ORDER.append(id_)


def v(id_):
    return A[id_]["value"]


# ---------------------------------------------------------------- demand (brief §3.1, slides 22-24, 28)
_a("D01", "Demand", "Peak-day pilgrims on the Mumbai corridor", 1659992, "pilgrims/day", "Mumbai NH share 16% of 1.04 Cr road pilgrims to Nashik", "brief")
_a("D02", "Demand", "Peak-day cars on the corridor", 83000, "veh/day", "Mumbai corridor vehicle mix", "brief")
_a("D03", "Demand", "Peak-day two-wheelers", 37727, "veh/day", "Mumbai corridor vehicle mix", "brief")
_a("D04", "Demand", "Peak-day auto / Vikram", 23714, "veh/day", "Mumbai corridor vehicle mix", "brief")
_a("D05", "Demand", "Peak-day bus / tempo / tractor", 18260, "veh/day", "Mumbai corridor vehicle mix", "brief")
_a("D06", "Demand", "Occupancy – car", 5.0, "pilgrims/veh", "Family groups on Snan days; with D07-D09 reproduces 16.5 L ≈ D01", sensitive=True)
_a("D07", "Demand", "Occupancy – two-wheeler", 2.0, "pilgrims/veh", "Rider + pillion")
_a("D08", "Demand", "Occupancy – auto / Vikram", 8.0, "pilgrims/veh", "Shared six-seater Vikram, overloaded on Snan days")
_a("D09", "Demand", "Occupancy – bus / tempo", 53.0, "pilgrims/veh", "Tourist bus 45-55 seats; balances D01", sensitive=True)
_a("D10", "Demand", "Share of corridor pilgrims through parking", 0.95, "fraction", "Brief: ~70% of all ghat demand via parking; on the Mumbai road corridor all vehicles go to OP except 5% drop-off / direct walk", "brief")
_a("D11", "Demand", "Sadhugram direct ghat load (Ram Sangam)", 600000, "pilgrims/day", "Brief footfall model: Sadhugram 6.00 L direct at Ram Sangam", "brief")
_a("D12", "Demand", "Share of Sadhugram direct load reaching POC ghats in the modelled window", 0.5, "fraction", "Residents / sadhus bathe across the day; half falls in the modelled peak window")
_a("D13", "Demand", "Peak-day hourly arrival profile at the NH entry", "evening build-up, peak 02:00-05:00", "", "Shahi Snan pattern: pilgrims travel overnight for the early-morning Snan; 24 hourly shares in chain.PROFILE", sensitive=True)

# ---------------------------------------------------------------- road / parking / shuttle
_a("R01", "Road", "NH lanes per direction", 3, "lanes", "Mumbai NH, 10.5 m per direction", "brief")
_a("R02", "Road", "NH lane capacity", 2000, "pcu/h/lane", "IRC-64 multi-lane highway capacity, mixed fleet")
_a("R08", "Road", "Contraflow lanes inbound on the peak night", 2, "lanes", "The brief's 54,234 veh/lane/direction/day exceeds 3-lane capacity at the night peak; Kumbh traffic plans open part of the outbound carriageway inbound", sensitive=True)
_a("R03", "Road", "PCU factors car / 2W / auto / bus", "1.0 / 0.5 / 0.8 / 2.2", "pcu", "IRC-106 urban PCU values")
_a("R04", "Road", "NH approach length entry → OP", 6.0, "km", "Indicative until KML; OP placed on the NH west of the city")
_a("R05", "Parking", "OP entry lanes × processing time", "44 lanes × 15 s", "", "Marshalled entry across the OP lots → 10,560 veh/h, above the night peak")
_a("R06", "Parking", "OP capacity", "1.15 × baseline peak accumulation", "ECS", "No parking plan issued: capacity set so the baseline day peaks at ~87%, as the brief's M2 assumes OP near capacity", sensitive=True)
_a("R07", "Parking", "ECS per vehicle car / 2W / auto / bus", "1.0 / 0.25 / 0.5 / 3.5", "ECS", "Parking bay equivalents (MoHUA parking guideline practice)")
_a("S01", "Shuttle", "MSRTC shuttle fleet on OP ↔ IP", 1800, "buses", "Sized so baseline boarding waits stay < 20 min except at the overnight peak", sensitive=True)
_a("S02", "Shuttle", "Shuttle capacity (crush)", 60, "pilgrims/bus", "52 seated + standing on short shuttle runs")
_a("S03", "Shuttle", "Running speed OP ↔ IP (free)", 28, "km/h", "Dedicated shuttle corridor on peak days (no private vehicles)", "brief")
_a("S04", "Shuttle", "Boarding / alighting time per bus", "4 / 2.5", "min", "60 pilgrims through two doors with marshals")
_a("S05", "Shuttle", "Loading bays at OP / IP", "120 / 100", "bays", "Indicative bay layout")
# ---------------------------------------------------------------- pedestrian / holding / ghats
_a("P01", "Pedestrian", "Free walking speed (pilgrims, luggage, elderly)", 1.2, "m/s", "Below the 1.34 m/s adult norm for Kumbh crowds")
_a("P02", "Pedestrian", "Specific flow at bottlenecks", 1.3, "persons/m/s", "Fruin / Weidmann practical maximum", sensitive=True)
_a("P03", "Pedestrian", "Speed-density relation", "Weidmann (1993), jam 5.4 p/m²", "", "Standard macroscopic pedestrian fundamental diagram")
_a("P04", "Pedestrian", "Corridor IP → Sadhugram: widths", "IP plaza 40 m · approach 30 m · FOB 2×12 m · Dwarka road 26 m · river crossing 22 m · Sadhugram road 26 m", "", "Indicative until the KML / NMC road widths are loaded")
_a("H01", "Holding", "Safe density in holding areas", 2.0, "p/m²", "LoS C/D for standing waiting crowds")
_a("H02", "Holding", "Batch release interval", 10, "min", "Managed batch release as per brief (holding → ghat)", "brief")
_a("G01", "Ghat", "Safe density – flat / steps / bathing front", "2.5 / 1.8 / 1.5", "p/m²", "Twin capacity model (UC-02); sample values until NTKMA sets them", sensitive=True)
_a("G02", "Ghat", "Dip time on a Shahi Snan", 8, "min", "Twin setting dip_time_min", sensitive=True)
_a("G03", "Ghat", "LoS bands (density)", "A–F: <0.5, 0.5–1, 1–2, 2–3, 3–4, >4 p/m²", "", "Fruin walkway LoS adapted for standing crowds")
# ---------------------------------------------------------------- flood (brief §3.2, slides 30-32)
_a("F01", "Flood", "Gangapur dam → Holkar Bridge travel time", 2.3, "h", "Observed 19-09-2008 event", "brief", sensitive=True)
_a("F02", "Flood", "Gangapur gated spillway capacity", 81000, "cusecs", "9 gates", "brief")
_a("F03", "Flood", "Blue line (25-yr) at Holkar Bridge", 2093, "cumecs", "Prohibitive zone", "brief")
_a("F04", "Flood", "Red line (100-yr) spillway / breaching", "2,676 / 3,517", "cumecs", "Restrictive zone", "brief")
_a("F05", "Flood", "Observed peak at Holkar Bridge", 27747, "cusecs", "03:00, 24 Jul 2026", "brief")
_a("F06", "Flood", "Stage–discharge, Kapila Ghat Ch. 7/300", "RL 554→560.35 m for 200→28,755 cusecs", "", "Issued cross-section table", "brief")
_a("F07", "Flood", "Stage–discharge, Nandini Ghat", "RL 550.40→558.01 m for 616→85,687 cusecs", "", "Issued cross-section table; applied to Talkuteshwar as the nearest surveyed section", "brief")
_a("F08", "Flood", "Laxminarayan Ghat rating", "interpolated between Nandini and Kapila by chainage", "", "No section issued – declared synthetic")
_a("F09", "Flood", "Muskingum routing", "4 sub-reaches, K = 2.3 h total, X = 0.2", "", "Calibrated to the brief's travel time; stable for 15-min steps")
_a("F10", "Flood", "SCS curve numbers (monsoon, wet AMC III)", "Gangapur 78 · Nasardi / Nandini 88 · Waghadi 85 · urban 92", "CN", "Land use (forest / agriculture / urban); wet antecedent conditions in monsoon", sensitive=True)
_a("F11", "Flood", "Sub-catchment areas", "Gangapur 373 · Nasardi 95 · Waghadi 32 · urban Nashik 28", "km²", "Indicative from published catchment figures; replace with the flood study sub-catchments")
_a("F12", "Flood", "Gangapur live storage / start level", "159 Mm³ / 92% full", "", "Monsoon operating level on Snan days", sensitive=True)
_a("F13", "Flood", "Forecast uncertainty", "rainfall ×0.8–1.25, travel time ±15%, CN ±4", "", "20-member ensemble → P10 / P50 / P90")
# ---------------------------------------------------------------- evacuation
_a("E01", "Evacuation", "Warning-to-move (pre-movement) time", 5, "min", "PA + marshals; crowds already alert at the ghat", sensitive=True)
_a("E02", "Evacuation", "Exit capacity", "clear width × 1.3 p/m/s × Weidmann factor", "", "Same pedestrian model as M0")
_a("E03", "Evacuation", "Safety margin before water reaches a level", 10, "min", "Level must be clear 10 min before predicted inundation")
_a("E04", "Evacuation", "Stampede-like risk index", "density ≥ 4 p/m² and demand / capacity ≥ 1.2 at a pinch point", "", "Crush risk where queues pile against a constrained exit")
# ---------------------------------------------------------------- junction (M2)
_a("J01", "Junction", "Saturation flow", 1800, "pcu/h/lane", "IRC-SP-41 for urban signalised approaches", sensitive=True)
_a("J02", "Junction", "Cycle / NH green split (baseline)", "120 s / 0.70", "", "Peak-day plan: NH through movement priority, side roads 0.11 each")
_a("J03", "Junction", "Blocked-lane neighbour capacity loss (rubbernecking)", 0.15, "fraction", "HCM incident capacity reduction")
_a("J04", "Junction", "Clearance time – breakdown / accident", "25 / 45", "min", "Tow crane 15 min + hook-up; accident adds ambulance, police formalities", sensitive=True)
_a("J05", "Junction", "Jam spacing in queue", "7 m per pcu", "m", "Standing queue spacing for mixed traffic")
_a("J06", "Junction", "Alternate route share (shuttles)", 0.4, "fraction", "Share of shuttles re-routed via the alternate corridor when advised")

# ---------------------------------------------------------------- early-warning thresholds (M0 → triggers M1 / M2)
_a("T01", "Alerts", "OP occupancy warning", 85, "% of capacity", "Time to divert to the next OP before it fills")
_a("T02", "Alerts", "Shuttle boarding wait at OP", 30, "min", "Pilgrims start walking on the NH beyond this")
_a("T03", "Alerts", "Pedestrian cell density (FOB, river crossing)", 3.0, "p/m²", "LoS E: shuffling, crush risk at steps / ramps", sensitive=True)
_a("T04", "Alerts", "Holding area occupancy", 90, "% of capacity", "Release or open the next holding area")
_a("T05", "Alerts", "Ghat occupancy", 90, "% of capacity", "Stop releases to this ghat")
_a("T06", "Alerts", "NH queue at the OP entry", 1.5, "km", "Queue reaching the NH carriageway / toll plaza")
_a("T07", "Alerts", "River at Holkar Bridge rising towards ghat steps", "forecast step inundation < 90 min", "", "Triggers M1 flood evacuation planning")


def assumptions():
    return [A[i] for i in _ORDER]


# ---------------------------------------------------------------- Synthetic Data Register (brief slide 18)
SYNTH = [
    {"feed": "Rainfall (mm/h) by sub-catchment", "fields": "time, sub-catchment, mm/h", "logic": "Design storm: user peak intensity × duration with an SCS Type-II-like shape; 15-min steps",
     "range": "0–120 mm/h", "seed": "deterministic (no noise); ensemble members ±20–25%", "anchor": "Flood study sub-catchments; monsoon context (Amrit Snan dates overlap monsoon)"},
    {"feed": "Dam release schedule (cusecs)", "fields": "time, release step (cusecs), notification time", "logic": "Operator release steps + automatic spill above full storage (level-pool)",
     "range": "0–81,000 cusecs", "seed": "deterministic", "anchor": "Gangapur gated spillway 81,000 cusecs; 2.3 h travel to Holkar Bridge"},
    {"feed": "River stage at Holkar Bridge / ghats", "fields": "time, RL (m), discharge (cusecs)", "logic": "Muskingum-routed release + SCS runoff; stage from the issued stage–discharge tables; 'observed' = forecast truth member ±3% noise",
     "range": "RL 550–561 m", "seed": "2027", "anchor": "Observed 23–26 Jul 2026 hydrograph (peak 27,747 cusecs); Kapila & Nandini sections"},
    {"feed": "Parking occupancy (OP / IP)", "fields": "lot, vehicles by type, ECS, fill %, entries / exits per min", "logic": "Chain model: NH arrivals by hourly profile × vehicle mix; departures when the vehicle's pilgrims return",
     "range": "0–100% of capacity", "seed": "2027", "anchor": "Mumbai corridor peak-day vehicle mix (1.63 L vehicles)"},
    {"feed": "Synthetic traffic counts on NH", "fields": "time, flow (veh/h, pcu/h), speed, queue length", "logic": "BPR travel time on 3 lanes; queue at OP entry when arrivals exceed entry capacity",
     "range": "0–10,000 pcu/h", "seed": "2027", "anchor": "1.63 L vehicles; 3 lanes per direction (+2 contraflow at the night peak); 54,234 veh/lane/direction/day"},
    {"feed": "Shuttle AVL / GPS", "fields": "bus id, position, state, load, headway", "logic": "Each of 1,800 MSRTC buses simulated on the OP ↔ IP route; dispatch when full, at ≥ 90% after 6 min, or after 12 min",
     "range": "0–60 pilgrims/bus", "seed": "2027", "anchor": "OP → IP shuttle-only rule on peak days"},
    {"feed": "Weather (wind, temperature, humidity)", "fields": "hourly values", "logic": "Diurnal curve + scenario rain; public Open-Meteo when online",
     "range": "18–36 °C", "seed": "2027", "anchor": "Bidder-sourced or simulated (brief)"},
    {"feed": "Other crowd sensors (gates)", "fields": "sensor, location, counts in/out, time", "logic": "Tripwire counts at ghat / holding release gates from the chain flows",
     "range": "0–2,000 /min", "seed": "2027", "anchor": "Camera master; CCTV coverage gaps"},
    {"feed": "Synthetic crowd counts (CCTV gaps)", "fields": "zone, count, density, flow, time", "logic": "Camera counts from the twin's density field (VA schema); uncovered cells estimated by distance-weighted interpolation, labelled 'estimated'",
     "range": "0–6 p/m²", "seed": "2027", "anchor": "Blind lanes / ghat areas; matched to nearby cameras"},
    {"feed": "Junction counts & signal phases (M2)", "fields": "arm, lane, arrivals, queue (pcu), signal phase", "logic": "Shuttle and local flows per arm; deterministic queueing per 30 s",
     "range": "0–1,800 pcu/h/lane", "seed": "2027", "anchor": "Peak-day shuttle flows from the chain model"},
    {"feed": "Breakdown / accident inject (M2)", "fields": "time, arm, lanes blocked, type", "logic": "Operator inject; clearance per type (25 / 45 min)",
     "range": "1–3 lanes", "seed": "reproducible (no randomness)", "anchor": "Brief M2 timeline T+0 / T+15 / T+45"},
]

# ---------------------------------------------------------------- model cards
MODELS = [
    {"id": "MC-1", "name": "Connected-zone chain model (M0)", "technique": "Stock-and-flow cell transmission over the corridor: NH link (BPR) → OP (queue + accumulation) → shuttle fleet (agent per bus) → IP → pedestrian cells (Weidmann) → holding areas (batch release) → ghats (dip time) → egress → return shuttles → vehicles depart",
     "inputs": "Peak-day demand and vehicle mix (D01-D13), road / parking / shuttle / pedestrian / ghat assumptions (R, S, P, H, G), live gate and holding status",
     "outputs": "Vehicles and pilgrims in every node, flow rates, queues and waits, time to fill, bottlenecks ranked, department to act",
     "training": "No training: physics / queueing model. Calibrated so the daily totals reproduce the brief's 16.6 L pilgrims and 1.63 L vehicles", "validation": "Mass balance checked each step; totals vs brief; sensitivity (tornado) for key assumptions",
     "limits": "Indicative layout until the KML is loaded; occupancy and capacities are assumptions; no intra-day behavioural change"},
    {"id": "MC-2", "name": "Flood forecast (M1)", "technique": "SCS curve-number runoff + SCS unit hydrograph per sub-catchment; Gangapur level-pool reservoir with operator releases; 4-reach Muskingum routing to Holkar Bridge; stage from the issued stage–discharge tables (monotone interpolation); 20-member ensemble",
     "inputs": "Rainfall (mm/h) per sub-catchment, storm duration, Gangapur start level and release schedule (cusecs), curve numbers, travel time 2.3 h, ghat cross-section tables (Kapila Ch. 7/300, Nandini)",
     "outputs": "Hydrograph at Holkar Bridge (P10/P50/P90), stage RL per ghat, time each step / platform / road goes under, depth over time, blue / red line crossings",
     "training": "Calibration replay of the observed 23–26 Jul 2026 hydrograph (peak 27,747 cusecs) through the rating tables", "validation": "Observed peak 27,747 cusecs → Kapila RL ≈ 560.3 m, matching the drawing's mark at 28,755 cusecs (RL 560.35)",
     "limits": "Lumped catchments; no 2-D hydraulics (inundation per ghat level, not a flood map of the city); rating extrapolation beyond the tables"},
    {"id": "MC-3", "name": "Evacuation planner (M1)", "technique": "Time-stepped network evacuation on the ghat zones: exits with capacity = width × 1.3 p/m/s × Weidmann factor; zones assigned to exits to minimise the worst clearance vs time-to-inundation; corridors switched entry → exit; stampede-like risk index at pinch points",
     "inputs": "Live crowd per ghat level (CCTV / twin), exits and widths, flood timeline per level, upstream controls (holding, IP, shuttles)",
     "outputs": "Clearance time per zone vs flood arrival, routes and gates (open / close / meter / switch), what to pause upstream and when, people still in danger at T-0",
     "training": "None (deterministic flow model)", "validation": "Cross-checked with the UC-05 crowd-flow engine; mass balance",
     "limits": "Macroscopic: no individual behaviour, assumes compliance after the warning; exit widths indicative"},
    {"id": "MC-4", "name": "Junction queue model (M2)", "technique": "Lane-group deterministic queueing (input–output) per 30 s with signal capacity s × lanes × g/C, blocked-lane and rubbernecking losses, spillback when the queue exceeds the link length; playbook interventions change capacities / demand",
     "inputs": "Arm demand from the chain (shuttles) + local traffic, lanes, signal plan, inject (arm, lanes, breakdown / accident), interventions",
     "outputs": "Queue per arm (pcu, m, buses), spillback time to the upstream junction and OP, effect of each intervention, alternate-route load, upstream hold and phased release",
     "training": "None", "validation": "Baseline v/c and delays vs HCM signalised-intersection values",
     "limits": "No lane-changing microsimulation; turning shares fixed"},
    {"id": "MC-5", "name": "Crowd analytics on CCTV", "technique": "Person detection (YOLOX-S ONNX, OpenCV HOG fallback) → foot point → homography to ground → density per counting area; hand-count check per camera day / night",
     "inputs": "Video frames, camera pose / control points (P-09)", "outputs": "Count and density per camera and zone; 'not measured' when a camera fails",
     "training": "Pre-trained COCO weights; to be fine-tuned on the issued dense-crowd footage (dataset 1)", "validation": "Hand count vs model count per camera, day and night (Count Check page)",
     "limits": "Under-counts above ~2 p/m² (occlusion) – density-map model planned"},
    {"id": "MC-7", "name": "People-flow agent simulation (walkers)", "technique": "Individual walkers on the pedestrian network: arrivals at entry gates, shortest path to the chosen ghat on a one-way circulation, dwell for the dip, exit by another gate; speed falls with local density (Weidmann); gate capacity = width × 1.3 p/m/s, closed gates redirect walkers",
     "inputs": "Arrival rate per gate, destination shares, gate state (open / regulated / closed), pedestrian network and approach lanes, people per dot", "outputs": "Walker positions, counts and mean direction per camera counting area (VA schema), gate queues, redirected people, counter-flow / reversal",
     "training": "None (rule-based)", "validation": "Flows at gates vs capacity; density field vs the zone model",
     "limits": "Simplified interactions (no social-force collisions); used where no video is available"},
    {"id": "MC-8", "name": "Crowd simulation and drills (UC-05)", "technique": "Macroscopic pedestrian network flow (cell-transmission style) over the zone graph: links with capacity = clear width × 1.3 p/m/s × Weidmann factor shared by both directions, zones with a jam limit of 5.4 p/m²",
     "inputs": "Arrival curve and multiplier, origin shares, alternate-route share, gate regulation, holding areas, closures", "outputs": "Density per zone per minute, peak, minutes above critical, clearance time, longest queue; export to JuPedSim / Vadere",
     "training": "None", "validation": "Against the live twin's zone dynamics; exportable for microscopic cross-check",
     "limits": "Zone-level, not individual"},
    {"id": "MC-6", "name": "Crowd forecast (P-07)", "technique": "LightGBM quantile regression (+30 … +120 min) + simulation from the live state",
     "inputs": "Zone density history, day profile, calendar", "outputs": "P10 / P50 / P90 density, time to High / Critical",
     "training": "Simulation runs until trial data exists; validation gate before operators see it", "validation": "Forecast-vs-actual MAE per horizon",
     "limits": "Trained on simulation – accuracy unproven until trial days"},
]
