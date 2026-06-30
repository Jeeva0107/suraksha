import os
import re
from datetime import datetime

def _parse_exif_date(date_str):
    """
    Helper to parse EXIF date strings into datetime objects.
    EXIF dates are often in 'YYYY:MM:DD HH:MM:SS' format.
    """
    if not date_str:
        return None
    try:
        date_str = date_str.replace('\x00', '').strip()
        # Handle correct EXIF date format (sometimes has extra characters)
        match = re.match(r"(\d{4})[-:](\d{2})[-:](\d{2})\s+(\d{2}):(\d{2}):(\d{2})", date_str)
        if match:
            return datetime(*map(int, match.groups()))
        return datetime.strptime(date_str, '%Y:%m:%d %H:%M:%S')
    except ValueError:
        return None

def _parse_pdf_date(date_str):
    """
    Helper to parse PDF date strings into datetime objects.
    PDF dates are often in 'D:YYYYMMDDHHmmSS[+|-ZZ'HH']' format.
    """
    if not date_str:
        return None
    match = re.match(r"D:(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})", date_str)
    if match:
        try:
            return datetime(*map(int, match.groups()))
        except ValueError:
            pass
    return None

def read_image_metadata(file_path):
    """Reads EXIF metadata from an image file using PIL and exifread."""
    extracted_metadata = {}
    try:
        # 1. First try using exifread for standard EXIF tags
        import exifread
        with open(file_path, 'rb') as f:
            tags = exifread.process_file(f, details=False)
            
        if tags:
            extracted_metadata['Creation Date'] = str(tags.get('EXIF DateTimeOriginal', ''))
            extracted_metadata['Modification Date'] = str(tags.get('Image DateTime', ''))
            extracted_metadata['Camera Make'] = str(tags.get('Image Make', ''))
            extracted_metadata['Camera Model'] = str(tags.get('Image Model', ''))
            extracted_metadata['Software Used'] = str(tags.get('Image Software', ''))
            
            gps_info = {}
            if any(key.startswith('GPS ') for key in tags.keys()):
                if 'GPS GPSLatitude' in tags and 'GPS GPSLongitude' in tags:
                    gps_info['Latitude'] = str(tags['GPS GPSLatitude'])
                    gps_info['Longitude'] = str(tags['GPS GPSLongitude'])
                    gps_info['Latitude Ref'] = str(tags.get('GPS GPSLatitudeRef', ''))
                    gps_info['Longitude Ref'] = str(tags.get('GPS GPSLongitudeRef', ''))
                else:
                    gps_info['Status'] = 'Incomplete GPS data or removed'
            if gps_info:
                extracted_metadata['GPS Information'] = gps_info

        # 2. Try PIL Image metadata fallback as well
        from PIL import Image
        img = Image.open(file_path)
        if hasattr(img, '_getexif') and img._getexif():
            exif = img._getexif()
            # Map standard EXIF tags to readable values if not already found
            # 271: Make, 272: Model, 305: Software, 306: DateTime, 36867: DateTimeOriginal
            if not extracted_metadata.get('Camera Make') and 271 in exif:
                extracted_metadata['Camera Make'] = str(exif[271])
            if not extracted_metadata.get('Camera Model') and 272 in exif:
                extracted_metadata['Camera Model'] = str(exif[272])
            if not extracted_metadata.get('Software Used') and 305 in exif:
                extracted_metadata['Software Used'] = str(exif[305])
            if not extracted_metadata.get('Modification Date') and 306 in exif:
                extracted_metadata['Modification Date'] = str(exif[306])
            if not extracted_metadata.get('Creation Date') and 36867 in exif:
                extracted_metadata['Creation Date'] = str(exif[36867])

        # Filter empty fields
        clean_meta = {}
        for k, v in extracted_metadata.items():
            if isinstance(v, dict) and v:
                clean_meta[k] = v
            elif isinstance(v, str) and v.strip():
                clean_meta[k] = v.strip()
                
        return clean_meta
    except Exception as e:
        print(f"[Metadata Layer] Error reading image metadata: {e}")
        return {}

def read_pdf_metadata(file_path):
    """Reads metadata from a PDF file using PyPDF2."""
    extracted_metadata = {}
    try:
        import PyPDF2
        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            info = reader.metadata
            
        if info:
            extracted_metadata['Creator'] = info.get('/Creator', '')
            extracted_metadata['Producer'] = info.get('/Producer', '')
            extracted_metadata['Creation Date'] = info.get('/CreationDate', '')
            extracted_metadata['Modification Date'] = info.get('/ModDate', '')

        # Filter empty fields
        clean_meta = {}
        for k, v in extracted_metadata.items():
            if isinstance(v, str) and v.strip():
                clean_meta[k] = v.strip()
                
        return clean_meta
    except Exception as e:
        print(f"[Metadata Layer] Error reading PDF metadata: {e}")
        return {}

def analyze_metadata(metadata_type, metadata_dict):
    """
    Analyzes extracted metadata for suspicious indicators and calculates a risk score.
    Returns: (risk_score, reason_list)
    """
    risk_score = 0
    reason = []

    suspicious_keywords = [
        "Adobe Photoshop", "Adobe Acrobat", "Canva", "GIMP", "CorelDRAW",
        "Affinity Photo", "Pixelmator", "Figma", "Inkscape", "Krita",
        "Photopea", "Snapseed", "Lightroom"
    ]

    # Rule 1: Editing Software Detection (High Risk)
    if metadata_type == 'image':
        software_used = metadata_dict.get('Software Used', '').lower()
        for keyword in suspicious_keywords:
            if keyword.lower() in software_used:
                risk_score += 40
                reason.append(f"Editing software '{keyword}' detected in metadata.")
                break
    elif metadata_type == 'pdf':
        creator = metadata_dict.get('Creator', '').lower()
        producer = metadata_dict.get('Producer', '').lower()
        for keyword in suspicious_keywords:
            if keyword.lower() in creator or keyword.lower() in producer:
                risk_score += 40
                reason.append(f"Editing software signature '{keyword}' detected in Creator or Producer fields.")
                break

    # Rule 2: Missing Metadata (Medium Risk)
    if metadata_dict:
        if metadata_type == 'image':
            if not metadata_dict.get('Creation Date'):
                risk_score += 15
                reason.append("Missing Creation Date in image metadata.")
            if not metadata_dict.get('Modification Date'):
                risk_score += 15
                reason.append("Missing Modification Date in image metadata.")
            
            camera_make = metadata_dict.get('Camera Make', '')
            camera_model = metadata_dict.get('Camera Model', '')
            if not camera_make and not camera_model:
                risk_score += 15
                reason.append("Missing camera capture tags (indicates digital scan/screenshot or metadata stripped).")
            elif not camera_make or not camera_model:
                risk_score += 15
                reason.append("Incomplete camera device info (Make/Model mismatch).")
                
        elif metadata_type == 'pdf':
            if not metadata_dict.get('Creation Date'):
                risk_score += 15
                reason.append("Missing Creation Date in PDF metadata.")
            if not metadata_dict.get('Modification Date'):
                risk_score += 15
                reason.append("Missing Modification Date in PDF metadata.")
            if not metadata_dict.get('Creator'):
                risk_score += 15
                reason.append("Missing PDF Creator field.")
            if not metadata_dict.get('Producer'):
                risk_score += 15
                reason.append("Missing PDF Producer field.")

    # Rule 3: Metadata Inconsistency (High Risk)
    creation_date_str = metadata_dict.get('Creation Date', '')
    modification_date_str = metadata_dict.get('Modification Date', '')

    creation_dt = None
    modification_dt = None

    if metadata_type == 'image':
        creation_dt = _parse_exif_date(creation_date_str)
        modification_dt = _parse_exif_date(modification_date_str)
    elif metadata_type == 'pdf':
        creation_dt = _parse_pdf_date(creation_date_str)
        modification_dt = _parse_pdf_date(modification_date_str)

    if creation_dt and modification_dt and modification_dt > creation_dt:
        time_diff = (modification_dt - creation_dt).total_seconds()
        if time_diff > 300:  # modified more than 5 minutes after creation
            risk_score += 30
            reason.append(f"Metadata timeline inconsistency: Modified {(time_diff/60):.1f} mins after creation.")

    if metadata_type == 'image':
        camera_make = metadata_dict.get('Camera Make', '')
        camera_model = metadata_dict.get('Camera Model', '')
        if camera_make and not camera_model:
            risk_score += 20
            reason.append("Camera Make is present but Model is missing.")
            
        has_other_exif = bool(camera_make or camera_model or metadata_dict.get('Software Used', ''))
        has_gps_info = bool(metadata_dict.get('GPS Information'))
        if has_other_exif and not has_gps_info:
            risk_score += 20
            reason.append("GPS metadata missing while other device info is present (possible metadata scrubbing).")

    # Rule 4: PDF Metadata Creator/Producer match
    if metadata_type == 'pdf':
        creator = metadata_dict.get('Creator', '')
        producer = metadata_dict.get('Producer', '')
        if creator and producer and creator != producer:
            risk_score += 15
            reason.append(f"PDF Software Inconsistency: Creator ({creator}) and Producer ({producer}) do not match.")

    # Cap risk score at 100
    risk_score = min(risk_score, 100)
    return risk_score, reason

def analyze_metadata_layer(file_path):
    """
    Main Metadata layer entry point. Extracts and evaluates EXIF/structural metadata.
    Does not raise errors if no metadata is found or format is unsupported.
    """
    if not os.path.exists(file_path):
        return {
            "layer": "Metadata",
            "status": "UNKNOWN",
            "risk_score": 0,
            "reason": "File not found.",
            "metadata": {}
        }

    file_extension = os.path.splitext(file_path)[1].lower()
    metadata_dict = {}
    metadata_type = None

    if file_extension in ['.jpg', '.jpeg', '.png']:
        metadata_type = 'image'
        metadata_dict = read_image_metadata(file_path)
    elif file_extension == '.pdf':
        metadata_type = 'pdf'
        metadata_dict = read_pdf_metadata(file_path)
    else:
        return {
            "layer": "Metadata",
            "status": "UNKNOWN",
            "risk_score": 0,
            "reason": f"Unsupported file type: {file_extension}. Metadata layer only supports JPG, JPEG, PNG, PDF.",
            "metadata": {}
        }

    if not metadata_dict:
        return {
            "layer": "Metadata",
            "status": "UNKNOWN",
            "risk_score": 0,
            "reason": "No metadata found. Authenticity cannot be verified using metadata alone.",
            "metadata": {}
        }

    risk_score, reasons = analyze_metadata(metadata_type, metadata_dict)
    
    # Status mapping based on calculated risk score
    # Any risk_score >= 30 is classified as SUSPICIOUS
    status = "SUSPICIOUS" if risk_score >= 30 else "NORMAL"
    reason_str = " | ".join(reasons) if reasons else "No metadata anomalies detected."

    return {
        "layer": "Metadata",
        "status": status,
        "risk_score": risk_score,
        "reason": reason_str,
        "metadata": metadata_dict
    }
