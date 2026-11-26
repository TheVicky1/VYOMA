import os
import math
import numpy as np
from PIL import Image, ImageFilter

output_dir = "vyoma-frontend/marketing/public/textures"
os.makedirs(output_dir, exist_ok=True)

# 1. Load base textures
surf_path = os.path.join(output_dir, "earth_surface_2048.jpg")
spec_path = os.path.join(output_dir, "earth_specular_2048.jpg")
cld_path = os.path.join(output_dir, "earth_clouds_2048.jpg")

print("Loading base textures...")
surf_img = Image.open(surf_path).convert("RGB")
spec_img = Image.open(spec_path).convert("L")
cld_img = Image.open(cld_path).convert("L")

GLOBAL_W, GLOBAL_H = 4096, 2048

surf_4k = surf_img.resize((GLOBAL_W, GLOBAL_H), Image.Resampling.LANCZOS)
spec_4k = spec_img.resize((GLOBAL_W, GLOBAL_H), Image.Resampling.LANCZOS)
cld_4k = cld_img.resize((GLOBAL_W, GLOBAL_H), Image.Resampling.LANCZOS)

surf_np = np.array(surf_4k, dtype=np.float32) / 255.0
water_mask = np.array(spec_4k, dtype=np.float32) / 255.0
land_mask = 1.0 - water_mask
cld_np = np.array(cld_4k, dtype=np.float32) / 255.0

print("Synthesizing nighttime base albedo...")
# Base nighttime ocean: deep midnight blue [0.012, 0.024, 0.065]
ocean_color = np.zeros_like(surf_np)
ocean_color[:, :, 0] = 0.010
ocean_color[:, :, 1] = 0.022
ocean_color[:, :, 2] = 0.060
ocean_color += surf_np * 0.035

# Base nighttime land: dark charcoal-slate [0.028, 0.035, 0.048]
land_topo = np.mean(surf_np, axis=2, keepdims=True)
land_color = np.zeros_like(surf_np)
land_color[:, :, 0] = 0.024 + land_topo[:, :, 0] * 0.030
land_color[:, :, 1] = 0.030 + land_topo[:, :, 0] * 0.036
land_color[:, :, 2] = 0.042 + land_topo[:, :, 0] * 0.042

water_mask_3d = np.repeat(water_mask[:, :, np.newaxis], 3, axis=2)
base_night = ocean_color * water_mask_3d + land_color * (1.0 - water_mask_3d)

# 2. Build city lights map (emissive urban illumination)
print("Synthesizing realistic global and regional city lights...")
lights_map = np.zeros((GLOBAL_H, GLOBAL_W, 3), dtype=np.float32)

def lat_lon_to_uv(lat, lon):
    u = (lon + 180.0) / 360.0
    v = (90.0 - lat) / 180.0
    return u, v

def add_city(lat, lon, radius_km, intensity=1.0, color=(1.0, 0.85, 0.55)):
    u, v = lat_lon_to_uv(lat, lon)
    cx = int(u * GLOBAL_W)
    cy = int(v * GLOBAL_H)
    r_pix = max(2, int((radius_km / 40075.0) * GLOBAL_W))
    y_min, y_max = max(0, cy - r_pix * 3), min(GLOBAL_H, cy + r_pix * 3)
    x_min, x_max = max(0, cx - r_pix * 3), min(GLOBAL_W, cx + r_pix * 3)

    for y in range(y_min, y_max):
        dy = (y - cy)
        for x in range(x_min, x_max):
            dx = (x - cx)
            dist2 = dx * dx + dy * dy
            if dist2 < (r_pix * 3) ** 2:
                factor = math.exp(-dist2 / (2.0 * (r_pix * 0.8) ** 2)) * intensity
                if land_mask[y, x] > 0.12 or factor > 0.35:
                    for c in range(3):
                        lights_map[y, x, c] += factor * color[c]

def add_corridor(lat1, lon1, lat2, lon2, steps=20, width_km=15, intensity=0.5):
    for i in range(steps + 1):
        t = i / steps
        lat = lat1 + (lat2 - lat1) * t
        lon = lon1 + (lon2 - lon1) * t
        add_city(lat, lon, width_km, intensity * (0.6 + 0.4 * math.sin(i * 1.5)))

# Global Hubs
global_cities = [
    (35.6762, 139.6503, 130, 1.4), # Tokyo
    (31.2304, 121.4737, 120, 1.3), # Shanghai
    (39.9042, 116.4074, 110, 1.3), # Beijing
    (37.5665, 126.9780, 90, 1.2),  # Seoul
    (22.3193, 114.1694, 70, 1.4),  # Hong Kong
    (1.3521, 103.8198, 55, 1.5),   # Singapore
    (13.7563, 100.5018, 75, 1.1),  # Bangkok
    (25.2048, 55.2708, 80, 1.5),   # Dubai
    (24.7136, 46.6753, 85, 1.2),   # Riyadh
    (30.0444, 31.2357, 95, 1.2),   # Cairo
    (51.5074, -0.1278, 110, 1.4),  # London
    (48.8566, 2.3522, 95, 1.3),    # Paris
    (52.5200, 13.4050, 75, 1.1),   # Berlin
    (41.9028, 12.4964, 65, 1.1),   # Rome
    (55.7558, 37.6173, 105, 1.3),  # Moscow
    (40.7128, -74.0060, 140, 1.5), # New York
    (34.0522, -118.2437, 130, 1.4),# Los Angeles
    (41.8781, -87.6298, 110, 1.2), # Chicago
]
for lat, lon, rad, inten in global_cities:
    add_city(lat, lon, rad, inten)

# Indian Megacities & Secondary Hubs
india_cities = [
    (28.6139, 77.2090, 150, 2.2, (1.0, 0.94, 0.80)),  # Delhi NCR
    (19.0760, 72.8777, 120, 2.1, (1.0, 0.92, 0.75)),  # Mumbai MMR
    (12.9716, 77.5946, 105, 2.0, (1.0, 0.90, 0.70)),  # Bengaluru
    (17.3850, 78.4867, 100, 1.9, (1.0, 0.90, 0.70)),  # Hyderabad
    (13.0827, 80.2707, 95, 1.9, (1.0, 0.90, 0.70)),   # Chennai
    (22.5726, 88.3639, 105, 1.9, (1.0, 0.88, 0.65)),  # Kolkata
    (23.0225, 72.5714, 85, 1.8, (1.0, 0.88, 0.65)),   # Ahmedabad & Gandhinagar
    (18.5204, 73.8567, 80, 1.8, (1.0, 0.88, 0.65)),   # Pune
    (21.1702, 72.8311, 70, 1.7, (1.0, 0.86, 0.62)),   # Surat
    (26.8467, 80.9462, 80, 1.7, (1.0, 0.88, 0.65)),   # Lucknow
    (26.4499, 80.3319, 75, 1.6, (1.0, 0.86, 0.62)),   # Kanpur
    (26.9124, 75.7873, 75, 1.6, (1.0, 0.86, 0.62)),   # Jaipur
    (21.1458, 79.0882, 70, 1.6, (1.0, 0.86, 0.62)),   # Nagpur
    (25.5941, 85.1376, 70, 1.6, (1.0, 0.86, 0.62)),   # Patna
    (25.3176, 82.9739, 65, 1.5, (1.0, 0.86, 0.62)),   # Varanasi
    (30.7333, 76.7794, 70, 1.6, (1.0, 0.88, 0.65)),   # Chandigarh
    (31.6340, 74.8723, 60, 1.4, (1.0, 0.86, 0.62)),   # Amritsar
    (27.1767, 78.0081, 65, 1.5, (1.0, 0.86, 0.62)),   # Agra
    (22.3072, 73.1812, 60, 1.5, (1.0, 0.86, 0.62)),   # Vadodara
    (22.7196, 75.8577, 65, 1.5, (1.0, 0.86, 0.62)),   # Indore
    (23.2599, 77.4126, 60, 1.4, (1.0, 0.86, 0.62)),   # Bhopal
    (11.0168, 76.9558, 60, 1.4, (1.0, 0.86, 0.62)),   # Coimbatore
    (9.9312, 76.2673, 60, 1.5, (1.0, 0.86, 0.62)),    # Kochi
    (17.6868, 83.2185, 65, 1.5, (1.0, 0.86, 0.62)),   # Visakhapatnam
    (20.2961, 85.8245, 60, 1.4, (1.0, 0.86, 0.62)),   # Bhubaneswar
    (26.1445, 91.7362, 55, 1.3, (1.0, 0.86, 0.62)),   # Guwahati
    (15.2993, 74.1240, 50, 1.3, (1.0, 0.86, 0.62)),   # Goa
    (8.5241, 76.9366, 50, 1.3, (1.0, 0.86, 0.62)),    # Thiruvananthapuram
    (6.9271, 79.8612, 65, 1.4, (1.0, 0.86, 0.62)),    # Colombo
    (23.8103, 90.4125, 85, 1.6, (1.0, 0.86, 0.62)),   # Dhaka
    (24.8607, 67.0011, 90, 1.6, (1.0, 0.86, 0.62)),   # Karachi
    (31.5204, 74.3587, 85, 1.6, (1.0, 0.86, 0.62)),   # Lahore
]
for city in india_cities:
    add_city(city[0], city[1], city[2], city[3], city[4])

# National Highway Corridors
add_corridor(28.61, 77.21, 27.18, 78.01, steps=8, width_km=28, intensity=0.8) # Delhi - Agra
add_corridor(27.18, 78.01, 26.45, 80.33, steps=10, width_km=28, intensity=0.7) # Agra - Kanpur
add_corridor(26.45, 80.33, 26.85, 80.95, steps=5, width_km=35, intensity=0.9)  # Kanpur - Lucknow
add_corridor(26.45, 80.33, 25.44, 81.84, steps=8, width_km=26, intensity=0.7) # Kanpur - Prayagraj
add_corridor(25.44, 81.84, 25.32, 82.97, steps=6, width_km=26, intensity=0.7) # Prayagraj - Varanasi
add_corridor(25.32, 82.97, 25.59, 85.14, steps=10, width_km=26, intensity=0.7) # Varanasi - Patna
add_corridor(25.59, 85.14, 22.57, 88.36, steps=14, width_km=28, intensity=0.7) # Patna - Kolkata

add_corridor(28.61, 77.21, 26.91, 75.79, steps=10, width_km=30, intensity=0.8) # Delhi - Jaipur
add_corridor(26.91, 75.79, 23.02, 72.57, steps=16, width_km=25, intensity=0.7) # Jaipur - Ahmedabad
add_corridor(23.02, 72.57, 22.31, 73.18, steps=5, width_km=40, intensity=1.0)  # Ahmedabad - Vadodara
add_corridor(22.31, 73.18, 21.17, 72.83, steps=6, width_km=40, intensity=1.0)  # Vadodara - Surat
add_corridor(21.17, 72.83, 19.08, 72.88, steps=10, width_km=45, intensity=1.1) # Surat - Mumbai

add_corridor(19.08, 72.88, 18.52, 73.86, steps=6, width_km=50, intensity=1.2)  # Mumbai - Pune Expressway
add_corridor(18.52, 73.86, 12.97, 77.59, steps=20, width_km=25, intensity=0.7) # Pune - Bengaluru
add_corridor(12.97, 77.59, 13.08, 80.27, steps=10, width_km=35, intensity=0.9) # Bengaluru - Chennai
add_corridor(17.39, 78.49, 12.97, 77.59, steps=15, width_km=26, intensity=0.7) # Hyderabad - Bengaluru
add_corridor(17.39, 78.49, 18.52, 73.86, steps=16, width_km=26, intensity=0.7) # Hyderabad - Pune

# Indo-Gangetic Plains & Deccan Plateau Towns
np.random.seed(101)
u_min_ig, v_min_ig = lat_lon_to_uv(32.5, 72.5)
u_max_ig, v_max_ig = lat_lon_to_uv(21.5, 90.0)
x_min_ig, x_max_ig = int(u_min_ig * GLOBAL_W), int(u_max_ig * GLOBAL_W)
y_min_ig, y_max_ig = int(v_min_ig * GLOBAL_H), int(v_max_ig * GLOBAL_H)

for _ in range(4500):
    rx = np.random.randint(x_min_ig, x_max_ig)
    ry = np.random.randint(y_min_ig, y_max_ig)
    if land_mask[ry, rx] > 0.45:
        lights_map[ry, rx, 0] += np.random.uniform(0.35, 0.9)
        lights_map[ry, rx, 1] += np.random.uniform(0.28, 0.75)
        lights_map[ry, rx, 2] += np.random.uniform(0.15, 0.42)

lights_blur = Image.fromarray((np.clip(lights_map, 0, 1) * 255).astype(np.uint8))
lights_diffuse = lights_blur.filter(ImageFilter.GaussianBlur(radius=1.8))
lights_diffuse_np = np.array(lights_diffuse, dtype=np.float32) / 255.0

final_night = base_night + lights_diffuse_np * 1.8 + lights_map * 0.95
final_night = np.clip(final_night, 0.0, 1.0)

print("Saving global 4K nighttime Earth texture...")
global_night_img = Image.fromarray((final_night * 255).astype(np.uint8))
global_night_img.save(os.path.join(output_dir, "earth_night_global_4k.jpg"), quality=94, optimize=True)
global_night_img.save(os.path.join(output_dir, "earth_night_global_4k.webp"), quality=92)

# --- EXACT MATHEMATICAL ISOTROPIC BOUNDING BOXES ---
# LOD 1: Delta_phi = 45 deg, Delta_lambda = 90 deg (2:1 aspect ratio)
# lon in [34.0, 124.0] => u in [0.594444, 0.844444]
# lat in [-0.5, 44.5]  => v in [0.252778, 0.502778]
u1_min, v1_min = (34.0 + 180.0) / 360.0, (90.0 - 44.5) / 180.0
u1_max, v1_max = (124.0 + 180.0) / 360.0, (90.0 - (-0.5)) / 180.0
x1_min, x1_max = int(round(u1_min * GLOBAL_W)), int(round(u1_max * GLOBAL_W))
y1_min, y1_max = int(round(v1_min * GLOBAL_H)), int(round(v1_max * GLOBAL_H))

print(f"LOD 1 crop: x [{x1_min}, {x1_max}], y [{y1_min}, {y1_max}], size: {x1_max - x1_min}x{y1_max - y1_min}")
lod1_crop = global_night_img.crop((x1_min, y1_min, x1_max, y1_max))
# Save at 2048 x 1024 (2:1 ratio)
lod1_tile = lod1_crop.resize((2048, 1024), Image.Resampling.LANCZOS)
lod1_tile = lod1_tile.filter(ImageFilter.UnsharpMask(radius=1.5, percent=120, threshold=2))
lod1_tile.save(os.path.join(output_dir, "earth_india_regional_lod1_4k.jpg"), quality=94, optimize=True)
lod1_tile.save(os.path.join(output_dir, "earth_india_regional_lod1_4k.webp"), quality=92)

# LOD 2: Delta_phi = 22.5 deg, Delta_lambda = 45 deg (2:1 aspect ratio)
# lon in [56.5, 101.5] => u in [0.656944, 0.781944]
# lat in [10.75, 33.25] => v in [0.315278, 0.440278]
u2_min, v2_min = (56.5 + 180.0) / 360.0, (90.0 - 33.25) / 180.0
u2_max, v2_max = (101.5 + 180.0) / 360.0, (90.0 - 10.75) / 180.0
x2_min, x2_max = int(round(u2_min * GLOBAL_W)), int(round(u2_max * GLOBAL_W))
y2_min, y2_max = int(round(v2_min * GLOBAL_H)), int(round(v2_max * GLOBAL_H))

print(f"LOD 2 crop: x [{x2_min}, {x2_max}], y [{y2_min}, {y2_max}], size: {x2_max - x2_min}x{y2_max - y2_min}")
lod2_crop = global_night_img.crop((x2_min, y2_min, x2_max, y2_max))
# Save at 2048 x 1024 (2:1 ratio)
lod2_tile = lod2_crop.resize((2048, 1024), Image.Resampling.LANCZOS)
lod2_tile = lod2_tile.filter(ImageFilter.UnsharpMask(radius=2, percent=140, threshold=2))
lod2_tile.save(os.path.join(output_dir, "earth_india_close_lod2_4k.jpg"), quality=94, optimize=True)
lod2_tile.save(os.path.join(output_dir, "earth_india_close_lod2_4k.webp"), quality=92)

# Cloud map
print("Generating Cloud Texture...")
cld_np_blur = np.clip(cld_np * 1.15, 0.0, 1.0)
cld_img_l = Image.fromarray((cld_np_blur * 255).astype(np.uint8), mode="L")
cld_img_l.save(os.path.join(output_dir, "earth_clouds_4k.jpg"), quality=90)
cld_img_l.save(os.path.join(output_dir, "earth_clouds_4k.webp"), quality=90)

# Relief & Specular Map
print("Generating Earth Relief & Ocean Roughness Map...")
relief_np = np.zeros((GLOBAL_H, GLOBAL_W, 3), dtype=np.uint8)
relief_np[:, :, 0] = (water_mask * 255).astype(np.uint8)        # R: Water mask (specular)
relief_np[:, :, 1] = (cld_np_blur * 255).astype(np.uint8)       # G: Cloud coverage
relief_np[:, :, 2] = (land_topo[:, :, 0] * land_mask * 255).astype(np.uint8) # B: Terrain relief
relief_img = Image.fromarray(relief_np, mode="RGB")
relief_img.save(os.path.join(output_dir, "earth_global_relief_4k.jpg"), quality=90)
relief_img.save(os.path.join(output_dir, "earth_global_relief_4k.webp"), quality=90)

print("Done! All textures generated perfectly.")
