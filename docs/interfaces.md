# Shared interfaces (frozen contract; the orchestrator owns this file)

General rules
- Python 3.10, `PYTHONPATH=src` (source `./env.sh`). Imports like `from common.paths import DATA_RAW`.
- Every service function returns **JSON-serialisable** values only (no numpy types, no NaN/inf: use None).
- Times are ISO-8601 UTC strings ending `Z`. Distances km, speeds km/s unless the key has a unit suffix.
- Lunar frame, mission time and projections: `src/common/lunar_frame.py`. Constants: `src/common/constants.py`.
- Scenario values: `configs/mission.json` (read-only for workers).
- Downloads go to `data/raw/<domain>/`, derived files to `data/processed/<domain>/`, experiment results to `outputs/<domain>/`.
- No FastAPI code in workers; the orchestrator wraps these functions in `src/api`.

## orbit (Agent 1) — `orbit/service.py`
- `catalog_status() -> {source, source_url, retrieved_utc, count, groups:[{name,count,retrieved_utc,url,status}], newest_epoch, oldest_epoch, median_age_h, stale: bool, model: "SGP4", disclaimer}`
- `refresh(force: bool=False) -> catalog_status()`  (never re-download a group fetched < 2 h ago, even with force)
- `objects_table() -> {ids:[str], name:[], intl:[], type:[PAYLOAD|ROCKET BODY|DEBRIS|UNKNOWN], regime:[LEO|MEO|GEO|HEO|OTHER], constellation:[str|None], groups:[[str]], inc_deg:[], ecc:[], period_min:[], apogee_km:[], perigee_km:[], raan_deg:[], epoch:[]}`
- `positions(t_utc: str|None) -> {t_utc, n, ids:[str], r_ecef_km:[x0,y0,z0,x1,...] (flat), v_ecef_kms:[flat], speed_inertial_kms:[], alt_km:[], failed: int}` (same object set each call may drop propagation failures; ids says which). Must be vectorised: < 1.5 s for ~20k objects.
- `object_detail(cat_id: str, t_utc=None) -> {id,name,intl,type,regime,constellation, elements:{...OMM fields}, derived:{period_min,apogee_km,perigee_km}, state:{r_teme_km,v_teme_kms,r_ecef_km,v_ecef_kms,lat_deg,lon_deg,alt_km,speed_inertial_kms,speed_ecef_kms}, provenance:{source,retrieved_utc,element_epoch,propagation_time,data_age_h,model}}`  (KeyError if unknown id)
- `ground_track(cat_id, t_utc=None, minutes: float|None=None (default one period), step_s=30) -> {t:[], lat:[], lon:[], alt_km:[], r_ecef_km:[[x,y,z]]}`
- `passes(cat_id, station:{lat,lon,alt_m}, t_utc=None, hours=24, mask_deg=10) -> {passes:[{rise,culminate,set,duration_s,max_el_deg,az_rise_deg,az_set_deg}], station, mask_deg, element_epoch, note}`
- `pass_profile(cat_id, station, t_start, t_end, freq_hz: float|None) -> {t:[], el_deg:[], az_deg:[], range_km:[], range_rate_kms:[], doppler_hz:[]|None, freq_hz, freq_source: "user-illustrative"|None}`
- `population_analytics() -> {total, by_regime:{}, by_type:{}, by_constellation:{}, hist:{altitude_km:{edges,counts}, inclination_deg:{...}, period_min:{}, eccentricity:{}, velocity_kms:{}, raan_deg:{}}, alt_inc_heatmap:{alt_edges, inc_edges, counts[alt][inc]}, shells:[{alt_lo,alt_hi,count,density_per_1e9_km3}], note}`
- `parking_orbit_report(alt_km, inc_deg, raan_deg=0, ecc=0) -> {query, band_km, neighbours_count, density_percentile, nearby:[{id,name,type,perigee_km,apogee_km,inc_deg}], shell_profile:[...], caveats:[...]}`

## space_traffic (Agent 1) — `space_traffic/service.py`
- `socrates(refresh=False) -> {source_url, retrieved_utc, available: bool, rows:[{primary_id,primary_name,secondary_id,secondary_name,tca,min_range_km,rel_speed_kms,max_probability|None,dilution_km|None}], note}`
- `screen(group_or_ids="stations", hours=24, threshold_km=10, max_objects=400) -> {n_objects, n_pairs_possible, n_pairs_refined, horizon_h, candidates:[{a_id,a_name,b_id,b_name,tca,miss_km,rel_speed_kms}], closest_track:{t_s:[], rel_km:[[x,y,z]]}|None, elapsed_s, disclaimer}`

## rocket / mission / lunar_orbit (Agent 2)
`rocket/service.py`
- `default_vehicle() -> {name, payload_kg, fairing_kg, fairing_jettison_alt_km, diameter_m, cd, stages:[{name,dry_kg,prop_kg,thrust_kN,isp_s}], ...}` (illustrative; burn time derives from prop/mass flow)
- `simulate(vehicle: dict|None, target_alt_km=200) -> {series:{t_s,alt_km,downrange_km,vel_ms,accel_g,mass_kg,q_kpa,fpa_deg,x_km,y_km,stage}, events:[{t_s,name,alt_km,vel_ms}], orbit:{achieved:bool,perigee_km,apogee_km,velocity_ms,circular_velocity_ms}, dv:{ideal_per_stage_ms,ideal_total_ms,gravity_loss_ms,drag_loss_ms,steering_loss_ms}, payload_kg, remaining_prop_kg, assumptions:[str]}`

`mission/transfer.py`
- `translunar(parking_alt_km=200, dv_offset_ms=0.0, perilune_alt_km=100, vehicle_remaining_dv_ms=None) -> {v_circ_ms, v_esc_ms, dv_tli_ms, tof_h, reaches_moon:bool, arrival:{v_inf_kms, perilune_alt_km|None, loi_dv_ms|None}, trajectory:{t_h:[], x_km:[], y_km:[], moon_x_km:[], moon_y_km:[]}, method, assumptions:[]}` (Earth-centred planar frame)

`lunar_orbit/constellation.py`
- `Constellation(config: dict)` with `.ids: list[str]`, `.positions_mcmf(t_s: np.ndarray) -> np.ndarray (n_t, n_sat, 3) km`, `.periods_s: list[float]`. config = `configs/mission.json["constellation"]` schema.
- `look_angles(site_lat, site_lon, sat_xyz_mcmf (...,3), site_alt_km=0.0) -> (el_deg, az_deg, range_km)` numpy arrays (az clockwise from north)

`lunar_orbit/service.py`
- `default_constellation() -> dict`
- `propagate(config=None, duration_h=24, step_s=300) -> {t_s, satellites:[{id, period_h, r_mcmf_km:[[x,y,z]], lat, lon, alt_km}]}`
- `coverage(config=None, site:{lat,lon}|None, duration_h=72, step_s=300) -> {site, mask_deg, grid:{lat:[], lon:[], fraction[lat][lon], mean_visible[lat][lon]}, timeline:{t_s, visible_count, active_sat:[id|None], el_deg:{id:[]}}, availability_pct, gaps:[{start_s,end_s}], longest_gap_s, handovers:[{t_s,from,to}]}` (grid covers lat -90..-60)

`mission/timeline.py`
- `build_timeline(rocket_result, transfer_result, coverage_result, rover_summary: dict|None) -> {phases:[{id,name,start_utc,end_utc,t_rel_h (from launch),description,view: "rocket"|"transfer"|"lunar"|"rover"}], events:[{t_rel_h,utc,phase,kind,text}]}`. rover_summary = `{strategy, length_m, time_h, comm_pct, energy_wh, feasible, events:[{t_s,kind,text}]}`; events t_s relative to surface epoch.

## terrain / rover (Agent 3)
`terrain/service.py`
- `terrain_meta() -> {source, product, url, is_synthetic: bool, resolution_m, nominal_resolution_m, interpolated_fraction, shape:[ny,nx], projection, extent_m:{xmin,xmax,ymin,ymax}, center:{lat,lon}, elev_min_m, elev_max_m}`
- `terrain_grid(max_size=256, constellation: dict|None=None) -> {width,height,cell_m, elevation_m:[flat row-major, row 0 = ymax/top], slope_deg:[], roughness_m:[], hazard:[0/1], illumination:[0..1], comm:[0..1]}`

`rover/service.py`
- `default_rover() -> {mass_kg, length_m, width_m, speed_mps, max_slope_deg, battery_wh, solar_w, hotel_w, comm_w, start:[u,v], goal:[u,v], weights:{...}}` where u,v in [0,1] are fractions across the terrain grid (u = column/left→right, v = row/top→bottom)
- `plan(request: dict|None, constellation: dict|None=None) -> {grid:{width,height,cell_m}, start, goal, strategies:[{key: shortest|terrain|energy_solar|full (optionally rrt_star/dijkstra), label, found:bool, path_uv:[[u,v]], path_elev_m:[], metrics:{length_m,time_h,max_slope_deg,mean_slope_deg,slope_exposure_m,risk_cost,energy_drive_wh,energy_net_wh,illumination_pct,comm_pct,blackout_min,longest_blackout_min,feasible:bool,min_battery_wh,compute_s}, profile:{dist_m,t_s,elev_m,slope_deg,battery_wh,visible_relays,sunlit}, events:[{t_s,kind,text}]}], weights, assumptions:[]}`
