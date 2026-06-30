import os
import json
from datetime import datetime
import re

# Install missing libraries if not already installed
try:
    import PIL
except ImportError:
    !pip install Pillow
try:
    import exifread
except ImportError:
    !pip install exifread
try:
    import PyPDF2
except ImportError:
    !pip install PyPDF2

from PIL import Image
import exifread
import PyPDF2

def _parse_exif_date(date_str):
    """
    Helper to parse EXIF date strings into datetime objects.
    EXIF dates are often in 'YYYY:MM:DD HH:MM:SS' format.
    """
    if not date_str:
        return None
    try:
        # Remove any null characters or other non-printable chars
        date_str = date_str.replace('\x00', '').strip()
        return datetime.strptime(date_str, '%Y:%m:%d %H:%MM:%S')
    except ValueError:
        return None

def _parse_pdf_date(date_str):
    """
    Helper to parse PDF date strings into datetime objects.
    PDF dates are often in 'D:YYYYMMDDHHmmSS[+|-ZZ'HH']' format.
    """
    if not date_str:
        return None
    # Remove 'D:' prefix if present and handle timezone info
    match = re.match(r"D:(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})", date_str)
    if match:
        try:
            return datetime(*map(int, match.groups()))
        except ValueError:
            pass
    return None

def read_image_metadata(file_path):
    """
    Reads EXIF metadata from an image file.
    Args:
        file_path (str): Path to the image file.
    Returns:
        dict: A dictionary containing extracted image metadata.
              Returns an empty dictionary if an error occurs or no metadata is found.
    """
    # Check if libraries are imported successfully after potential installation
    if 'Image' not in globals() or 'exifread' not in globals():
        print("Image processing libraries are not available after installation attempt.")
        return {}

    try:
        with open(file_path, 'rb') as f:
            tags = exifread.process_file(f)

        if not tags:
            print(f"No EXIF metadata found in {file_path}")
            return {} # Returns {} if no EXIF tags at all

        extracted_metadata = {} # Use a temp dict to collect specific fields
        extracted_metadata['Creation Date'] = str(tags.get('EXIF DateTimeOriginal', ''))
        extracted_metadata['Modification Date'] = str(tags.get('Image DateTime', ''))
        extracted_metadata['Camera Make'] = str(tags.get('Image Make', ''))
        extracted_metadata['Camera Model'] = str(tags.get('Image Model', ''))
        extracted_metadata['Software Used'] = str(tags.get('Image Software', ''))

        gps_info = {}
        # Check if GPS data exists at all
        if any(key.startswith('GPS ') for key in tags.keys()):
            if 'GPS GPSLatitude' in tags and 'GPS GPSLongitude' in tags:
                gps_info['Latitude'] = str(tags['GPS GPSLatitude'])
                gps_info['Longitude'] = str(tags['GPS GPSLongitude'])
                gps_info['Latitude Ref'] = str(tags.get('GPS GPSLatitudeRef', ''))
                gps_info['Longitude Ref'] = str(tags.get('GPS GPSLongitudeRef', ''))
            else:
                # Indicates some GPS tags were found, but lat/lon were not, possibly removed or incomplete
                gps_info['Status'] = 'Incomplete GPS data or removed'
        if gps_info:
            extracted_metadata['GPS Information'] = gps_info

        # Check if all collected fields are empty or only contain whitespace.
        # This means the dictionary is not truly empty, but its content is.
        has_meaningful_metadata = False
        for key, value in extracted_metadata.items():
            if isinstance(value, dict): # For GPS info, check if it's non-empty
                if value:
                    has_meaningful_metadata = True
                    break
            elif isinstance(value, str):
                if value.strip(): # Check for non-empty string after stripping whitespace
                    has_meaningful_metadata = True
                    break

        if not has_meaningful_metadata:
            print(f"No meaningful metadata extracted from {file_path}")
            return {} # Return truly empty dict to trigger the 'Original document' path in main()

        return extracted_metadata # Return the actual extracted metadata if meaningful
    except Exception as e:
        print(f"Error reading image metadata from {file_path}: {e}")
        return {}

def read_pdf_metadata(file_path):
    """
    Reads metadata from a PDF file.
    Args:
        file_path (str): Path to the PDF file.
    Returns:
        dict: A dictionary containing extracted PDF metadata.
              Returns an empty dictionary if an error occurs or no metadata is found.
    """
    # Check if PyPDF2 is imported successfully after potential installation
    if 'PyPDF2' not in globals():
        print("PDF processing library is not available after installation attempt.")
        return {}

    try:
        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            info = reader.metadata

        if not info:
            print(f"No PDF metadata found in {file_path}")
            return {} # Returns {} if no PDF info

        extracted_metadata = {} # Use temp dict
        extracted_metadata['Creator'] = info.get('/Creator', '')
        extracted_metadata['Producer'] = info.get('/Producer', '')
        extracted_metadata['Creation Date'] = info.get('/CreationDate', '')
        extracted_metadata['Modification Date'] = info.get('/ModDate', '')

        has_meaningful_metadata = False
        for key, value in extracted_metadata.items():
            if value.strip():
                has_meaningful_metadata = True
                break

        if not has_meaningful_metadata:
            print(f"No meaningful metadata extracted from {file_path}")
            return {} # Return truly empty dict to trigger the 'Original document' path in main()

        return extracted_metadata # Return the actual extracted metadata if meaningful
    except Exception as e:
        print(f"Error reading PDF metadata from {file_path}: {e}")
        return {}

def analyze_metadata(metadata_type, metadata_dict):
    """
    Analyzes extracted metadata for suspicious indicators and calculates a risk score.
    Args:
        metadata_type (str): Type of file ('image' or 'pdf').
        metadata_dict (dict): Dictionary of extracted metadata.
    Returns:
        tuple: (risk_score, reason_list)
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
                risk_score += 30 # High Risk
                reason.append(f"Editing software '{keyword}' detected in 'Software Used'.")
                break
    elif metadata_type == 'pdf':
        creator = metadata_dict.get('Creator', '').lower()
        producer = metadata_dict.get('Producer', '').lower()
        for keyword in suspicious_keywords:
            if keyword.lower() in creator or keyword.lower() in producer:
                risk_score += 30 # High Risk
                reason.append(f"Editing software or suspicious tool '{keyword}' detected in 'Creator' or 'Producer'.")
                break

    # Rule 2: Missing Metadata (Medium Risk) - This only applies if SOME metadata was found
    # but specific key fields are absent. Completely missing metadata is handled in main().
    if metadata_dict:
        if metadata_type == 'image':
            if not metadata_dict.get('Creation Date').strip():
                risk_score += 25 # Medium Risk
                reason.append("Missing key metadata field: 'Creation Date'.")
            if not metadata_dict.get('Modification Date').strip():
                risk_score += 25 # Medium Risk
                reason.append("Missing key metadata field: 'Modification Date'.")
            # Check for Camera Make/Model only if not already flagged as entirely missing
            if (metadata_dict.get('Camera Make').strip() or metadata_dict.get('Camera Model').strip()) and \
               (not metadata_dict.get('Camera Make').strip() or not metadata_dict.get('Camera Model').strip()):
                 risk_score += 25
                 reason.append("Missing Camera Make or Camera Model (for photographs).")
            elif not metadata_dict.get('Camera Make').strip() and not metadata_dict.get('Camera Model').strip():
                risk_score += 25 # Medium Risk if both are missing
                reason.append("Missing key metadata fields: 'Camera Make' and 'Camera Model' (for photographs).")

        elif metadata_type == 'pdf':
            if not metadata_dict.get('Creation Date').strip():
                risk_score += 25 # Medium Risk
                reason.append("Missing key metadata field: 'Creation Date'.")
            if not metadata_dict.get('Modification Date').strip():
                risk_score += 25 # Medium Risk
                reason.append("Missing key metadata field: 'Modification Date'.")
            if not metadata_dict.get('Creator').strip():
                risk_score += 25 # Medium Risk
                reason.append("Missing key metadata field: 'Creator'.")
            if not metadata_dict.get('Producer').strip():
                risk_score += 25 # Medium Risk
                reason.append("Missing key metadata field: 'Producer'.")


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

    # Inconsistency: Modification Date is later than Creation Date by more than 5 minutes.
    if creation_dt and modification_dt and modification_dt > creation_dt:
        if (modification_dt - creation_dt).total_seconds() > 300: # 5 minutes
            risk_score += 30 # High Risk
            reason.append("File modified significantly after creation date (more than 5 minutes).")

    # Inconsistency for images: Camera Make exists but Camera Model is missing.
    if metadata_type == 'image':
        camera_make = metadata_dict.get('Camera Make', '').strip()
        camera_model = metadata_dict.get('Camera Model', '').strip()
        if camera_make and not camera_model:
            risk_score += 30 # High Risk
            reason.append("Camera Make exists but Camera Model is missing.")

        # Inconsistency for images: GPS metadata is removed while other EXIF metadata exists.
        # Heuristic: If Camera Make/Model or Software Used exists, but GPS is absent or incomplete.
        has_other_exif = bool(camera_make or camera_model or metadata_dict.get('Software Used', '').strip())
        has_gps_info = bool(metadata_dict.get('GPS Information'))

        if has_other_exif and not has_gps_info:
            risk_score += 30 # High Risk
            reason.append("GPS metadata appears to be removed or incomplete while other EXIF data exists.")


    # Rule 4: PDF Metadata Checks
    if metadata_type == 'pdf':
        creator = metadata_dict.get('Creator', '').strip()
        producer = metadata_dict.get('Producer', '').strip()

        # Creator and Producer are different editing applications.
        if creator and producer and creator != producer:
            # More specific check: if both contain suspicious keywords but are different
            creator_suspicious = any(k.lower() in creator.lower() for k in suspicious_keywords)
            producer_suspicious = any(k.lower() in producer.lower() for k in suspicious_keywords)
            if creator_suspicious and producer_suspicious:
                risk_score += 30 # High Risk
                reason.append("Creator and Producer fields contain different suspicious editing applications.")
            elif creator_suspicious or producer_suspicious:
                 # If one is suspicious and they are different, still an inconsistency
                risk_score += 20 # Medium-high risk
                reason.append("Creator and Producer fields are different, and one contains suspicious editing software.")
            else:
                # General difference, less critical
                risk_score += 10 # Low-medium risk
                reason.append("Creator and Producer fields are different.")

        # Producer contains Adobe Acrobat or similar editing software (covered by Rule 1 keywords)
        # "Metadata has been completely stripped" is implicitly handled by the 'Original document' path
        # if metadata_dict is completely empty. If the user clarifies this means something else,
        # we will adjust this logic.


    # Cap risk score at 100
    risk_score = min(risk_score, 100)

    return risk_score, reason

def generate_json_output(status, risk_score, reason_list, metadata_dict):
    """
    Generates the final JSON output structure.
    Args:
        status (str): Overall status (NORMAL, SLIGHTLY SUSPICIOUS, SUSPICIOUS).
        risk_score (int): Calculated risk score.
        reason_list (list): List of reasons for the risk score.
        metadata_dict (dict): Dictionary of all extracted metadata.
    Returns:
        dict: The final JSON structure as a dictionary.
    """
    output = {
        "layer": "Metadata",
        "status": status,
        "risk_score": risk_score,
        "reason": reason_list,
        "metadata": metadata_dict
    }
    return output

def main():
    """
    Main function to orchestrate metadata extraction, analysis, and JSON output.
    """
    # IMPORTANT: Only change this variable to test different files
    file_path = "JANANNI.png" # Change to your test file (e.g., 'sample.pdf', 'image.png')
    # ---------------------------------------------------------------------------

    if not os.path.exists(file_path):
        final_output = generate_json_output(
            "ERROR", 0, [f"File not found: {file_path}"], {}
        )
        print(json.dumps(final_output, indent=4))
        return

    file_extension = os.path.splitext(file_path)[1].lower()
    metadata_dict = {}
    metadata_type = None
    reasons = []
    risk_score = 0

    if file_extension in ['.jpg', '.jpeg', '.png']:
        metadata_type = 'image'
        metadata_dict = read_image_metadata(file_path)
    elif file_extension == '.pdf':
        metadata_type = 'pdf'
        metadata_dict = read_pdf_metadata(file_path)
    else:
        reasons.append(f"Unsupported file type: {file_extension}")
        final_output = generate_json_output(
            "UNSUPPORTED", 0, reasons, metadata_dict
        )
        print(json.dumps(final_output, indent=4))
        return

    if metadata_type and metadata_dict: # Only analyze if metadata was actually extracted
        risk_score, reasons = analyze_metadata(metadata_type, metadata_dict)
    elif metadata_type and not metadata_dict:
     risk_score = 30
     reasons.append("No metadata found. Authenticity cannot be verified using metadata alone.")

    # Determine overall status based on risk score
    status = "NORMAL"
    if 21 <= risk_score <= 50:
        status = "SLIGHTLY SUSPICIOUS"
    elif risk_score > 50:
        status = "SUSPICIOUS"

    final_output = generate_json_output(status, risk_score, reasons, metadata_dict)
    print(json.dumps(final_output, indent=4))

if __name__ == "__main__":
    main()