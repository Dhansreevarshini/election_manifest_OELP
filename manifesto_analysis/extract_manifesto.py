import os
import pandas as pd
import pymupdf  # Fast PDF reader
import pytesseract
from pdf2image import convert_from_path

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARTIES = ["AIADMK", "DMK", "TVK"]

# Set Tesseract path if on Windows (default installation location)
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def extract_pdf_fast(pdf_path):
    extracted_data = []
    
    # Open PDF with PyMuPDF
    doc = pymupdf.open(pdf_path)
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        
        # 1. Try direct digital text extraction
        text = page.get_text("text").strip()
        
        # 2. Check if text exists
        if len(text) > 30:
            extracted_data.append({"page": page_num + 1, "text": text})
        else:
            # 3. Fallback to Tesseract OCR for scanned pages
            print(f"   [!] Page {page_num + 1} is scanned. Running Tesseract OCR...")
            pix = page.get_pixmap(dpi=150)
            img_bytes = pix.tobytes("png")
            
            # Convert image bytes to text (Tamil + English)
            try:
                ocr_text = pytesseract.image_to_string(img_bytes, lang='tam+eng')
                extracted_data.append({"page": page_num + 1, "text": ocr_text.strip()})
            except Exception as e:
                print(f"   [X] OCR Error on page {page_num + 1}: {e}")
                extracted_data.append({"page": page_num + 1, "text": ""})
            
    doc.close()
    return extracted_data

def main():
    print("=" * 50)
    print(" STARTING MANIFESTO EXTRACTION PIPELINE")
    print("=" * 50)
    
    all_records = []

    for party in PARTIES:
        party_folder = os.path.join(BASE_DIR, party)
        if not os.path.exists(party_folder):
            print(f"\n[!] Folder not found: {party_folder}")
            continue

        pdf_files = [f for f in os.listdir(party_folder) if f.lower().endswith('.pdf')]
        print(f"\n[+] Processing Party: {party} ({len(pdf_files)} PDF found)")

        for pdf_file in pdf_files:
            pdf_path = os.path.join(party_folder, pdf_file)
            print(f" 📄 Extracting: {pdf_file} ...")
            
            pages = extract_pdf_fast(pdf_path)
            
            for item in pages:
                all_records.append({
                    "party": party,
                    "filename": pdf_file,
                    "page": item["page"],
                    "raw_text": item["text"]
                })

    if all_records:
        df = pd.DataFrame(all_records)
        output_path = os.path.join(BASE_DIR, "extracted_manifesto_text.csv")
        df.to_csv(output_path, index=False, encoding='utf-8-sig')
        print("\n" + "=" * 50)
        print(f" SUCCESS! Processed {len(df)} total pages across all parties.")
        print(f" Saved dataset to: {output_path}")
        print("=" * 50)
    else:
        print("\n[X] No text extracted. Check if PDF files exist in AIADMK, DMK, or TVK folders.")

# THIS IS WHAT WAS MISSING OR NOT EXECUTING:
if __name__ == "__main__":
    main()