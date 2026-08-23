import os
import re
import fitz  # PyMuPDF
import ftfy

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARTIES = ["AIADMK", "DMK", "TVK"]
OUTPUT_DIR = os.path.join(BASE_DIR, "party_reports")

# The 11 Target Categories mapped to English and Tamil keywords
CATEGORIES = {
    "1. Employment and Youth": ["employment", "job", "youth", "work", "வேலைவாய்ப்பு", "இளைஞர்", "வேலை"],
    "2. Health": ["health", "hospital", "medical", "doctor", "மருத்துவம்", "சுகாதாரம்", "மருத்துவமனை"],
    "3. Education": ["education", "school", "college", "student", "scholarship", "கல்வி", "பள்ளி", "கல்லூரி", "மாணவர்"],
    "4. Women empowerment": ["women", "mother", "girl", "female", "மகளிர்", "பெண்கள்", "தாய்", "உரிமைத்தொகை"],
    "5. Social justice": ["social justice", "reservation", "caste", "bc", "mbc", "sc", "st", "சமூக நீதி", "இடஒதுக்கீடு"],
    "6. Divyang": ["divyang", "disabled", "handicapped", "மாற்றுத்திறனாளி", "ஊனமுற்றோர்"],
    "7. Law and order": ["law", "order", "police", "crime", "safety", "சட்டம்", "ஒழுங்கு", "காவல்துறை", "பாதுகாப்பு"],
    "8. Agriculture and farmers": ["agriculture", "farmer", "crop", "irrigation", "paddy", "விவசாயம்", "உழவர்", "பயிர்", "பாசனம்", "நெல்"],
    "9. Infrastructure": ["infrastructure", "road", "bridge", "water", "bus", "electricity", "கட்டமைப்பு", "சாலை", "பாலம்", "மின்சாரம்", "குடிநீர்"],
    "10. Content about opposition Party": ["dmk", "aiadmk", "bjp", "corruption", "opposition", "திமுக", "அதிமுக", "ஊழல்", "எதிர்க்கட்சி"],
    "11. Others": []
}

def clean_extracted_text(text):
    if not text:
        return ""
    text = ftfy.fix_text(text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return " ".join(lines)

def extract_party_text(party_name):
    party_folder = os.path.join(BASE_DIR, party_name)
    if not os.path.exists(party_folder):
        print(f"[!] Folder not found: {party_folder}")
        return []

    pdf_files = [f for f in os.listdir(party_folder) if f.lower().endswith('.pdf')]
    extracted_promises = []

    for pdf_file in pdf_files:
        pdf_path = os.path.join(party_folder, pdf_file)
        print(f" Reading {party_name} manifesto: {pdf_file}...")
        
        doc = fitz.open(pdf_path)
        for page_num in range(len(doc)):
            page_text = doc[page_num].get_text("text")
            cleaned_text = clean_extracted_text(page_text)
            
            # Split sentences/promises using numbers, bullets, or linebreaks
            sentences = re.split(r'(?:\d+\.|\n|•|-)', cleaned_text)
            for stmt in sentences:
                stmt_clean = stmt.strip()
                if len(stmt_clean) > 25:
                    extracted_promises.append(stmt_clean)
        doc.close()
        
    return extracted_promises

def classify_promise(text):
    text_lower = text.lower()
    for category, keywords in CATEGORIES.items():
        if category == "11. Others":
            continue
        for kw in keywords:
            if kw in text_lower:
                return category
    return "11. Others"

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
            f.write(f"\n{ '#' * 80 }\n")
            f.write(f" CATEGORY: {category.upper()} (Total Statements: {len(item_list)})\n")
            f.write(f"{ '#' * 80 }\n\n")

            if item_list:
                for idx, item in enumerate(item_list, 1):
                    f.write(f" [{idx}] {item}\n\n")
            else:
                f.write("  (No specific promises explicitly matched under this category)\n\n")

    print(f" SUCCESS: Generated -> party_reports/{party_name}_Manifesto_Promises.txt")

def main():
    print("=" * 60)
    print(" GENERATING CATEGORIZED MANIFESTO TEXT FILES")
    print("=" * 60)
    for party in PARTIES:
        generate_party_text_file(party)

if __name__ == "__main__":
    main()