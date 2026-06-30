import json

def compute_fusion_result(cnn_result, ocr_result, metadata_result, ela_result):
    """
    Combines the results from all forensic layers to determine the final document status.
    CNN has the highest priority. If CNN says FORGED, it strongly boosts the risk.
    """
    risk_score = 0
    evidence = []
    
    # 1. CNN Visual Forgery Detection (Highest Priority)
    cnn_pred = cnn_result.get("prediction", "GENUINE").upper()
    if cnn_pred == "FORGED":
        risk_score += 55
        evidence.append("✓ CNN detected visual manipulation")
        
    # 2. ELA Compression Anomaly Detection
    ela_status = ela_result.get("status", "NORMAL").upper()
    if ela_status == "SUSPICIOUS":
        risk_score += 20
        evidence.append("✓ ELA compression anomaly detected")
        
    # 3. Metadata Editing Software Detection
    meta_status = metadata_result.get("status", "NORMAL").upper()
    if meta_status == "SUSPICIOUS":
        risk_score += 15
        evidence.append("✓ Metadata suspicious")
        
    # 4. OCR Mismatch Detection
    ocr_mismatch = ocr_result.get("mismatch", False)
    ocr_status = ocr_result.get("status", "NORMAL").upper()
    if ocr_mismatch or ocr_status == "SUSPICIOUS":
        risk_score += 15
        ocr_reason = ocr_result.get("reason", "Logical validation failed")
        evidence.append(f"✓ OCR Mismatch: {ocr_reason}")

    # Determine final result
    # If total risk_score is 50 or higher, classify as FORGED
    if risk_score >= 50:
        final_result = "FORGED"
    else:
        final_result = "GENUINE"
        
    # Determine risk level
    if risk_score >= 70:
        risk_level = "HIGH"
    elif risk_score >= 30:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"
        
    # Determine confidence level based on consistency and layer agreement
    confidence = "HIGH"
    if final_result == "FORGED":
        # If CNN says FORGED and at least one other layer flags an issue
        if cnn_pred == "FORGED" and len(evidence) > 1:
            confidence = "HIGH"
        # If CNN says FORGED but all other layers are clean
        elif cnn_pred == "FORGED":
            confidence = "MEDIUM"
        # If CNN says GENUINE but ELA/Metadata/OCR anomalies override it
        else:
            confidence = "MEDIUM"
    else:
        # If genuine and everything agrees
        if len(evidence) == 0:
            confidence = "HIGH"
        # If genuine but one layer flagged an anomaly
        elif len(evidence) == 1:
            confidence = "MEDIUM"
        # If genuine but multiple minor anomalies (conflicting)
        else:
            confidence = "LOW"

    # If any error occurred in CNN, lower confidence
    if cnn_pred == "UNKNOWN" or "Error" in cnn_result.get("reason", ""):
        confidence = "LOW"
        
    return {
        "final_result": final_result,
        "risk_level": risk_level,
        "confidence": confidence,
        "evidence": evidence
    }
