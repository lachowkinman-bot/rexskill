import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo
try:
    ROOT
except NameError:
    pass
ROOT = os.environ.get("CITY_INTRO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for cname in ("nanping", "jiujiang", "shenzhen"):
    d = json.load(open(os.path.join(ROOT, "cities", cname, "data.json"), encoding="utf-8"))
    bb = d["core"]
    q = f'''[out:json][timeout:600];(way["highway"~"^(tertiary|residential|unclassified|living_street|service|primary|secondary|trunk)$"]({bb[1]},{bb[0]},{bb[3]},{bb[2]}););out geom;'''
    p = os.path.join(ROOT, "cities", cname, "assets", "osm_roads_all.json")
    if os.path.exists(p):
        print(f"[{cname}] roads_all cached", flush=True); continue
    t0=time.time()
    data = geo.overpass(q, f"{cname}_roads_all")
    json.dump(data, open(p, "w", encoding="utf-8"))
    print(f"[{cname}] roads_all {len(data.get('elements',[]))} in {time.time()-t0:.0f}s", flush=True)
print("ROADS ALL DONE", flush=True)
