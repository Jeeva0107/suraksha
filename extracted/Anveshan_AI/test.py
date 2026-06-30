import os
import json
from backend.cnn.inference import predict_document
from backend.ocr.ocr_layer import analyze_ocr
from backend.metadata.metadata_layer import analyze_metadata_layer
from backend.ela.ela_layer import analyze_ela
from backend.fusion.fusion_engine import compute_fusion_result

# Paths to the test documents (resolved relative to this script's directory)
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
test_docs = [
    {
        "name": "Genuine Document (PAN Card)",
        "path": os.path.join(SCRIPT_DIR, "sample_docs", "genuine_pan.jpeg"),
        "expected": "GENUINE"
    },
    {
        "name": "Forged Document 1 (Canva Edited PAN Sign)",
        "path": os.path.join(SCRIPT_DIR, "sample_docs", "forged_pan.png"),
        "expected": "FORGED"
    },
    {
        "name": "Forged Document 2 (Aadhaar Picture Edit Canva)",
        "path": os.path.join(SCRIPT_DIR, "sample_docs", "forged_aadhar.png"),
        "expected": "FORGED"
    }
]

def run_test():
    print("=" * 60)
    print("            ANVESHAN AI - OFFLINE FORENSIC SUITE")
    print("                 INTEGRATION TEST RUNNER")
    print("=" * 60)

    for i, doc in enumerate(test_docs, 1):
        print(f"\n[{i}/3] Testing Document: {doc['name']}")
        print(f"Path: {doc['path']} | Expected: {doc['expected']}")
        print("-" * 50)
        
        # Verify file exists
        if not os.path.exists(doc["path"]):
            print(f"ERROR: Test document not found at {doc['path']}")
            continue
            
        # 1. OCR Layer
        print("Running OCR Layer...")
        ocr_res = analyze_ocr(doc["path"])
        print(f"   -> Doc Type: {ocr_res['doc_type']} ({ocr_res['confidence']}% confidence)")
        print(f"   -> OCR Status: {ocr_res['status']} | Mismatch: {ocr_res['mismatch']}")
        
        # 2. CNN Forgery Layer
        print("Running CNN Visual Layer...")
        cnn_res = predict_document(doc["path"])
        print(f"   -> CNN Verdict: {cnn_res['prediction']} ({cnn_res['confidence']}% confidence)")
        print(f"   -> Reason: {cnn_res['reason']}")
        
        # 3. Metadata Layer
        print("Running Metadata Layer...")
        meta_res = analyze_metadata_layer(doc["path"])
        print(f"   -> Metadata Status: {meta_res['status']} | Risk Score: {meta_res['risk_score']}")
        print(f"   -> Reason: {meta_res['reason']}")
        
        # 4. ELA Layer
        print("Running ELA Layer...")
        ela_res = analyze_ela(doc["path"], ela_result_path=f"ela_result_test_{i}.jpg")
        print(f"   -> ELA Status: {ela_res['status']} | ELA Score: {ela_res['ela_score']}")
        print(f"   -> Reason: {ela_res['reason']}")
        
        # 5. Fusion Engine
        print("Running Fusion Engine...")
        fusion_res = compute_fusion_result(cnn_res, ocr_res, meta_res, ela_res)
        print("\n" + "*" * 40)
        print("             FUSION REPORT")
        print("*" * 40)
        print(f"Verdict     : {fusion_res['final_result']}")
        print(f"Risk Level  : {fusion_res['risk_level']}")
        print(f"Confidence  : {fusion_res['confidence']}")
        print("Evidence Items:")
        if fusion_res['evidence']:
            for ev in fusion_res['evidence']:
                print(f"  {ev.replace('✓', '*')}")
        else:
            print("  No anomalies detected.")
        print("*" * 40)
        
        # Validate result match
        if fusion_res['final_result'] == doc['expected']:
            print(f"\n>>> TEST PASSED: Obtained {fusion_res['final_result']} as expected. <<<")
        else:
            print(f"\n>>> TEST FAILED: Expected {doc['expected']}, got {fusion_res['final_result']}. <<<")
        print("=" * 60)

if __name__ == "__main__":
    run_test()
