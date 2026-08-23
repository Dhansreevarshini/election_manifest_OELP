import os
import pandas as pd
import pdfplumber
import ftfy  # Fixes text encoding glitches (mojibake)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARTIES = ["AIADMK", "DMK", "TVK"]

def clean_text(text):
    """Fixes garbled encoding issues and strips extra whitespace."""
    if not text:
        return ""
    # Fix encoding glitches (mojibake)
    text = ftfy.fix_text(text)
    # Remove excessive repeated line breaks or spaces
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return " ".join(lines)

def extract_clean_text():
    all_records = []

    for party in PARTIES:
        party_folder = os.path.join(BASE_DIR, party)
        if not os.path.exists(party_folder):
            print(f"[!] Folder not found: {party_folder}")
            continue

        pdf_files = [f for f in os.listdir(party_folder) if f.lower().endswith('.pdf')]
        print(f"\n Processing Party: {party} ({len(pdf_files)} PDF found)")

        for pdf_file in pdf_files:
            pdf_path = os.path.join(party_folder, pdf_file)
            print(f"  📄 Reading: {pdf_file}...")

            try:
                with pdfplumber.open(pdf_path) as pdf:
                    for page_idx, page in enumerate(pdf.pages):
                        # Extract raw text from page
                        raw_page_text = page.extract_text()
                        cleaned_page_text = clean_text(raw_page_text)

                        all_records.append({
                            "party": party,
                            "filename": pdf_file,
                            "page": page_idx + 1,
                            "raw_text": cleaned_page_text
                        })
            except Exception as e:
                print(f"  [X] Error reading {pdf_file}: {e}")

    # Export cleanly formatted CSV
    if all_records:
        df = pd.DataFrame(all_records)
        output_csv = os.path.join(BASE_DIR, "extracted_manifesto_text_clean.csv")
        
        # 'utf-8-sig' ensures Excel and Python read Tamil Unicode characters cleanly
        df.to_csv(output_csv, index=False, encoding='utf-8-sig')
        print(f"\n SUCCESS! Cleaned dataset saved to: {output_csv}")
    else:
        print("[X] No text extracted. Check your PDF files.")

if __name__ == "__main__":
    extract_clean_text()