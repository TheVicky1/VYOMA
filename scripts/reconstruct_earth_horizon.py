import numpy as np
from PIL import Image, ImageFilter
import os

ref_path = "/Users/harshitagupta/.gemini/antigravity/brain/765cd22f-0479-45cc-ac45-4776aa772b9e/.user_uploaded/media_1795714559375_78870e8e.jpg"
output_dir = "vyoma-frontend/marketing/public/textures"
os.makedirs(output_dir, exist_ok=True)

ref_img = Image.open(ref_path).convert("RGB")
print(f"Original reference size: {ref_img.size}")

# Target high-resolution dimensions for desktop/retina displays: 2560 x 1440 (16:9)
TARGET_W, TARGET_H = 2560, 1440

# High-quality upscale with Lanczos
upscaled = ref_img.resize((TARGET_W, TARGET_H), Image.Resampling.LANCZOS)

# Convert to float array
arr = np.array(upscaled, dtype=np.float32)

# Background color of the website #050507
BG_R, BG_G, BG_B = 5.0, 5.0, 7.0

# Analyze the image luminance
luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

# 1. Subtle enhancement of authentic city lights:
# Where city lights are warm golden/white and on the planet surface
is_city_light = np.clip((luma - 50.0) / 70.0, 0.0, 1.0)
y_coords = np.arange(TARGET_H)[:, np.newaxis]
# City lights only on the lower 60% of the image (below the atmospheric peak)
surface_region = np.clip((y_coords - 550) / 100.0, 0.0, 1.0)
city_light_mask = is_city_light * surface_region

# Sharpen the surface city lights with an unsharp mask layer
sharp_layer = upscaled.filter(ImageFilter.UnsharpMask(radius=2.0, percent=160, threshold=3))
sharp_arr = np.array(sharp_layer, dtype=np.float32)

arr = arr * (1.0 - city_light_mask[:, :, np.newaxis] * 0.7) + sharp_arr * (city_light_mask[:, :, np.newaxis] * 0.7)

# 2. Smooth space fade at top and sides:
# The space above y < 350 should seamlessly merge into exact BG [5, 5, 7]
# Create smooth radial/vertical space falloff
top_fade = np.clip((y_coords - 150) / 250.0, 0.0, 1.0)
# Bottom fade into dark space
bottom_fade = np.clip((1380 - y_coords) / 300.0, 0.0, 1.0)
# Side fade
x_coords = np.arange(TARGET_W)[np.newaxis, :]
left_fade = np.clip(x_coords / 150.0, 0.0, 1.0)
right_fade = np.clip((TARGET_W - x_coords) / 150.0, 0.0, 1.0)
edge_mask = left_fade * right_fade * bottom_fade

# Where the image is dark (space), ensure it converges to BG
space_mask = np.clip(1.0 - (luma / 18.0), 0.0, 1.0) * (1.0 - top_fade * 0.5)

bg_fill = np.zeros_like(arr)
bg_fill[:, :, 0] = BG_R
bg_fill[:, :, 1] = BG_G
bg_fill[:, :, 2] = BG_B

arr = arr * (1.0 - space_mask[:, :, np.newaxis]) + bg_fill * space_mask[:, :, np.newaxis]

# Bottom fade to exact BG
fade_out_bottom = np.clip((y_coords - 1100) / 280.0, 0.0, 1.0)
arr = arr * (1.0 - fade_out_bottom[:, :, np.newaxis]) + bg_fill * fade_out_bottom[:, :, np.newaxis]

arr = np.clip(arr, 0.0, 255.0).astype(np.uint8)
final_img = Image.fromarray(arr)

# Save crisp 4K/2K WebP and JPG
webp_path = os.path.join(output_dir, "earth_atmospheric_horizon.webp")
jpg_path = os.path.join(output_dir, "earth_atmospheric_horizon.jpg")

final_img.save(webp_path, quality=95, method=6)
final_img.save(jpg_path, quality=95, optimize=True)

print(f"Saved high-res reconstructed Earth horizon to {webp_path} and {jpg_path}")
print(f"Dimensions: {TARGET_W}x{TARGET_H}, size: {os.path.getsize(webp_path)/1024:.1f} KB")
