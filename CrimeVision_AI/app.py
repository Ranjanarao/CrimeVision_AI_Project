import os
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from werkzeug.utils import secure_filename
from ultralytics import YOLO
import cv2

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED = {"png", "jpg", "jpeg", "webp"}

app = Flask(__name__)
app.secret_key = "crimevision-simple"
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

model = None

def get_model():
    global model
    if model is None:
        model = YOLO("yolo11n.pt")
    return model

@app.route("/")
def index():
    return render_template("index.html", records=[], total=0)

@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("evidence")

    if not file or not file.filename:
        flash("Please select a photo.")
        return redirect(url_for("index"))

    original = secure_filename(file.filename)
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""

    if ext not in ALLOWED:
        flash("Please upload JPG, PNG or WEBP.")
        return redirect(url_for("index"))

    path = UPLOAD_DIR / original
    file.save(path)

    try:
        detector = get_model()

        results = detector.predict(
            source=str(path),
            classes=[0, 16],
            imgsz=416,
            verbose=False
        )

        result = results[0]
        detections = []

        if result.boxes is not None:
            for box in result.boxes:
                class_id = int(box.cls[0])
                confidence = float(box.conf[0])

                detections.append({
                    "name": result.names[class_id],
                    "confidence": round(confidence * 100, 2)
                })

        output_name = path.stem + "_detected.jpg"
        output_path = UPLOAD_DIR / output_name

        annotated = result.plot()
        cv2.imwrite(str(output_path), annotated)

        record = {
            "filename": original,
            "stored_name": original,
            "analysis": {
                "type": "Image",
                "details": "Human and Dog Detection",
                "detections": detections,
                "annotated_image": output_name
            }
        }

        flash("Photo analyzed successfully!")

    except Exception as exc:
        flash(f"Analysis failed: {str(exc)[:150]}")

    return redirect(url_for("index"))

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)

@app.route("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
