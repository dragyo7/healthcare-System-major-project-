"""
Generate synthetic de-identified prescription test assets for OCR pipeline verification.
Tests:
1. Clean high-contrast synthetic prescription (PNG)
2. JPEG format synthetic prescription (JPEG)
3. Rotated prescription (90 degrees)
4. Corrupt magic bytes (text content with .png extension)
5. Oversized image (> 5.1 MB exceeding 5MB limit)
"""

import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUTPUT_DIR = Path("scratch/ocr_test_assets")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def generate_prescription_image(filename: str, lines: list, format: str = "PNG", rotate: int = 0, size=(800, 600)):
    img = Image.new("RGB", size, color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    # Simple clean rendering
    y = 40
    # Try default font or basic font
    try:
        font_title = ImageFont.truetype("arial.ttf", 26)
        font_body = ImageFont.truetype("arial.ttf", 20)
    except Exception:
        font_title = ImageFont.load_default()
        font_body = font_title

    draw.text((40, y), "ST. MARY MULTISPECIALTY HOSPITAL - EHR", fill=(20, 20, 100), font=font_title)
    y += 45
    draw.line([(40, y), (size[0] - 40, y)], fill=(150, 150, 150), width=2)
    y += 25

    draw.text((40, y), "CLINICAL OUTPATIENT PRESCRIPTION", fill=(50, 50, 50), font=font_body)
    y += 35
    draw.text((40, y), "Patient: Aarav Patel | ID: 1 | Date: 18-Oct-2026", fill=(80, 80, 80), font=font_body)
    y += 45
    draw.line([(40, y), (size[0] - 40, y)], fill=(200, 200, 200), width=1)
    y += 30

    draw.text((40, y), "Rx Medications:", fill=(0, 0, 0), font=font_body)
    y += 35

    for line in lines:
        draw.text((60, y), line, fill=(0, 0, 0), font=font_body)
        y += 35

    y += 30
    draw.text((40, y), "Dr. Bhumi Sharma, MD (Reg: DOC-MH-2024-8841)", fill=(100, 100, 100), font=font_body)

    if rotate != 0:
        img = img.rotate(rotate, expand=True)

    out_path = OUTPUT_DIR / filename
    img.save(out_path, format=format)
    print(f"Generated: {out_path} ({os.path.getsize(out_path)} bytes)")
    return out_path


# 1. Clean valid PNG (0 degrees)
clean_lines = [
    "1. Metformin 500 mg BD for 30 days after food",
    "2. Amlodipine 5 mg OD for 15 days oral",
    "3. Paracetamol 650 mg TDS for 5 days with water"
]
generate_prescription_image("clean_prescription.png", clean_lines, format="PNG", rotate=0)

# 2. Clean valid JPEG (0 degrees)
generate_prescription_image("clean_prescription.jpg", clean_lines, format="JPEG", rotate=0)

# 3. Rotated prescription (90 degrees clockwise = 270 counterclockwise or rotate=270 in PIL)
# PIL rotate rotates counter-clockwise. For 90 clockwise visual orientation, rotate=270.
generate_prescription_image("rotated_90_prescription.png", clean_lines, format="PNG", rotate=270)
generate_prescription_image("rotated_prescription.png", clean_lines, format="PNG", rotate=270)

# 4. Rotated prescription (180 degrees)
generate_prescription_image("rotated_180_prescription.png", clean_lines, format="PNG", rotate=180)

# 5. Rotated prescription (270 degrees clockwise = rotate=90 in PIL)
generate_prescription_image("rotated_270_prescription.png", clean_lines, format="PNG", rotate=90)

# 6. Noisy prescription (with background gradient noise and low contrast)
def generate_noisy_prescription():
    img = Image.new("RGB", (800, 600), color=(225, 225, 220))
    draw = ImageDraw.Draw(img)
    import random
    # Salt-and-pepper noise
    for _ in range(3000):
        x = random.randint(0, 799)
        y = random.randint(0, 599)
        draw.point((x, y), fill=(random.randint(180, 210), random.randint(180, 210), random.randint(180, 210)))

    y = 40
    try:
        font_title = ImageFont.truetype("arial.ttf", 26)
        font_body = ImageFont.truetype("arial.ttf", 20)
    except Exception:
        font_title = ImageFont.load_default()
        font_body = font_title

    draw.text((40, y), "ST. MARY MULTISPECIALTY HOSPITAL - EHR", fill=(30, 30, 80), font=font_title)
    y += 45
    draw.line([(40, y), (760, y)], fill=(130, 130, 130), width=2)
    y += 25
    draw.text((40, y), "CLINICAL OUTPATIENT PRESCRIPTION", fill=(60, 60, 60), font=font_body)
    y += 35
    draw.text((40, y), "Patient: Aarav Patel | ID: 1 | Date: 18-Oct-2026", fill=(70, 70, 70), font=font_body)
    y += 45
    draw.line([(40, y), (760, y)], fill=(180, 180, 180), width=1)
    y += 30
    draw.text((40, y), "Rx Medications:", fill=(20, 20, 20), font=font_body)
    y += 35
    for line in clean_lines:
        draw.text((60, y), line, fill=(20, 20, 20), font=font_body)
        y += 35
    y += 30
    draw.text((40, y), "Dr. Bhumi Sharma, MD (Reg: DOC-MH-2024-8841)", fill=(80, 80, 80), font=font_body)

    out_path = OUTPUT_DIR / "noisy_prescription.png"
    img.save(out_path, format="PNG")
    print(f"Generated: {out_path} ({os.path.getsize(out_path)} bytes)")
    return out_path

generate_noisy_prescription()

# 7. Corrupt magic bytes: Text file disguised as .png
corrupt_path = OUTPUT_DIR / "corrupt_magic_bytes.png"
with open(corrupt_path, "wb") as f:
    f.write(b"THIS IS NOT A VALID PNG IMAGE FILE HEADER. PLAIN TEXT DATA.")
print(f"Generated corrupt magic bytes: {corrupt_path}")

# 8. Oversized prescription image exceeding 5MB (e.g. 5.5MB)
oversized_path = OUTPUT_DIR / "oversized_prescription.png"
large_img = Image.new("RGB", (3500, 3500), color=(240, 240, 240))
draw = ImageDraw.Draw(large_img)
for i in range(0, 3500, 100):
    draw.text((50, i), f"Prescription line index {i} - Large Payload Filler", fill=(i % 255, 100, 200))
large_img.save(oversized_path, format="PNG", compress_level=0)
size_mb = os.path.getsize(oversized_path) / (1024 * 1024)
print(f"Generated oversized image: {oversized_path} ({size_mb:.2f} MB)")

