import os
import io
import re
from datetime import datetime
from PIL import Image

# ── Verhoeff Algorithm Tables for Aadhaar Validation ──────────────────────────
VERHOEFF_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]
]
VERHOEFF_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]
]

def validate_verhoeff(num_str):
    """Validates an Aadhaar number using the Verhoeff checksum algorithm."""
    num_str = ''.join(filter(str.isdigit, num_str))
    if len(num_str) != 12:
        return False
    c = 0
    for i, item in enumerate(reversed(num_str)):
        c = VERHOEFF_D[c][VERHOEFF_P[i % 8][int(item)]]
    return c == 0

def canonicalize_pan(s):
    """Normalizes typical OCR lookalike errors in a 10-character PAN string."""
    s = s.upper().replace(' ', '')
    if len(s) != 10:
        return s
    l_to_d = {'O':'0', 'I':'1', 'Z':'2', 'S':'5', 'B':'8', 'G':'6', 'A':'4', 'T':'1', 'L':'1'}
    d_to_l = {'0':'O', '1':'I', '2':'Z', '5':'S', '8':'B', '6':'G', '4':'A'}
    
    parts = list(s)
    for i in range(5):
        if parts[i].isdigit() and parts[i] in d_to_l:
            parts[i] = d_to_l[parts[i]]
            
    for i in range(5, 9):
        if not parts[i].isdigit() and parts[i] in l_to_d:
            parts[i] = l_to_d[parts[i]]
            
    if parts[9].isdigit() and parts[9] in d_to_l:
        parts[9] = d_to_l[parts[9]]
        
    return ''.join(parts)

# ── Document Type Keyword Rules ──────────────────────────────────────────────
_DOC_KEYWORD_RULES = [
    {
        "type": "Bank Statement",
        "keywords": ["ifsc", "account number", "closing balance", "opening balance", "transaction",
                     "debit", "credit", "bank", "branch", "statement", "passbook"],
        "negative": ["pan", "aadhaar", "salary", "sale deed"],
    },
    {
        "type": "PAN Card",
        "keywords": ["permanent account number", "income tax", "pan", "father", "father's name", "signature"],
        "negative": ["bank", "salary", "aadhaar"],
    },
    {
        "type": "Aadhaar Card",
        "keywords": ["uidai", "aadhaar", "unique identification", "enrolment", "12 digit", "male", "female", "government of india"],
        "negative": ["pan", "bank", "salary"],
    },
    {
        "type": "Salary Slip",
        "keywords": ["basic salary", "hra", "pf", "gross salary", "net salary", "employee id",
                     "pay slip", "salary slip", "deductions", "allowance", "uan", "tds"],
        "negative": ["bank statement", "land", "registration"],
    },
    {
        "type": "Land Record",
        "keywords": ["survey number", "sub-registrar", "sale deed", "encumbrance",
                     "khasra", "plot number", "registration", "vendor", "vendee",
                     "stamp duty", "boundaries"],
        "negative": ["bank", "salary", "aadhaar"],
    },
    {
        "type": "Driving License",
        "keywords": ["driving licence", "driving license", "rto", "motor vehicle",
                     "transport department", "dl no", "validity"],
        "negative": ["bank", "salary"],
    },
    {
        "type": "Certificate",
        "keywords": ["certificate", "certify", "principal", "institution", "board",
                     "university", "marks", "grade"],
        "negative": ["bank", "salary"],
    },
]

def classify_by_text(text: str) -> tuple[str, float]:
    """Keyword-based classification from OCR text."""
    text_lower = text.lower()
    scores = {}
    for rule in _DOC_KEYWORD_RULES:
        pos_hits = sum(1 for kw in rule["keywords"] if kw in text_lower)
        neg_hits = sum(1 for kw in rule["negative"] if kw in text_lower)
        score = pos_hits - (neg_hits * 0.5)
        if pos_hits > 0:
            scores[rule["type"]] = score

    if not scores:
        return "Unknown Document", 40.0

    best_type = max(scores, key=scores.get)
    best_score = scores[best_type]
    total_possible = len(next(r for r in _DOC_KEYWORD_RULES if r["type"] == best_type)["keywords"])
    confidence = min(95.0, (best_score / total_possible) * 100 + 30)

    return best_type, round(confidence, 1)

def extract_text_from_document(file_path):
    """
    Extracts text from a document (PDF or Image).
    Tries PyPDF2 for PDFs.
    Tries PyTesseract first for images, then falls back to EasyOCR.
    """
    is_pdf = file_path.lower().endswith(".pdf")
    text = ""
    
    if is_pdf:
        try:
            import PyPDF2
            with open(file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            text = f"Error extracting PDF text: {str(e)}"
    else:
        # Check if pytesseract is available
        try:
            import pytesseract
            img = Image.open(file_path)
            text = pytesseract.image_to_string(img)
        except Exception as e:
            # Fallback to easyocr
            try:
                import easyocr
                with open(file_path, 'rb') as f:
                    file_bytes = f.read()
                reader = easyocr.Reader(['en'], gpu=False)
                ocr_results = reader.readtext(file_bytes)
                text = " ".join([res[1] for res in ocr_results])
            except Exception as e_easy:
                # If both fail, let's try reading any raw text heuristics or log warning
                text = f"[OCR Failed: Tesseract and EasyOCR both unavailable. Path: {file_path}]"
                
    return text

def parse_extracted_fields(text):
    """
    Extracts structured fields from raw text using heuristic regular expressions.
    Looks for document number, name, date, area/amount, and issuing authority.
    """
    fields = {
        "document_number": "",
        "name": "",
        "date": "",
        "amount_or_area": "",
        "issuing_authority": ""
    }
    
    # 1. Document Number (Aadhaar, PAN, DL, or generic ID)
    aadhaar_match = re.search(r'\b\d{4}\s\d{4}\s\d{4}\b', text)
    dl_match = re.search(r'\b[A-Z]{2}\d{13}\b', text, re.IGNORECASE)
    pan_match = re.search(r'\b[A-Z]{5}\d{4}[A-Z]\b', text, re.IGNORECASE)
    
    pan_candidate = None
    if not pan_match:
        ten_char_words = re.findall(r'\b[A-Z0-9]{10}\b', text, re.IGNORECASE)
        for w in ten_char_words:
            if w.upper() in ["DEPARTMENT", "PERMANENT", "SIGNATURE", "GOVERNMENT", "AUTHORITY"]:
                continue
            canon = canonicalize_pan(w)
            if re.match(r'^[A-Z]{5}\d{4}[A-Z]$', canon):
                pan_candidate = canon
                break
                
    generic_id_match = re.search(r'(?:ID|No|Number|Doc No|Ref|Account Number):\s*([A-Za-z0-9\-]+)', text, re.IGNORECASE)
    
    if aadhaar_match:
        fields["document_number"] = aadhaar_match.group(0)
    elif pan_match:
        fields["document_number"] = pan_match.group(0).upper()
    elif pan_candidate:
        fields["document_number"] = pan_candidate
    elif dl_match:
        fields["document_number"] = dl_match.group(0).upper()
    elif generic_id_match:
        fields["document_number"] = generic_id_match.group(1).strip()
    else:
        # Fallback search for any 9-16 alphanumeric string
        generic_words = re.finditer(r'\b[A-Z0-9\-]{9,16}\b', text, re.IGNORECASE)
        excluded = {"DEPARTMENT", "PERMANENT", "SIGNATURE", "GOVERNMENT", "AUTHORITY", "PARTICULAR", "REGISTRATION"}
        for m in generic_words:
            w = m.group(0).upper()
            if w not in excluded:
                fields["document_number"] = m.group(0).upper()
                break

    # 2. Name
    govt_match = re.search(r'GOVT\s*(?:OF)?\s*INDIA\s+(.*?)\s+\d{2}/\d{2}/\d{4}', text, re.IGNORECASE)
    if govt_match:
        name_part = govt_match.group(1).strip()
        words = name_part.split()
        if len(words) >= 2:
            fields["name"] = " ".join(words[:-1])
        else:
            fields["name"] = name_part
    else:
        name_match = re.search(r'(?:Name|Applicant|Holder|Name of Holder):\s*([A-Za-z\s\.]+)(?:\n|$)', text, re.IGNORECASE)
        if name_match:
            fields["name"] = name_match.group(1).strip()
        else:
            name_prefix_match = re.search(r'\b(?:Mr\.|Ms\.|Mrs\.|Shri|Smt\.)\s+([A-Za-z\s]+)\b', text)
            if name_prefix_match:
                fields["name"] = name_prefix_match.group(1).strip()
            else:
                dob_pos_match = re.search(r'(?:DOB|Year of Birth|Birth)', text, re.IGNORECASE)
                if dob_pos_match:
                    dob_idx = dob_pos_match.start()
                    pre_text = text[max(0, dob_idx - 100):dob_idx]
                    gov_match = re.search(r'Government\s*of\s*India', pre_text, re.IGNORECASE)
                    if gov_match:
                        pre_text = pre_text[gov_match.end():]
                    cap_words = re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b', pre_text)
                    if cap_words:
                        fields["name"] = cap_words[-1]

    # 3. Date
    date_match = re.search(r'\b(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{4}|\d{4}[\/\-]\d{2}[\/\-]\d{2})\b', text)
    if date_match:
        fields["date"] = date_match.group(0)

    # 4. Amount or Area
    is_id_card = False
    doc_num = fields["document_number"].replace(" ", "")
    if re.match(r'^\d{12}$', doc_num) or re.match(r'^[A-Z]{5}\d{4}[A-Z]$', doc_num):
        is_id_card = True

    if not is_id_card:
        amount_match = re.search(r'(?:Amount|Value|Cost|Sum|Rs\.?|INR):\s*([\d,]+)', text, re.IGNORECASE)
        area_match = re.search(r'(?:Area|Size|Land):\s*([\d,]+)\s*(?:sq\s*ft|sq\.?\s*ft|acres|sq\s*meters)?', text, re.IGNORECASE)
        if amount_match:
            fields["amount_or_area"] = amount_match.group(1).strip()
        elif area_match:
            fields["amount_or_area"] = area_match.group(1).strip()
        else:
            num_matches = re.finditer(r'\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b|\b\d{4,9}\b', text)
            for m in num_matches:
                val = m.group(0).strip()
                if len(val) == 4 and (val.startswith("19") or val.startswith("20")):
                    continue
                fields["amount_or_area"] = val
                break

    # 5. Issuing Authority
    authority_match = re.search(r'(?:Issuer|Authority|Issued By|Office of):\s*([A-Za-z\s,]+)(?:\n|$)', text, re.IGNORECASE)
    if authority_match:
        fields["issuing_authority"] = authority_match.group(1).strip()
    else:
        if "RTO" in text:
            fields["issuing_authority"] = "RTO Department"
        elif "UIDAI" in text:
            fields["issuing_authority"] = "UIDAI"
        elif "Income Tax" in text:
            fields["issuing_authority"] = "Income Tax Department"
        elif "Government" in text:
            fields["issuing_authority"] = "Government Registry Office"

    return fields

def run_logical_checks(fields, text):
    """
    Performs logical consistency verification checks.
    Returns list of issues detected and whether a mismatch occurred.
    """
    issues = []
    mismatch = False
    
    # 1. Date Sequence Validation
    if fields["date"]:
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                date_val = datetime.strptime(fields["date"].strip(), fmt)
                if date_val > datetime.today():
                    issues.append("Document date is in the future.")
                    mismatch = True
                break
            except ValueError:
                continue

    # 2. Document Number Format Validation
    doc_num = fields["document_number"].replace(" ", "")
    if re.match(r'^\d{12}$', doc_num):
        if not validate_verhoeff(doc_num):
            issues.append("Aadhaar Verhoeff checksum validation failed.")
            mismatch = True
    elif doc_num == "":
        issues.append("Document identifier could not be extracted.")
        # We don't flag as full mismatch, but list as issue
    
    return issues, mismatch

def analyze_ocr(file_path):
    """
    Main OCR layer entry point. Extracts text, classifies document type,
    parses standard fields, and performs logical validation checks.
    """
    text = extract_text_from_document(file_path)
    doc_type, confidence = classify_by_text(text)
    extracted_fields = parse_extracted_fields(text)
    issues, mismatch = run_logical_checks(extracted_fields, text)
    
    status = "SUSPICIOUS" if mismatch else "NORMAL"
    reason = " | ".join(issues) if issues else "Document classification and validation checks passed."
    
    return {
        "layer": "OCR",
        "status": status,
        "doc_type": doc_type,
        "confidence": confidence,
        "text_length": len(text),
        "extracted_fields": extracted_fields,
        "issues": issues,
        "mismatch": mismatch,
        "reason": reason
    }
