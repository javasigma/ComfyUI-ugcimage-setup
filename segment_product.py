import os
import cv2
import numpy as np
import torch
from mobile_sam import sam_model_registry, SamAutomaticMaskGenerator
from PIL import Image
import shutil
shutil.copy("outputs/product_transparent.png", "ComfyUI/input/product.png")
# === CONFIG ===
INPUT_PATH = "inputs/product_coffee.png"
CHECKPOINT_PATH = "checkpoints/mobile_sam.pt"
OUTPUT_MASK = "outputs/product_mask.png"
OUTPUT_TRANSPARENT = "outputs/product_transparent.png"

# Check GPU availability
device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print(f"🖥️ Using device: {device}")

if torch.cuda.is_available():
    print(f"🎮 GPU: {torch.cuda.get_device_name()}")
    print(f"🎮 GPU Memory: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")
else:
    print("⚠️ No GPU detected, falling back to CPU")

# Load image
image = cv2.imread(INPUT_PATH)
if image is None:
    raise FileNotFoundError(f"❌ Input image not found at: {INPUT_PATH}")
print("✅ Image loaded.")

# Convert and resize
image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
h, w = image_rgb.shape[:2]
MAX_DIM = 800
if max(h, w) > MAX_DIM:
    scale = MAX_DIM / max(h, w)
    image_rgb = cv2.resize(image_rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    print(f"🖼️ Resized to: {image_rgb.shape[1]}x{image_rgb.shape[0]}")

# Load MobileSAM with GPU
print("⏳ Loading MobileSAM...")
sam = sam_model_registry["vit_t"](checkpoint=CHECKPOINT_PATH)
sam.to(device=device)  # Move model to GPU
sam.eval()

# Generate masks
print("🔍 Generating masks...")
mask_generator = SamAutomaticMaskGenerator(
    model=sam,
    points_per_side=16,
    points_per_batch=32,
    crop_n_layers=1,
    crop_n_points_downscale_factor=2,
    min_mask_region_area=100,
)
masks = mask_generator.generate(image_rgb)

if not masks:
    raise RuntimeError("❌ No masks generated.")

# Pick largest mask
masks = sorted(masks, key=lambda x: x['area'], reverse=True)
best_mask = masks[0]['segmentation']
print(f"✅ Selected mask (area: {masks[0]['area']})")

# Save outputs
mask_uint8 = (best_mask * 255).astype(np.uint8)
cv2.imwrite(OUTPUT_MASK, mask_uint8)

# Load and resize original image to match mask dimensions
original_pil = Image.open(INPUT_PATH).convert("RGBA")
resized_original = original_pil.resize((best_mask.shape[1], best_mask.shape[0]), Image.LANCZOS)

# Apply mask
mask_pil = Image.fromarray(best_mask).convert("L")
transparent = Image.new("RGBA", resized_original.size, (0, 0, 0, 0))
transparent.paste(resized_original, mask=mask_pil)
transparent.save(OUTPUT_TRANSPARENT)
# Save transparent PNG
transparent.save(OUTPUT_TRANSPARENT)

# ✅ Auto-copy to ComfyUI input
shutil.copy(OUTPUT_TRANSPARENT, "ComfyUI/input/product.png")

print(f"🎉 SUCCESS! Outputs saved and ready for ComfyUI.")
print(f"🎉 SUCCESS! Outputs saved:")
print(f"   → {OUTPUT_MASK}")
print(f"   → {OUTPUT_TRANSPARENT}")

# Clean up GPU memory
if torch.cuda.is_available():
    torch.cuda.empty_cache()
    print("🧹 GPU memory cleared")