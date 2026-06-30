import streamlit as st
import os
import tempfile
from PIL import Image
import time

# Import layers and engine
from backend.cnn.inference import predict_document
from backend.ocr.ocr_layer import analyze_ocr
from backend.metadata.metadata_layer import analyze_metadata_layer
from backend.ela.ela_layer import analyze_ela
from backend.fusion.fusion_engine import compute_fusion_result

# ─── Streamlit Config ──────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Anveshan AI - Document Forgery Detection",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium styling (Dark Theme / Glassmorphism)
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&family=JetBrains+Mono:wght@400;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    .report-title {
        font-family: 'Outfit', sans-serif;
        font-weight: 700;
        letter-spacing: -0.5px;
        background: linear-gradient(135deg, #FF4B4B 0%, #FF8F8F 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 20px;
    }
    
    /* Report Container styling */
    .report-card {
        background-color: #0E1117;
        border: 2px solid #30363D;
        border-radius: 12px;
        padding: 30px;
        margin-top: 20px;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.5);
    }
    
    .report-header {
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.5rem;
        font-weight: 700;
        color: #8B949E;
        text-align: center;
        border-bottom: 1px dashed #30363D;
        padding-bottom: 15px;
        margin-bottom: 20px;
    }
    
    .report-section-title {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.9rem;
        color: #8B949E;
        text-transform: uppercase;
        margin-top: 15px;
        margin-bottom: 5px;
    }
    
    .report-verdict {
        font-family: 'Outfit', sans-serif;
        font-size: 2.2rem;
        font-weight: 700;
        text-align: center;
        margin-bottom: 15px;
    }
    
    .verdict-forged {
        color: #FF4B4B;
        text-shadow: 0 0 10px rgba(255, 75, 75, 0.3);
    }
    
    .verdict-genuine {
        color: #00D084;
        text-shadow: 0 0 10px rgba(0, 208, 132, 0.3);
    }
    
    .report-risk {
        font-family: 'Outfit', sans-serif;
        font-size: 1.5rem;
        font-weight: 600;
        text-align: center;
        margin-bottom: 20px;
        color: #F5A623;
    }
    
    .risk-high {
        color: #FF4B4B;
    }
    
    .risk-medium {
        color: #F5A623;
    }
    
    .risk-low {
        color: #00D084;
    }
    
    .report-evidence {
        background-color: #161B22;
        border-radius: 8px;
        padding: 15px;
        border: 1px solid #21262D;
    }
    
    .evidence-item {
        font-family: 'Outfit', sans-serif;
        font-size: 1rem;
        color: #C9D1D9;
        margin-bottom: 8px;
    }
    
    .report-ocr {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.95rem;
        color: #58A6FF;
        margin-top: 10px;
    }
    
    .stProgress > div > div > div > div {
        background-image: linear-gradient(to right, #FF4B4B, #F5A623);
    }
    </style>
""", unsafe_allow_html=True)

# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://img.icons8.com/nolan/128/security-shield.png", width=90)
    st.markdown("<h2 style='margin-top: 10px;'>Anveshan AI</h2>", unsafe_allow_html=True)
    st.markdown("Offline Document Forgery & Manipulation Detection Engine.")
    st.markdown("---")
    st.subheader("System Architecture")
    st.info("""
        1. **OCR Layer**: Classifies type and verifies fields.
        2. **CNN Layer**: Runs deep visual pattern checks.
        3. **Metadata Layer**: Analyzes EXIF & headers.
        4. **ELA Layer**: Detects compression variance.
        5. **Fusion Engine**: Aggregates all alerts.
    """)
    st.markdown("---")
    st.caption("Developed for Suraksha Hackathon © 2026")

# ─── Header ───────────────────────────────────────────────────────────────────
st.markdown("<h1 class='report-title'>🛡️ Anveshan AI - Forensic Analysis Dashboard</h1>", unsafe_allow_html=True)
st.write("Upload a document photo (JPEG/PNG) or PDF to analyze visual manipulation, metadata tampering, and content inconsistencies.")

# ─── File Uploader ────────────────────────────────────────────────────────────
uploaded_file = st.file_uploader(
    "Choose a document file...", 
    type=["jpg", "jpeg", "png", "pdf"],
    help="Supported formats: JPEG, PNG, PDF"
)

if uploaded_file is not None:
    # 1. Save uploaded file to temp path
    file_ext = os.path.splitext(uploaded_file.name)[1].lower()
    with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp_file:
        tmp_file.write(uploaded_file.read())
        tmp_file_path = tmp_file.name

    # UI columns layout for progress
    status_box = st.empty()
    progress_bar = st.progress(0)
    
    # Run pipeline with visual updates
    with st.spinner("Initializing forensic engines..."):
        # Step 1: OCR Layer
        status_box.markdown("⚡ *Executing Layer 1: OCR intelligence & Classification...*")
        progress_bar.progress(20)
        ocr_result = analyze_ocr(tmp_file_path)
        time.sleep(0.3)
        
        # Step 2: CNN Layer
        status_box.markdown("⚡ *Executing Layer 2: MobileNetV2 Deep Visual Check...*")
        progress_bar.progress(40)
        cnn_result = predict_document(tmp_file_path)
        time.sleep(0.3)

        # Step 3: Metadata Layer
        status_box.markdown("⚡ *Executing Layer 3: EXIF & Structural Header Scan...*")
        progress_bar.progress(60)
        metadata_result = analyze_metadata_layer(tmp_file_path)
        time.sleep(0.3)

        # Step 4: ELA Layer
        status_box.markdown("⚡ *Executing Layer 4: Error Level Analysis...*")
        progress_bar.progress(80)
        ela_result_img_path = os.path.join(tempfile.gettempdir(), f"ela_{int(time.time())}.jpg")
        ela_result = analyze_ela(tmp_file_path, ela_result_path=ela_result_img_path)
        time.sleep(0.3)

        # Step 5: Fusion Engine
        status_box.markdown("⚡ *Compiling Layer verdicts in Fusion Engine...*")
        progress_bar.progress(95)
        fusion_result = compute_fusion_result(cnn_result, ocr_result, metadata_result, ela_result)
        time.sleep(0.2)
        
        # Clear progress indicators
        status_box.empty()
        progress_bar.empty()

    # ─── Display Side-by-Side Images ──────────────────────────────────────────
    st.markdown("### 🔍 Forensic Visualizations")
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Original Uploaded Document**")
        if file_ext == '.pdf':
            # Render first page of PDF using PyMuPDF (fitz) if installed
            pdf_rendered = False
            try:
                import fitz
                doc = fitz.open(tmp_file_path)
                if len(doc) > 0:
                    page = doc.load_page(0)
                    pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
                    img_pil = Image.open(io.BytesIO(pix.tobytes("png")))
                    st.image(img_pil, use_container_width=True)
                    pdf_rendered = True
            except Exception:
                pass
            if not pdf_rendered:
                st.info("📄 PDF Uploaded. PyMuPDF renderer unavailable; showing placeholder.")
                st.image("https://img.icons8.com/papercut/150/pdf.png", width=150)
        else:
            try:
                st.image(Image.open(tmp_file_path), use_container_width=True)
            except Exception as e:
                st.error(f"Could not load original image: {e}")

    with col2:
        st.markdown("**Error Level Analysis (ELA) Heatmap**")
        if os.path.exists(ela_result_img_path) and ela_result.get("ela_score", 0) > 0:
            try:
                st.image(Image.open(ela_result_img_path), use_container_width=True)
            except Exception as e:
                st.error(f"Could not load ELA heatmap: {e}")
        else:
            st.info("ℹ️ ELA visual heatmap unavailable for this file format/type.")

    # ─── Display Anveshan AI Report ───────────────────────────────────────────
    st.markdown("### 📋 Final Analysis Report")
    
    verdict = fusion_result["final_result"]
    risk_level = fusion_result["risk_level"]
    confidence = fusion_result["confidence"]
    evidence = fusion_result["evidence"]
    doc_type = ocr_result["doc_type"]
    
    # Verdict CSS class
    verdict_class = "verdict-forged" if verdict == "FORGED" else "verdict-genuine"
    # Risk Level CSS class
    risk_class = f"risk-{risk_level.lower()}"
    
    # Build Evidence list HTML
    evidence_html = ""
    if evidence:
        for ev in evidence:
            evidence_html += f"<div class='evidence-item'>{ev}</div>"
    else:
        evidence_html = "<div class='evidence-item'>No visual, structural, or logical anomalies detected.</div>"

    # Monospace report display
    st.markdown(f"""
        <div class="report-card">
            <div class="report-header">ANVESHAN AI REPORT</div>
            
            <div class="report-section-title">Document Status</div>
            <div class="report-verdict {verdict_class}">{verdict}</div>
            
            <div class="report-section-title">Risk Level</div>
            <div class="report-risk {risk_class}">{risk_level} (Confidence: {confidence})</div>
            
            <div class="report-section-title">Forensic Evidence</div>
            <div class="report-evidence">
                {evidence_html}
            </div>
            
            <div class="report-section-title">OCR Analysis</div>
            <div class="report-ocr">
                Document type detected: {doc_type}
            </div>
        </div>
    """, unsafe_allow_html=True)

    # ─── Individual Layer Tabs (Detailed Forensic Inspection) ───────────────────
    st.markdown("<br>### 🛠️ Layer-by-Layer Forensic Inspection", unsafe_allow_html=True)
    tab1, tab2, tab3, tab4 = st.tabs(["CNN Layer", "OCR Layer", "Metadata Layer", "ELA Layer"])
    
    with tab1:
        st.subheader("MobileNetV2 Visual Forgery Detector")
        st.write(f"**Visual Verdict:** `{cnn_result.get('prediction')}`")
        st.write(f"**Confidence:** `{cnn_result.get('confidence')}%`")
        st.write(f"**Analysis Insight:** *{cnn_result.get('reason')}*")
        
    with tab2:
        st.subheader("OCR Structural & Logical Engine")
        st.write(f"**Detected Document Type:** `{ocr_result.get('doc_type')}` ({ocr_result.get('confidence')}% classification score)")
        st.write(f"**Logical Status:** `{ocr_result.get('status')}`")
        st.write(f"**Extracted Fields:**")
        st.json(ocr_result.get("extracted_fields", {}))
        if ocr_result.get("issues"):
            st.warning("⚠️ Flagged Inconsistencies:")
            for issue in ocr_result["issues"]:
                st.write(f"- {issue}")
                
    with tab3:
        st.subheader("EXIF & Document Metadata Engine")
        st.write(f"**Metadata Status:** `{metadata_result.get('status')}`")
        st.write(f"**Risk Contribution Score:** `{metadata_result.get('risk_score')}/100`")
        st.write(f"**Extracted Flags:** *{metadata_result.get('reason')}*")
        st.write(f"**Raw Metadata Fields:**")
        st.json(metadata_result.get("metadata", {}))
        
    with tab4:
        st.subheader("Error Level Analysis Engine")
        st.write(f"**ELA Profile Status:** `{ela_result.get('status')}`")
        st.write(f"**ELA Anomaly Score:** `{ela_result.get('ela_score')}/100`")
        st.write(f"**Reasoning:** *{ela_result.get('reason')}*")

    # Clean up files on disk when done
    try:
        os.remove(tmp_file_path)
    except Exception:
        pass
else:
    # Landing state
    st.info("👈 Please upload a document file in the sidebar or main panel to start the forensic detection analysis.")
    
    # Show case study examples
    st.markdown("### 📂 Quick Test Guidelines")
    st.write("To test this prototype locally, use the CLI verification runner:")
    st.code("python test.py", language="bash")
