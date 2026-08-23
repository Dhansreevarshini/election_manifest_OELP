import os
import re
import fitz  # PyMuPDF — used for both native text extraction and page rendering
import pytesseract
from PIL import Image
import io
import ftfy

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARTIES = ["AIADMK", "DMK", "TVK"]
OUTPUT_DIR = os.path.join(BASE_DIR, "party_reports")

# Set Windows Tesseract Path
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# 11 Categories with comprehensive Tamil and English keywords
CATEGORIES = {
    "1. Employment and Youth": [
        "employment", "job", "youth", "work", "unemployment",
        "வேலைவாய்ப்பு", "இளைஞர்", "வேலை", "பணி", "உதவித்தொகை", "இளைஞர்கள்"
    ],
    "2. Health": [
        "health", "hospital", "medical", "doctor", "medicine",
        "மருத்துவம்", "சுகாதாரம்", "மருத்துவமனை", "சிகிச்சை", "மருத்துவர்", "நோயாளி"
    ],
    "3. Education": [
        "education", "school", "college", "student", "scholarship", "university",
        "கல்வி", "பள்ளி", "கல்லூரி", "மாணவர்", "மாணவிகள்", "பல்கலைக்கழகம்", "கல்விக் கடன்"
    ],
    "4. Women empowerment": [
        "women", "mother", "girl", "female", "pension",
        "மகளிர்", "பெண்கள்", "தாய்", "உரிமைத்தொகை", "மகளிர் உரிமை", "சகோதரி"
    ],
    "5. Social justice": [
        "social justice", "reservation", "caste", "bc", "mbc", "sc", "st",
        "சமூக நீதி", "இடஒதுக்கீடு", "பிற்படுத்தப்பட்டோர்", "தாழ்த்தப்பட்டோர்", "பழங்குடியினர்"
    ],
    "6. Divyang": [
        "divyang", "disabled", "handicapped", "differently abled",
        "மாற்றுத்திறனாளி", "மாற்றுத்திறனாளிகள்", "ஊனமுற்றோர்"
    ],
    "7. Law and order": [
        "law", "order", "police", "crime", "safety", "security",
        "சட்டம்", "ஒழுங்கு", "காவல்துறை", "குற்றம்", "பாதுகாப்பு", "காவல்"
    ],
    "8. Agriculture and farmers": [
        "agriculture", "farmer", "crop", "irrigation", "paddy", "sugarcane", "copra",
        "விவசாயம்", "உழவர்", "பயிர்", "பாசனம்", "நெல்", "கரும்பு", "விவசாயிகள்", "வேளாண்மை"
    ],
    "9. Infrastructure": [
        "infrastructure", "road", "bridge", "water", "bus", "electricity", "housing",
        "கட்டமைப்பு", "சாலை", "பாலம்", "மின்சாரம்", "குடிநீர்", "வீடு", "பேருந்து", "வீட்டுமனை"
    ],
    "10. Content about opposition Party": [
        "dmk", "aiadmk", "bjp", "corruption", "opposition", "stalin", "eps",
        "திமுக", "அதிமுக", "ஊழல்", "எதிர்க்கட்சி", "ஆட்சி", "துரோகம்"
    ],
    "11. Others": []
}


def clean_ocr_text(text):
    """Cleans up text formatting glitches."""
    if not text:
        return ""
    text = ftfy.fix_text(text)
    # Remove single characters/symbols artifacts from OCR
    lines = [line.strip() for line in text.splitlines() if len(line.strip()) > 3]
    return " ".join(lines)


def is_extraction_reliable(text, min_chars=50, min_tamil_ratio=0.15):
    """
    Heuristic check: does this page's native (non-OCR) extracted text
    look like real, correctly-encoded content, or is it empty/garbled?

    - Too short -> likely an empty/image-only page -> unreliable.
    - Has some length but almost no valid Tamil-unicode-range characters
      despite presumably containing Tamil content -> likely a broken
      custom-font cmap (garbled text) -> unreliable.
    """
    if not text or len(text.strip()) < min_chars:
        return False

    tamil_chars = len(re.findall(r'[\u0B80-\u0BFF]', text))
    total_chars = len(text.strip())

    if tamil_chars / max(total_chars, 1) < min_tamil_ratio and tamil_chars < 20:
        return False

    return True


def ocr_page(page):
    """Renders a single PDF page to an image and runs Tamil+English OCR."""
    pix = page.get_pixmap(dpi=150)
    img_bytes = pix.tobytes("png")
    image = Image.open(io.BytesIO(img_bytes))

    try:
        ocr_text = pytesseract.image_to_string(image, lang='tam+eng')
        return clean_ocr_text(ocr_text)
    except Exception as e:
        print(f"   [X] OCR Error: {e}")
        return ""


def extract_text_hybrid(pdf_path):
    """
    Per page: try the PDF's native text layer first (fast, accurate when
    the PDF's font encoding is sound). If that text looks empty or garbled,
    fall back to rendering the page as an image and running OCR on it.
    """
    extracted_text_blocks = []

    doc = fitz.open(pdf_path)
    print(f" Processing {os.path.basename(pdf_path)} ({len(doc)} pages)...")

    for page_num in range(len(doc)):
        page = doc[page_num]

        native_text = clean_ocr_text(page.get_text("text"))

        if is_extraction_reliable(native_text):
            cleaned = native_text
        else:
            print(f"   [i] Page {page_num + 1}: native text unreliable, falling back to OCR")
            cleaned = ocr_page(page)

        # Split sentences/promises using standard bullets and numbers
        sentences = re.split(r'(?:\d+\.|\n|•|-|\|)', cleaned)
        for stmt in sentences:
            stmt_clean = stmt.strip()
            if len(stmt_clean) > 20:  # Remove small noise
                extracted_text_blocks.append(stmt_clean)

    doc.close()
    return extracted_text_blocks


def classify_promise(text):
    """Matches text blocks against the category keywords."""
    text_lower = text.lower()
    for category, keywords in CATEGORIES.items():
        if category == "11. Others":
            continue
        for kw in keywords:
            if kw in text_lower:
                return category
    return "11. Others"


def generate_party_report(party_name):
    party_folder = os.path.join(BASE_DIR, party_name)
    if not os.path.exists(party_folder):
        print(f"[!] Folder missing: {party_folder}")
        return

    pdf_files = [f for f in os.listdir(party_folder) if f.lower().endswith('.pdf')]
    if not pdf_files:
        print(f"[X] No PDF found in {party_folder}")
        return

    all_promises = []
    for pdf_file in pdf_files:
        pdf_path = os.path.join(party_folder, pdf_file)
        promises = extract_text_hybrid(pdf_path)
        all_promises.extend(promises)

    if not all_promises:
        print(f"[X] No promises extracted for {party_name} — check PDF validity / Tesseract setup")
        return

    # Classify promises into categories
    categorized_data = {cat: [] for cat in CATEGORIES.keys()}
    for promise in all_promises:
        cat = classify_promise(promise)
        categorized_data[cat].append(promise)

    # Write output to .txt file
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    report_file = os.path.join(OUTPUT_DIR, f"{party_name}_Manifesto_Promises.txt")

    with open(report_file, "w", encoding="utf-8") as f:
        f.write("=" * 80 + "\n")
        f.write(f"           ELECTION MANIFESTO ANALYSIS REPORT: {party_name}\n")
        f.write("=" * 80 + "\n\n")

        for category, items in categorized_data.items():
            f.write(f"\n{ '#' * 80 }\n")
            f.write(f" CATEGORY: {category.upper()} (Total Extracted: {len(items)})\n")
            f.write(f"{ '#' * 80 }\n\n")

            if items:
                for idx, item in enumerate(items, 1):
                    f.write(f" [{idx}] {item}\n\n")
            else:
                f.write("  (No specific promises matched under this category)\n\n")

    print(f" SUCCESS: Report created for {party_name} -> party_reports/{party_name}_Manifesto_Promises.txt\n")


def main():
    print("=" * 60)
    print(" STARTING HYBRID (TEXT-LAYER + OCR FALLBACK) EXTRACTION")
    print("=" * 60)
    for party in PARTIES:
        generate_party_report(party)


if __name__ == "__main__":
    main()