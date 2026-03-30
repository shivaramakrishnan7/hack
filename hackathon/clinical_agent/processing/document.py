import fitz  # PyMuPDF # type: ignore
import pdfplumber # type: ignore
import pytesseract # type: ignore
import cv2 # type: ignore
import numpy as np # type: ignore
import os
from PIL import Image # type: ignore
from typing import List, Dict, Any, Optional

class DocumentProcessor:
    def __init__(self, tesseract_path: Optional[str] = None):
        if tesseract_path:
            pytesseract.pytesseract.tesseract_cmd = tesseract_path

    def process_file(self, file_path: str) -> Dict[str, Any]:
        """
        Main entry point for document processing.
        Determines file type and applies appropriate extraction.
        """
        ext = os.path.splitext(file_path)[1].lower()
        if ext == ".pdf":
            return self.process_pdf(file_path)
        elif ext in [".png", ".jpg", ".jpeg", ".tiff"]:
            return self.process_image(file_path)
        else:
            return {"text": "", "ocr_confidence": 0, "error": "Unsupported file format"}

    def process_pdf(self, file_path: str) -> Dict[str, Any]:
        """
        Extracts text from PDF, switching to OCR if necessary.
        """
        text_parts: List[str] = []
        try:
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    extracted = page.extract_text()
                    if extracted and isinstance(extracted, str):
                        text_parts.append(extracted)
            
            text = "\n".join(text_parts)
            
            # If text is very short, it might be a scanned PDF, so try OCR
            if len(text.strip()) < 50:
                print(f"Low text content in {file_path}, falling back to OCR.")
                return self.ocr_pdf_pages(file_path)
            
            return {"text": text, "ocr_confidence": 1.0, "source": "native_pdf"}
        except Exception as e:
            return {"text": "", "error": str(e), "source": "pdf_extraction_failed"}

    def preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """
        Applies OpenCV preprocessing for better OCR:
        Grayscale conversion, denoising, adaptive thresholding.
        """
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Denoising
        denoised = cv2.fastNlMeansDenoising(gray, h=10)
        
        # Adaptive Thresholding
        thresh = cv2.adaptiveThreshold(denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                        cv2.THRESH_BINARY, 11, 2)
        
        # Skew correction (simplified)
        coords = np.column_stack(np.where(thresh > 0))
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle
        (h, w) = image.shape[:2]
        center = (w // 2, h // 2)
        m = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(image, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        
        return rotated

    def process_image(self, file_path: str) -> Dict[str, Any]:
        """
        Performs OCR on an image with preprocessing.
        """
        image = cv2.imread(file_path)
        if image is None:
            return {"text": "", "ocr_confidence": 0, "error": "Could not read image"}
        
        preprocessed = self.preprocess_image(image)
        data = pytesseract.image_to_data(preprocessed, output_type=pytesseract.Output.DICT)
        
        # Calculate confidence
        confidences = [int(c) for c in data['conf'] if c != '-1']
        avg_conf = sum(confidences) / len(confidences) if confidences else 0
        text = " ".join([word for word, conf in zip(data['text'], data['conf']) if int(conf) > 0])
        
        return {"text": text, "ocr_confidence": avg_conf / 100.0, "source": "ocr"}

    def ocr_pdf_pages(self, file_path: str) -> Dict[str, Any]:
        """
        Converts PDF pages to images and runs OCR.
        """
        doc = fitz.open(file_path)
        full_text = ""
        total_conf = 0
        page_count = 0
        
        for i in range(len(doc)):
            page = doc.load_page(i)
            pix = page.get_pixmap()
            img_data = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
            
            # Save temporary image for processing
            temp_path = f"tmp_page_{i}.png"
            cv2.imwrite(temp_path, cv2.cvtColor(img_data, cv2.COLOR_RGB2BGR))
            
            result = self.process_image(temp_path)
            full_text += result.get("text", "") + "\n"
            total_conf += result.get("ocr_confidence", 0)
            page_count += 1
            os.remove(temp_path)
            
        return {
            "text": full_text,
            "ocr_confidence": total_conf / max(1, page_count),
            "source": "pdf_ocr"
        }
