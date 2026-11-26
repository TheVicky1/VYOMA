import os
import numpy as np
from PIL import Image, ImageFilter

output_dir = "vyoma-frontend/marketing/public/textures"
os.makedirs(output_dir, exist_ok=True)

print("Loading 8K authentic NASA Black Marble night map...")
night_8k = Image.open("/tmp/8k_earth_nightmap.jpg").convert("RGB")
clouds_8k = Image.open("/tmp/8k_earth_clouds.jpg").convert("L")

W_8K, H_8K = night_8k.size
print(f"8K dimensions: {W_8K}x{H_8K}")

# 1. Global 4K Nighttime Earth
# Scale to 4096 x 2048 for GPU memory and crispness
print("Generating Global 4K authentic night map...")
night_4k = night_8k.resize((4096, 2048), Image.Resampling.LANCZOS)

# Deepen the oceans to pure midnight black/navy (#010308 to #030612) like the user's reference
# while preserving and slightly boosting the brilliant golden/white city lights
night_arr = np.array(night_4k, dtype=np.float32) / 255.0

# In authentic NASA night map:
# Oceans have R ~ 0.03, G ~ 0.04, B ~ 0.08
# City lights have R, G, B > 0.25
# Let's calibrate:
# Darken background to rich charcoal/midnight navy
luma = 0.299 * night_arr[:, :, 0] + 0.587 * night_arr[:, :, 1] + 0.114 * night_arr[:, :, 2]
is_light = np.clip((luma - 0.04) / 0.15, 0.0, 1.0)

# Deep midnight tones for background:
dark_bg = night_arr * 0.42
# Boost city lights for authentic brilliance and warm golden tone:
lights = night_arr.copy()
lights[:, :, 0] = np.clip(lights[:, :, 0] * 1.55, 0.0, 1.0) # Warm gold/amber
lights[:, :, 1] = np.clip(lights[:, :, 1] * 1.35, 0.0, 1.0)
lights[:, :, 2] = np.clip(lights[:, :, 2] * 0.95, 0.0, 1.0)

is_light_3d = np.repeat(is_light[:, :, np.newaxis], 3, axis=2)
calibrated_night = dark_bg * (1.0 - is_light_3d) + lights * is_light_3d
calibrated_night = np.clip(calibrated_night, 0.0, 1.0)

global_night_img = Image.fromarray((calibrated_night * 255).astype(np.uint8))
global_night_img.save(os.path.join(output_dir, "earth_night_global_4k.jpg"), quality=94, optimize=True)
global_night_img.save(os.path.join(output_dir, "earth_night_global_4k.webp"), quality=92)
# Backup legacy name
global_night_img.save(os.path.join(output_dir, "lroc_global_4k.jpg"), quality=94, optimize=True)
print("Global 4K saved.")

# 2. Regional LOD 1: South Asia / India Basin
# Exact isotropic equirectangular bounding box:
# lon in [34.0, 124.0] => u in [0.594444, 0.844444]
# lat in [-0.5, 44.5]  => v in [0.252778, 0.502778]
print("Extracting Regional LOD 1 India Basin directly from native 8K NASA data...")
u1_min, v1_min = (34.0 + 180.0) / 360.0, (90.0 - 44.5) / 180.0
u1_max, v1_max = (124.0 + 180.0) / 360.0, (90.0 - (-0.5)) / 180.0
x1_min, x1_max = int(round(u1_min * W_8K)), int(round(u1_max * W_8K))
y1_min, y1_max = int(round(v1_min * H_8K)), int(round(v1_max * H_8K))

print(f"LOD 1 crop from 8K: x [{x1_min}, {x1_max}], y [{y1_min}, {y1_max}], size: {x1_max - x1_min}x{y1_max - y1_min}")
lod1_crop = night_8k.crop((x1_min, y1_min, x1_max, y1_max))
# Process LOD 1
lod1_arr = np.array(lod1_crop, dtype=np.float32) / 255.0
luma1 = 0.299 * lod1_arr[:, :, 0] + 0.587 * lod1_arr[:, :, 1] + 0.114 * lod1_arr[:, :, 2]
is_light1 = np.clip((luma1 - 0.04) / 0.15, 0.0, 1.0)[:, :, np.newaxis]
lod1_cal = (lod1_arr * 0.42) * (1.0 - is_light1) + (lod1_arr * 1.45) * is_light1
lod1_cal = np.clip(lod1_cal, 0.0, 1.0)
lod1_img = Image.fromarray((lod1_cal * 255).astype(np.uint8)).resize((2048, 1024), Image.Resampling.LANCZOS)
lod1_img = lod1_img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=120, threshold=2))
lod1_img.save(os.path.join(output_dir, "earth_india_regional_lod1_4k.jpg"), quality=94, optimize=True)
lod1_img.save(os.path.join(output_dir, "earth_india_regional_lod1_4k.webp"), quality=92)
lod1_img.save(os.path.join(output_dir, "lroc_regional_lod1_4k.jpg"), quality=94, optimize=True)
print("Regional LOD 1 saved.")

# 3. Close LOD 2: Subcontinent Core (India, Himalayas, Sri Lanka, Arabian Sea, Bay of Bengal)
# Exact isotropic equirectangular bounding box:
# lon in [56.5, 101.5] => u in [0.656944, 0.781944]
# lat in [10.75, 33.25] => v in [0.315278, 0.440278]
print("Extracting Close LOD 2 Subcontinent Core directly from native 8K NASA data...")
u2_min, v2_min = (56.5 + 180.0) / 360.0, (90.0 - 33.25) / 180.0
u2_max, v2_max = (101.5 + 180.0) / 360.0, (90.0 - 10.75) / 180.0
x2_min, x2_max = int(round(u2_min * W_8K)), int(round(u2_max * W_8K))
y2_min, y2_max = int(round(v2_min * H_8K)), int(round(v2_max * H_8K))

print(f"LOD 2 crop from 8K: x [{x2_min}, {x2_max}], y [{y2_min}, {y2_max}], size: {x2_max - x2_min}x{y2_max - y2_min}")
lod2_crop = night_8k.crop((x2_min, y2_min, x2_max, y2_max))
# Process LOD 2
lod2_arr = np.array(lod2_crop, dtype=np.float32) / 255.0
luma2 = 0.299 * lod2_arr[:, :, 0] + 0.587 * lod2_arr[:, :, 1] + 0.114 * lod2_arr[:, :, 2]
is_light2 = np.clip((luma2 - 0.04) / 0.15, 0.0, 1.0)[:, :, np.newaxis]
lod2_cal = (lod2_arr * 0.42) * (1.0 - is_light2) + (lod2_arr * 1.55) * is_light2
lod2_cal = np.clip(lod2_cal, 0.0, 1.0)
lod2_img = Image.fromarray((lod2_cal * 255).astype(np.uint8)).resize((2048, 1024), Image.Resampling.LANCZOS)
lod2_img = lod2_img.filter(ImageFilter.UnsharpMask(radius=2.0, percent=140, threshold=2))
lod2_img.save(os.path.join(output_dir, "earth_india_close_lod2_4k.jpg"), quality=94, optimize=True)
lod2_img.save(os.path.join(output_dir, "earth_india_close_lod2_4k.webp"), quality=92)
lod2_img.save(os.path.join(output_dir, "lroc_close_lod2_4k.jpg"), quality=94, optimize=True)
print("Close LOD 2 saved.")

# 4. Realistic Cloud & Relief Map
print("Generating Cloud and Specular Relief maps from 8K clouds...")
clouds_4k = clouds_8k.resize((4096, 2048), Image.Resampling.LANCZOS)
cld_np = np.array(clouds_4k, dtype=np.float32) / 255.0

# Ocean mask from specular map
spec_path = os.path.join(output_dir, "earth_specular_2048.jpg")
spec_img = Image.open(spec_path).convert("L").resize((4096, 2048), Image.Resampling.LANCZOS)
water_mask = np.array(spec_img, dtype=np.float32) / 255.0

relief_np = np.zeros((2048, 4096, 3), dtype=np.uint8)
relief_np[:, :, 0] = (water_mask * 255).astype(np.uint8)          # R: Water mask
relief_np[:, :, 1] = (np.clip(cld_np * 1.2, 0, 1) * 255).astype(np.uint8) # G: Cloud mask
relief_np[:, :, 2] = ((1.0 - water_mask) * 128).astype(np.uint8) # B: Land elevation

relief_img = Image.fromarray(relief_np, mode="RGB")
relief_img.save(os.path.join(output_dir, "earth_global_relief_4k.jpg"), quality=90)
relief_img.save(os.path.join(output_dir, "earth_global_relief_4k.webp"), quality=90)
relief_img.save(os.path.join(output_dir, "ldem_global_relief.jpg"), quality=90)
print("Relief map saved.")

print("All real NASA Black Marble assets processed successfully!")
