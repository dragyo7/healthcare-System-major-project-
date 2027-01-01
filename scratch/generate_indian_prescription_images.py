"""Indian-format prescription images with known answers, for scratch/measure_indian_prescription_ocr.js (N11).
Typed text only. Handwriting is not covered."""
import json, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).parent / "ocr_test_assets" / "indian"
# text, name, dosage, frequency, duration ("" = not written on the line)
SHEETS = [
    [("Tab. Ecosprin 75 mg 0-1-0 x 30 days", "Ecosprin", "75 mg", "0-1-0", "30 days"),
     ("Tab. Rosuvas 10 mg 0-0-1 x 30 days", "Rosuvas", "10 mg", "0-0-1", "30 days"),
     ("Cap. Pantocid DSR 1-0-0 before food", "Pantocid DSR", "", "1-0-0", ""),
     ("Syp. Grilinctus 10 ml TDS x 5 days", "Grilinctus", "10 ml", "TDS", "5 days")],
    [("1. Tab. Azithral 500 mg OD x 3 days", "Azithral", "500 mg", "OD", "3 days"),
     ("2. Tab. Calpol 650 mg 1-1-1 SOS", "Calpol", "650 mg", "1-1-1 SOS", ""),
     ("3. Tab. Montek LC HS x 10 days", "Montek LC", "", "HS", "10 days"),
     ("4. Inj. Monocef 1 g IV BD x 5 days", "Monocef", "1 g", "BD", "5 days")],
    [("TAB GLYCOMET GP 1 1-0-1", "GLYCOMET GP 1", "", "1-0-1", ""),
     ("TAB TELMA 40 MG 1-0-0", "TELMA", "40 MG", "1-0-0", ""),
     ("TAB FOLITRAX 7.5 MG ONCE WEEKLY", "FOLITRAX", "7.5 MG", "ONCE WEEKLY", ""),
     ("TAB THYRONORM 50 MCG OD", "THYRONORM", "50 MCG", "OD", "")],
    # Written after the reader was finished and never used to change it
    [("Tab. Metolar XR 50 mg 1-0-0 x 15 days", "Metolar XR", "50 mg", "1-0-0", "15 days"),
     ("Tab. Clopilet 75 mg 0-0-1 after food", "Clopilet", "75 mg", "0-0-1", ""),
     ("Cap. Gabapin 300 mg HS x 2 weeks", "Gabapin", "300 mg", "HS", "2 weeks"),
     ("Tab. Lasix 40 mg 1-1-0", "Lasix", "40 mg", "1-1-0", "")],
    [("1) Tab. Wysolone 5 mg BD x 7 days", "Wysolone", "5 mg", "BD", "7 days"),
     ("2) Syp. Meftal P 5 ml SOS", "Meftal P", "5 ml", "SOS", ""),
     ("3) Tab. Lanoxin 0.25 mg OD", "Lanoxin", "0.25 mg", "OD", ""),
     ("4) Inj. Amikacin 500 mg IM BD x 3 days", "Amikacin", "500 mg", "BD", "3 days")],
]
TUNED = 3  # the reader was adjusted on the first three sheets
FONTS = ["arial.ttf", "times.ttf", "cour.ttf"]
NEW_FONTS = ["calibri.ttf", "verdana.ttf", "georgia.ttf"]


def page(lines, font, style, rng):
    img = Image.new("RGB", (1000, 620), "white")
    d, y = ImageDraw.Draw(img), 30
    f = ImageFont.truetype(font, 27)
    for text in ["City Clinic, Nagpur", "Name: Test Patient   Age: 45   Wt: 60 kg   Date: 12-11-2026", "BP 130/80 mmHg   RBS 142 mg/dl", "Rx"]:
        d.text((40, y), text, font=f, fill=(40, 40, 40)); y += 44
    for line in lines:
        d.text((60, y + 10), line[0], font=f, fill=(20, 20, 60)); y += 54
    d.text((40, y + 40), "Review after 2 weeks", font=f, fill=(40, 40, 40))
    if style == "phone":  # tilted, blurred, grey, speckled: a poor phone photo
        img = img.rotate(1.5, fillcolor="white").filter(ImageFilter.GaussianBlur(0.9)).point(lambda v: int(50 + v * 0.7))
        px = img.load()
        for _ in range(6000):
            px[rng.randrange(1000), rng.randrange(620)] = (rng.randrange(90, 200),) * 3
    return img


if __name__ == "__main__":
    rng, truth = random.Random(7), []
    OUT.mkdir(parents=True, exist_ok=True)
    for i, lines in enumerate(SHEETS):
        for font in FONTS if i < TUNED else NEW_FONTS:
            for style in ("clean", "phone"):
                name = f"sheet{i + 1}_{font[:-4]}_{style}.png"
                page(lines, font, style, rng).convert("L").save(OUT / name, optimize=True)
                truth.append({"file": name, "style": style if i < TUNED else f"{style}, new", "medicines": [dict(zip(("medicine_name", "dosage", "frequency", "duration"), l[1:])) for l in lines]})
    (OUT / "truth.json").write_text(json.dumps(truth, indent=1), encoding="utf-8")
