import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from PIL import Image
import os
import torch.nn.functional as F

# --- Configuration ---
DEVICE = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
CLASS_NAMES = ['forged', 'genuine']
CLASS_TO_IDX = {'forged': 0, 'genuine': 1}
MODEL_DIR = os.path.dirname(os.path.abspath(__file__))
FINAL_MODEL_PATH = os.path.join(MODEL_DIR, "anveshan_mobilenetv2_final_production.pth")
OPTIMIZED_THRESHOLD = 0.5

# --- Model Loading Function ---
def _load_model(model_path, device):
    model = models.mobilenet_v2(weights=None)
    num_ftrs = model.classifier[1].in_features
    model.classifier = nn.Sequential(
        nn.Dropout(p=0.3),
        nn.Linear(num_ftrs, len(CLASS_NAMES))
    )
    if os.path.exists(model_path):
        model.load_state_dict(torch.load(model_path, map_location=device))
    else:
        print(f"[CNN Inference] Warning: Model weights file not found at {model_path}")
    model = model.to(device)
    model.eval()
    return model

# Load model globally once for efficiency
loaded_model = None

def get_loaded_model():
    global loaded_model
    if loaded_model is None:
        loaded_model = _load_model(FINAL_MODEL_PATH, DEVICE)
    return loaded_model

# --- Preprocessing pipeline ---
preprocess_transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
])

# --- Main Inference Function ---
def predict_document(image_path):
    """
    Performs document forgery detection and returns results in a specified dictionary format.

    Args:
        image_path (str): Path to the single document image.

    Returns:
        dict: Object with prediction, confidence, and a reason.
    """
    if not os.path.exists(image_path):
        return {
            "prediction": "UNKNOWN",
            "confidence": 0.0,
            "reason": f"Image file not found at: {image_path}"
        }

    try:
        image = Image.open(image_path).convert('RGB')
        image_tensor = preprocess_transform(image).unsqueeze(0).to(DEVICE)
        
        model = get_loaded_model()
        with torch.no_grad():
            outputs = model(image_tensor)
            probabilities = F.softmax(outputs, dim=1)

        prob_forged = probabilities[0, CLASS_TO_IDX['forged']].item()

        if prob_forged >= OPTIMIZED_THRESHOLD:
            predicted_class_label = "FORGED"
            confidence_value = prob_forged * 100
            reason_text = "Visual features indicate forged pattern. Requires forensic verification."
        else:
            predicted_class_label = "GENUINE"
            confidence_value = probabilities[0, CLASS_TO_IDX['genuine']].item() * 100
            reason_text = "Visual features indicate genuine pattern."

        return {
            "prediction": predicted_class_label,
            "confidence": round(confidence_value, 2),
            "reason": reason_text
        }
    except Exception as e:
        return {
            "prediction": "UNKNOWN",
            "confidence": 0.0,
            "reason": f"Error during inference: {str(e)}"
        }

if __name__ == '__main__':
    print("CNN inference layer loaded. Ready for prediction.")
