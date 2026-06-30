import os
import io
import numpy as np
from PIL import Image, ImageChops, ImageFile

# Allow loading of truncated images
ImageFile.LOAD_TRUNCATED_IMAGES = True

def analyze_ela(image_path, jpeg_quality=90, ela_result_path='ela_result.jpg', threshold=25, score_multiplier=1.2):
    """
    Performs Error Level Analysis (ELA) on an image to detect compression inconsistencies.
    If the file is a PDF, it will attempt to extract the first page as an image.
    """
    result = {
        "layer": "ELA",
        "status": "NORMAL",
        "ela_score": 0,
        "reason": "No major compression inconsistency detected."
    }

    # 1. Error handling: invalid file
    if not os.path.exists(image_path):
        result["reason"] = f"Error: File not found at {image_path}"
        return result

    # 2. Check file extension and handle PDF rendering if possible
    filename, file_extension = os.path.splitext(image_path)
    file_extension = file_extension.lower()
    img_bytes = None
    
    # If PDF, attempt to convert first page to image bytes using PyMuPDF (fitz) or pypdf fallback
    if file_extension == '.pdf':
        try:
            import fitz
            doc = fitz.open(image_path)
            if len(doc) > 0:
                page = doc.load_page(0)
                pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0))
                img_bytes = pix.tobytes("png")
        except Exception as e_pdf:
            print(f"[ELA Layer] Warning: Failed to render PDF page for ELA: {e_pdf}")
            result["reason"] = "ELA bypassed: PDF rendering is not supported on this file format."
            return result

    temp_ela_path = "_temp_ela_image.jpg"

    try:
        # Load image
        if img_bytes:
            original_image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        else:
            if file_extension not in ['.jpg', '.jpeg', '.png']:
                result["reason"] = f"Unsupported file format {file_extension} for ELA."
                return result
            original_image = Image.open(image_path).convert("RGB")

        # 3. Re-save the image using fixed JPEG compression quality
        original_image.save(temp_ela_path, 'JPEG', quality=jpeg_quality)
        recompressed_image = Image.open(temp_ela_path).convert("RGB")

        # 4. Compare: Original image VS Compressed image
        # ImageChops.difference calculates the absolute difference
        ela_diff = ImageChops.difference(original_image, recompressed_image)

        # Convert to grayscale numpy array for score calculation
        ela_diff_np = np.array(ela_diff.convert('L'))

        # 5. Generate ELA difference image (heatmap)
        try:
            import cv2
            # Use OpenCV for colormapping to create a high-contrast heatmap effect
            heatmap = cv2.applyColorMap(ela_diff_np, cv2.COLORMAP_JET)
            ela_heatmap_image = Image.fromarray(cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB))
            ela_heatmap_image.save(ela_result_path)
        except Exception as e_cv:
            # Fallback if cv2 is missing colormap or fails
            print(f"[ELA Layer] OpenCV heatmap generation failed: {e_cv}. Using grayscale diff.")
            # Amplify difference for visibility
            amplified_diff = ImageChops.multiply(ela_diff, Image.new('RGB', ela_diff.size, (255//threshold, 255//threshold, 255//threshold)))
            amplified_diff.save(ela_result_path)

        # 6. Calculate ELA anomaly score based on high-difference pixels
        high_diff_pixels = ela_diff_np[ela_diff_np > threshold]
        if high_diff_pixels.size > 0:
            ela_score = int(np.mean(high_diff_pixels) * score_multiplier)
        else:
            ela_score = 0

        # Cap score at 100
        ela_score = min(ela_score, 100)

        # 7. Decide: NORMAL or SUSPICIOUS
        # Threshold: > 35 suggests compression anomalies (tuned for document forgery)
        if ela_score > 35:
            result["status"] = "SUSPICIOUS"
            result["reason"] = f"Compression anomaly detected (score {ela_score}). Localized editing is likely."
        else:
            result["status"] = "NORMAL"
            result["reason"] = "Compression profile is uniform. No editing patterns found."

        result["ela_score"] = ela_score

    except Exception as e:
        print(f"[ELA Layer] ELA analysis error: {e}")
        result["reason"] = f"ELA error: {str(e)}"
    finally:
        # Clean up temporary file
        if os.path.exists(temp_ela_path):
            try:
                os.remove(temp_ela_path)
            except Exception:
                pass

    return result

if __name__ == '__main__':
    print("ELA layer module loaded. Ready for analysis.")
