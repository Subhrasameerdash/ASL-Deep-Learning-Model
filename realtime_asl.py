import serial
import numpy as np
import joblib
from tensorflow.keras.models import load_model
import pyttsx3
import threading
import time

# ---------------- Load ML Model ----------------
model = load_model("asl_model_best.h5")
scaler = joblib.load("scaler.pkl")
label_encoder = joblib.load("label_encoder.pkl")

# ---------------- Serial Setup ----------------
SERIAL_PORT = "COM9"  # ESP32 COM port
BAUD_RATE = 115200
ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)

# ---------------- Text-to-Speech Setup ----------------
engine = pyttsx3.init()
engine.setProperty("rate", 150)

# Thread-safe TTS
def speak(text):
    engine.say(text)
    engine.runAndWait()

# ---------------- Cooldown to prevent repeated TTS ----------------
last_spoken = None
cooldown = 1.0  # seconds
last_time = 0

# ---------------- Process incoming serial data ----------------
def process_line(line):
    try:
        parts = line.decode("utf-8").strip().split(",")
        if len(parts) != 23:  # timestamp,user_id,5 flex, 4 quat, 3 gyro, 3 acc, 3 acc_body, 3 acc_world
            return None
        values = list(map(float, parts[2:]))  # skip timestamp and user_id
        return np.array(values).reshape(1, -1)
    except Exception:
        return None

print("[INFO] Listening to ESP32...")

while True:
    try:
        if ser.in_waiting > 0:
            line = ser.readline()
            features = process_line(line)
            if features is None:
                continue

            # Scale features
            features_scaled = scaler.transform(features)

            # Predict
            prediction = model.predict(features_scaled, verbose=0)
            label_idx = np.argmax(prediction)
            sign = label_encoder.inverse_transform([label_idx])[0]

            # Print continuously
            print(f"Detected Sign: {sign}")

            # Speak only if different or cooldown passed
            current_time = time.time()
            if sign != last_spoken or (current_time - last_time) > cooldown:
                threading.Thread(target=speak, args=(sign,), daemon=True).start()
                last_spoken = sign
                last_time = current_time

    except KeyboardInterrupt:
        print("\n[INFO] Exiting...")
        break
    except Exception as e:
        print(f"[ERROR] {e}")
