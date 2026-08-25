"""
Fixed manifesto extraction + classification pipeline, v2.

Adds on top of the previous fix:
- Conditional OCR fallback: if a page's native text layer is empty
  (like every page of the TVK PDF), the page is rendered to an image
  and run through Tesseract (Tamil + English). Pages with a real text
  layer (AIADMK, DMK) skip OCR entirely and stay fast.
- Everything else (segmentation at numbered markers, boilerplate
  stripping, score-based classification) is unchanged from before.
"""

import os
import re
import io
import fitz  # PyMuPDF (a.k.a. pymupdf)
import ftfy
import pytesseract
from PIL import Image
from collections import Counter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARTIES = ["AIADMK", "DMK", "TVK"]
OUTPUT_DIR = os.path.join(BASE_DIR, "party_reports")

# Adjust this path if your Tesseract install lives somewhere else.
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Minimum native-text length below which we treat a page as "empty"
# and fall back to OCR instead.
MIN_NATIVE_TEXT_CHARS = 20

CATEGORIES = {
    "1. Employment and Youth": [
        ("வேலைவாய்ப்பு", 3), ("இளைஞர்", 2), ("பணியிடங்கள்", 3),
        ("employment", 3), ("unemployment", 3), ("job vacancy", 2),
        ("திறன் மேம்பாடு", 2), ("பயிற்சி வழங்கி", 2),
    ],
    "2. Health": [
        ("மருத்துவம்", 3), ("சுகாதாரம்", 3), ("மருத்துவமனை", 3),
        ("சிகிச்சை", 2), ("மருத்துவர்", 2), ("நோயாளி", 2),
        ("புற்றுநோய்", 3), ("ஆரம்ப சுகாதார நிலையங்கள்", 3),
        ("health", 3), ("hospital", 3), ("medical", 2),
    ],
    "3. Education": [
        ("கல்வி", 3), ("பள்ளி", 2), ("கல்லூரி", 3), ("மாணவர்", 2),
        ("மாணவிகள்", 2), ("பல்கலைக்கழகம்", 3), ("கல்விக் கடன்", 3),
        ("நூலகம்", 2), ("ஆசிரியர்", 2),
        ("education", 3), ("school", 2), ("college", 3), ("scholarship", 3),
    ],
    "4. Women empowerment": [
        ("மகளிர்", 3), ("பெண்கள் பாதுகாப்பு", 3), ("பெண் உரிமை", 3),
        ("உரிமைத்தொகை", 3), ("மகப்பேறு", 2), ("கைம்பெண்கள்", 2),
        ("ஆதரவற்ற பெண்கள்", 2),
        ("women", 3), ("female", 2),
    ],
    "5. Social justice": [
        ("சமூக நீதி", 4), ("இடஒதுக்கீடு", 3), ("பிற்படுத்தப்பட்டோர்", 3),
        ("தாழ்த்தப்பட்டோர்", 3), ("பழங்குடியினர்", 3), ("ஆதிதிராவிடர்", 3),
        ("reservation", 3), ("social justice", 4),
    ],
    "6. Divyang": [
        ("மாற்றுத்திறனாளி", 4), ("ஊனமுற்றோர்", 3), ("disabled", 3),
        ("differently abled", 3),
    ],
    "7. Law and order": [
        ("காவல் துறை", 3), ("குற்றம்", 2), ("போதைப் பொருள்", 3),
        ("பாதுகாப்பு", 1), ("காவலர்", 2), ("சட்டம் ஒழுங்கு", 4),
        ("police", 3), ("crime", 3), ("law and order", 4),
    ],
    "8. Agriculture and farmers": [
        ("விவசாயம்", 3), ("உழவர்", 2), ("பயிர்", 2), ("பாசனம்", 2),
        ("நெல்", 2), ("கரும்பு", 2), ("விவசாயிகள்", 3), ("வேளாண்மை", 3),
        ("agriculture", 3), ("farmer", 3), ("irrigation", 2),
    ],
    "9. Infrastructure": [
        ("சாலை", 2), ("பாலம்", 2), ("மின்சாரம்", 2), ("குடிநீர்", 2),
        ("வீடு", 1), ("பேருந்து", 2), ("மேம்பாலம்", 2), ("மெட்ரோ", 2),
        ("விமான நிலையம்", 3), ("துறைமுகம்", 3),
        ("infrastructure", 3), ("road", 2), ("bridge", 2),
    ],
    "10. Content about opposition Party": [
        ("விடியா திமுக", 4), ("ஸ்டாலின்", 4), ("திமுக ஆட்சியில்", 3),
        ("கருணாநிதி", 3), ("திராவிட மாடல்", 4), ("கரப்ஷன், கமிஷன்", 4),
        ("dmk government", 3), ("stalin", 3),
    ],
    "11. Others": [],
}

BOILERPLATE_PATTERNS = [
    r"தேர்தல்\s*அறிக்கை",
    r"சட்டமன்றப்\s*பொதுத்\s*தேர்தல்",
    r"^\s*\d{1,3}\s*$",
]


def clean_text(text):
    if not text:
        return ""
    text = ftfy.fix_text(text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def strip_boilerplate(text):
    out_lines = []
    for line in text.splitlines():
        if any(re.search(pat, line) for pat in BOILERPLATE_PATTERNS):
            continue
        out_lines.append(line)
    return "\n".join(out_lines)


def ocr_page(page, dpi=200):
    """Render a page to an image and run Tamil+English OCR on it."""
    pix = page.get_pixmap(dpi=dpi)
    img_bytes = pix.tobytes("png")
    image = Image.open(io.BytesIO(img_bytes))
    try:
        return pytesseract.image_to_string(image, lang="tam+eng")
    except Exception as e:
        print(f"   [X] OCR error: {e}")
        return ""


def auto_detect_and_strip_repeats(all_page_texts):
    line_counts = Counter()
    total_pages = len(all_page_texts)
    for text in all_page_texts:
        seen_this_page = set()
        for line in text.splitlines():
            l = line.strip()
            if 0 < len(l) < 100:
                seen_this_page.add(l)
        for l in seen_this_page:
            line_counts[l] += 1

    repeats = {l for l, c in line_counts.items() if c >= max(3, total_pages * 0.5)}

    cleaned = []
    for text in all_page_texts:
        kept = [line for line in text.splitlines() if line.strip() not in repeats]
        cleaned.append("\n".join(kept))
    return cleaned


def split_into_promises(text):
    marker = re.compile(r"\n\s*\d{1,3}\.\s+")
    if marker.search(text):
        parts = marker.split(text)
    else:
        parts = re.split(r"\n{2,}", text)

    cleaned = []
    for p in parts:
        p = p.strip().replace("\n", " ")
        p = re.sub(r"\s{2,}", " ", p)
        if len(p) > 30:
            cleaned.append(p)
    return cleaned


def extract_party_text(party_name):
    party_folder = os.path.join(BASE_DIR, party_name)
    if not os.path.exists(party_folder):
        print(f"[!] Folder not found: {party_folder}")
        return []

    pdf_files = [f for f in os.listdir(party_folder) if f.lower().endswith(".pdf")]
    page_texts = []

    for pdf_file in pdf_files:
        pdf_path = os.path.join(party_folder, pdf_file)
        print(f" Reading {party_name} manifesto: {pdf_file}...")
        doc = fitz.open(pdf_path)

        ocr_used_count = 0
        for page_num in range(len(doc)):
            page = doc[page_num]
            native = page.get_text("text")

            if len(native.strip()) < MIN_NATIVE_TEXT_CHARS:
                raw = ocr_page(page)
                ocr_used_count += 1
            else:
                raw = native

            cleaned = clean_text(raw)
            cleaned = strip_boilerplate(cleaned)
            page_texts.append(cleaned)

        if ocr_used_count:
            print(f"   [i] Used OCR fallback on {ocr_used_count}/{len(doc)} pages")

        doc.close()

    page_texts = auto_detect_and_strip_repeats(page_texts)

    promises = []
    for text in page_texts:
        promises.extend(split_into_promises(text))
    return promises


def classify_promise(text):
    text_lower = text.lower()
    scores = {}
    for category, keywords in CATEGORIES.items():
        if category == "11. Others":
            continue
        score = 0
        for kw, weight in keywords:
            if kw.lower() in text_lower:
                score += weight
        if score > 0:
            scores[category] = score

    if not scores:
        return "11. Others"

    return max(scores, key=scores.get)


def generate_party_text_file(party_name):
    promises = extract_party_text(party_name)
    if not promises:
        print(f"[X] No promises found for {party_name}")
        return

    categorized_data = {cat: [] for cat in CATEGORIES.keys()}
    for promise in promises:
        cat = classify_promise(promise)
        categorized_data[cat].append(promise)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    txt_filename = os.path.join(OUTPUT_DIR, f"{party_name}_Manifesto_Promises.txt")

    with open(txt_filename, "w", encoding="utf-8") as f:
        f.write("=" * 80 + "\n")
        f.write(f"           ELECTION MANIFESTO ANALYSIS REPORT: {party_name}\n")
        f.write("=" * 80 + "\n\n")

        for category, item_list in categorized_data.items():
            f.write(f"\n{'#' * 80}\n")
            f.write(f" CATEGORY: {category.upper()} (Total Statements: {len(item_list)})\n")
            f.write(f"{'#' * 80}\n\n")
            if item_list:
                for idx, item in enumerate(item_list, 1):
                    f.write(f" [{idx}] {item}\n\n")
            else:
                f.write("  (No specific promises explicitly matched under this category)\n\n")

    print(f" SUCCESS: Generated -> party_reports/{party_name}_Manifesto_Promises.txt")


def main():
    print("=" * 60)
    print(" GENERATING CATEGORIZED MANIFESTO TEXT FILES (with OCR fallback)")
    print("=" * 60)
    for party in PARTIES:
        generate_party_text_file(party)


if __name__ == "__main__":
    main()