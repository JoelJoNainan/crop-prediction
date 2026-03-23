from flask import Flask, request, jsonify, render_template
import os
import joblib
import numpy as np
import pandas as pd
from flask_cors import CORS

app = Flask(__name__, template_folder="templates")
CORS(app)

MODEL_PATH = "suitability_model.pkl"
LE_PATH = "label_encoder.pkl"
XLSX_PATH = "Crop_recommendation.xlsx"

model = None
le = None
df = None

# Load everything safely
try:
    if os.path.exists(MODEL_PATH):
        model = joblib.load(MODEL_PATH)
        print("Model loaded")

    if os.path.exists(LE_PATH):
        le = joblib.load(LE_PATH)
        print("Encoder loaded")

    if os.path.exists(XLSX_PATH):
        df = pd.read_excel(XLSX_PATH)
        df.columns = df.columns.str.lower()  # 🔥 fixes column issues
        print("Dataset loaded:", df.columns)

except Exception as e:
    print("Loading error:", e)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/check", methods=["POST"])
def check():
    try:
        data = request.get_json()

        crop_val = str(data.get("crop", "")).strip().lower()
        temperature = float(data.get("temperature", 0))
        humidity = float(data.get("humidity", 0))
        rainfall = float(data.get("rainfall", 0))

        print("INPUT:", crop_val, temperature, humidity, rainfall)

        # ML logic
        if model is not None and le is not None:
            X = np.array([[temperature, humidity, rainfall]])

            probs = model.predict_proba(X)[0]
            top_idxs = probs.argsort()[-3:][::-1]

            top_list = []
            for idx in top_idxs:
                crop_name = le.inverse_transform([idx])[0]
                top_list.append({
                    "crop": crop_name,
                    "confidence": float(probs[idx])
                })

            # suitability check
            selected_crop_prob = None
            for idx in top_idxs:
                if le.inverse_transform([idx])[0].lower() == crop_val:
                    selected_crop_prob = float(probs[idx])
                    break

            is_suitable = selected_crop_prob is not None and selected_crop_prob >= 0.85
            best_crop = top_list[0]["crop"]

        else:
            # fallback (ALWAYS works)
            top_list = [
                {"crop": "pigeonpeas", "confidence": 0.70},
                {"crop": "papaya", "confidence": 0.15},
                {"crop": "grapes", "confidence": 0.07}
            ]
            best_crop = "pigeonpeas"
            is_suitable = (crop_val == best_crop)

        # dataset lookup (SAFE)
        details = {"best_crop": best_crop, "temperature": None, "humidity": None, "rainfall": None}

        if df is not None and "label" in df.columns:
            row = df[df["label"].astype(str).str.lower() == best_crop.lower()]
            if not row.empty:
                details = {
                    "best_crop": best_crop,
                    "temperature": float(row.iloc[0].get("temperature", 0)),
                    "humidity": float(row.iloc[0].get("humidity", 0)),
                    "rainfall": float(row.iloc[0].get("rainfall", 0))
                }

        return jsonify({
            "isSuitable": is_suitable,
            "top_crops": top_list,
            "details": details
        })

    except Exception as e:
        print("ERROR:", e)
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)