# Anveshan AI - Document Forgery Detection System

Anveshan AI is an offline, multi-layer document forgery detection prototype built to safeguard KYC and verification workflows. It analyses document images (JPEG, JPG, PNG) and PDFs to check for visual modifications, compression anomalies, metadata manipulation, and logical textual inconsistencies.

---

## 🚀 Problem Statement

In digital verification platforms, fraudulent or forged documents (such as tampered Aadhaar cards, PAN cards, bank statements, or certificates) represent a severe threat. Modern digital editors (like Canva or Photoshop) make it easy to alter document text, photos, or signatures without leaving obvious visual clues. 

**Anveshan AI** addresses this problem by running an uploaded document through four distinct forensic analysis layers and using a unified **Fusion Engine** to make a final prediction (Genuine vs. Forged) with confidence metrics and detailed evidence.

---

## 🏛️ System Architecture

Anveshan AI employs a layered forensic verification pipeline:

```
                  ┌──────────────────────┐
                  │ Uploaded Document    │
                  └──────────┬───────────┘
                             │
         ┌───────────────────┼───────────────────┐
         ▼                   ▼                   ▼
   ┌───────────┐       ┌───────────┐       ┌───────────┐
   │ OCR Layer │       │ CNN Layer │       │ ELA Layer │
   │           │       │           │       │ (Heatmap) │
   └─────┬─────┘       └─────┬─────┘       └─────┬─────┘
         │                   │                   │
         │                   ├───────────────────┘
         │                   ▼
         │           ┌───────────────┐
         │           │Metadata Layer │
         │           └───────┬───────┘
         │                   │
         └───────────┬───────┘
                     ▼
             ┌───────────────┐
             │ Fusion Engine │
             └───────┬───────┘
                     ▼
             ┌───────────────┐
             │ Final Report  │
             └───────────────┘
```

---

## 🛡️ AI Layers

### 1. OCR Intelligence Layer (`backend/ocr/`)
- **Text Extraction**: Uses PyPDF2 for digital PDFs, and PyTesseract (with fallback to EasyOCR) for document images.
- **Document Classification**: Evaluates OCR keywords to automatically classify the document type (e.g. Aadhaar Card, PAN Card, Driving License, Bank Statement, Land Record).
- **Logical Verification**: Runs strict validation rules:
  - Validates Aadhaar card numbers using the **Verhoeff checksum algorithm**.
  - Verifies date ordering (flags future dates).
  - Checks numerical plausibility of financial values and land areas.
  - Flags layout/checksum mismatches to the Fusion Engine.

### 2. CNN Deep Forgery Layer (`backend/cnn/`)
- **Model**: Pre-trained MobileNetV2 architecture loaded from `anveshan_mobilenetv2_final_production.pth`.
- **Functionality**: Extracts high-level spatial visual features from the document image to identify splicing, texture anomalies, or copy-paste boundaries.
- **Priority**: CNN has the highest priority in the final verdict compilation.

### 3. Metadata Tampering Layer (`backend/metadata/`)
- **Inspection**: Analyzes EXIF tags in images (exifread/PIL) and document headers in PDFs.
- **Detections**:
  - Checks for editing software signatures (Canva, Photoshop, Acrobat, Lightroom, etc.).
  - Analyzes timeline consistency (e.g. modification date significantly after creation date).
  - Flags incomplete or scrubbed GPS data.
- **Fallback**: Runs gracefully and returns `UNKNOWN` status if no metadata exists.

### 4. Error Level Analysis (ELA) Layer (`backend/ela/`)
- **Concept**: Resaving an image at a specific JPEG quality (90%) introduces uniform compression artifacts. Regions that have been edited or copy-pasted will show a different error level than authentic regions.
- **Output**: Generates a high-contrast ELA heatmap (`ela_result.jpg`) using OpenCV color-mapping and calculates an anomaly score.

### 5. Fusion Engine (`backend/fusion/`)
Aggregates alerts using prioritised logic:
- If CNN visual layer detects a forgery, the risk score is strongly increased.
- If ELA, Metadata software flags, or OCR logical mismatches are present, they cumulatively increase risk.
- Returns the final report including status, risk level, confidence, and specific evidence.

---

## 💻 How to Run

### 1. Install System Dependencies (Tesseract OCR)
Anveshan AI uses `pytesseract` for image OCR, which relies on the Google Tesseract OCR binary.
- **Windows**: Download and install the Tesseract installer (e.g., from [UB-Mannheim](https://github.com/UB-Mannheim/tesseract/wiki)). Add the Tesseract install directory (`C:\Program Files\Tesseract-OCR`) to your system environment variables (`PATH`).
- *Note: If Tesseract is not installed on the host machine, the OCR layer will automatically fall back to EasyOCR.*

### 2. Install Python Dependencies
Install the required Python packages:
```bash
pip install -r requirements.txt
```

### 3. Run Integration Tests
Verify the backend and Fusion Engine pipeline by running the test script with sample documents (1 genuine PAN card, 2 Canva-edited forged documents):
```bash
python test.py
```

### 4. Run the Streamlit Dashboard
Launch the web interface locally:
```bash
streamlit run app.py
```
Open `http://localhost:8501` in your browser.
