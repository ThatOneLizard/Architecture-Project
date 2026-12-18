#!/usr/bin/env python3
import errno
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

MODEL_PATH = Path(__file__).resolve().with_name("best.pt")

CAMERA_INDEX = 0
FRAME_WIDTH = 320
FRAME_HEIGHT = 240
TARGET_FPS = 10
JPEG_QUALITY = 70

WINDOW_NAME = "Oz64 Dice Detection"
ENABLE_WINDOW = True

IMGSZ = 320
CONF = 0.35
IOU = 0.45
MAX_DET = 20
DETECT_INTERVAL = 0.10

BUTTON_GPIO = 466
BUTTON_ACTIVE_LOW = True
DEBOUNCE_SECONDS = 0.25
START_ON = True

HTTP_HOST = "0.0.0.0"
HTTP_PORT = 8000

stop_event = threading.Event()
enabled = threading.Event()
state_lock = threading.Lock()
state = {
    "frame": None,
    "detections": [],
    "display": None,
    "jpeg": b"",
    "viewers": 0,
}

cv2.setNumThreads(1)


def make_placeholder(text):
    img = np.zeros((FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8)
    cv2.putText(
        img,
        text,
        (24, FRAME_HEIGHT // 2),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2,
        cv2.LINE_AA,
    )
    return img


def encode_jpeg(img):
    ok, buf = cv2.imencode(
        ".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY]
    )
    return buf.tobytes() if ok else b""


def publish_jpeg(img):
    """Encode for the HTTP stream only while at least one viewer is connected."""
    jpeg = encode_jpeg(img)
    with state_lock:
        if state["viewers"]:
            state["jpeg"] = jpeg


def set_display(img):
    with state_lock:
        state["display"] = img
        viewers = state["viewers"]

    if viewers:
        publish_jpeg(img)


def refresh_jpeg():
    """Encode the current display once, e.g. when a stream client connects."""
    with state_lock:
        img = state["display"]

    if img is not None:
        publish_jpeg(img)


def get_jpeg():
    with state_lock:
        return state["jpeg"]


def toggle():
    if enabled.is_set():
        enabled.clear()
        with state_lock:
            state["frame"] = None
            state["detections"] = []
        set_display(make_placeholder("Camera OFF - press button"))
        print("[toggle] OFF", flush=True)
    else:
        enabled.set()
        set_display(make_placeholder("Starting camera..."))
        print("[toggle] ON", flush=True)


def setup_button():
    base = Path("/sys/class/gpio")
    path = base / f"gpio{BUTTON_GPIO}"

    if not path.is_dir():
        (base / "export").write_text(str(BUTTON_GPIO))
        for _ in range(100):
            if path.is_dir():
                break
            time.sleep(0.01)
        else:
            raise RuntimeError(f"gpio {BUTTON_GPIO} did not appear after export")

    (path / "direction").write_text("in")
    return path / "value"


def button_loop():
    try:
        value_path = setup_button()
    except Exception as exc:
        print(f"[button] GPIO unavailable: {exc}", flush=True)
        print("[button] Use Space or the web Toggle button.", flush=True)
        return

    pressed_value = "0" if BUTTON_ACTIVE_LOW else "1"

    with open(value_path) as value_file:
        value_file.seek(0)
        was_pressed = value_file.read(1).strip() == pressed_value
        last_press = time.monotonic() if was_pressed else 0.0
        while not stop_event.is_set():
            value_file.seek(0)
            pressed = value_file.read(1).strip() == pressed_value
            now = time.monotonic()
            if pressed and not was_pressed and now - last_press >= DEBOUNCE_SECONDS:
                last_press = now
                toggle()
            was_pressed = pressed
            time.sleep(0.02)


def open_camera():
    cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_V4L2)
    if not cap.isOpened():
        cap.release()
        cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        cap.release()
        return None

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def camera_loop():
    cap = None
    frame_interval = 1.0 / TARGET_FPS

    while not stop_event.is_set():
        if not enabled.is_set():
            if cap is not None:
                cap.release()
                cap = None
            time.sleep(0.10)
            continue

        if cap is None:
            cap = open_camera()
            if cap is None:
                set_display(make_placeholder("Camera not available"))
                time.sleep(1.0)
                continue

        ok, frame = cap.read()
        if not ok:
            cap.release()
            cap = None
            set_display(make_placeholder("Camera read failed"))
            time.sleep(0.50)
            continue

        if not enabled.is_set():
            continue

        with state_lock:
            detections = list(state["detections"])
            state["frame"] = frame.copy()

        for x1, y1, x2, y2, label, conf in detections:
            x1 = max(0, min(int(x1), frame.shape[1] - 1))
            y1 = max(0, min(int(y1), frame.shape[0] - 1))
            x2 = max(0, min(int(x2), frame.shape[1] - 1))
            y2 = max(0, min(int(y2), frame.shape[0] - 1))
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(
                frame,
                f"{label} {conf:.2f}",
                (x1 + 2, max(12, y1 - 4)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 0),
                1,
                cv2.LINE_AA,
            )

        set_display(frame)
        time.sleep(frame_interval)


def inference_loop(model):
    names = model.names

    while not stop_event.is_set():
        if not enabled.is_set():
            time.sleep(0.10)
            continue

        with state_lock:
            frame = state["frame"]
            frame = None if frame is None else frame.copy()

        if frame is None:
            time.sleep(0.05)
            continue

        try:
            started = time.monotonic()
            results = model.predict(
                frame,
                imgsz=IMGSZ,
                conf=CONF,
                iou=IOU,
                max_det=MAX_DET,
                verbose=False,
            )
            elapsed = time.monotonic() - started
        except Exception as exc:
            print(f"[infer] {exc}", flush=True)
            time.sleep(0.50)
            continue

        detections = []
        if results and results[0].boxes is not None:
            for box in results[0].boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                cls = int(box.cls[0])
                confidence = float(box.conf[0])
                if isinstance(names, dict):
                    label = names.get(cls, str(cls))
                else:
                    label = names[cls]
                detections.append((x1, y1, x2, y2, label, confidence))

        with state_lock:
            state["detections"] = detections if enabled.is_set() else []

        print(f"[infer] {elapsed:.2f}s boxes={len(detections)}", flush=True)

        if DETECT_INTERVAL:
            time.sleep(DETECT_INTERVAL)


PAGE = b"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Oz64 Dice Detection</title>
<style>
  body { background:#111; color:#eee; font-family:sans-serif; text-align:center; }
  img { max-width:95vw; border:1px solid #444; }
  button { font-size:1.1em; padding:.6em 1.2em; margin:1em; cursor:pointer; }
</style>
</head>
<body>
  <h1>Oz64 Dice Detection</h1>
  <img src="/stream" alt="live feed">
  <form action="/toggle" method="get">
    <button type="submit">Toggle camera</button>
  </form>
  <p>Press the physical button on the board, or use the web button.</p>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(PAGE)))
            self.end_headers()
            self.wfile.write(PAGE)
            return

        if path in ("/toggle", "/toggle/"):
            toggle()
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return

        if path == "/stream":
            with state_lock:
                state["viewers"] += 1
            try:
                self.send_response(200)
                self.send_header(
                    "Content-Type", "multipart/x-mixed-replace; boundary=frame"
                )
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                refresh_jpeg()
                while not stop_event.is_set():
                    data = get_jpeg()
                    if data:
                        self.wfile.write(b"--frame\r\n")
                        self.wfile.write(b"Content-Type: image/jpeg\r\n")
                        self.wfile.write(
                            b"Content-Length: " + str(len(data)).encode() + b"\r\n\r\n"
                        )
                        self.wfile.write(data)
                        self.wfile.write(b"\r\n")
                    time.sleep(1.0 / TARGET_FPS)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            finally:
                with state_lock:
                    state["viewers"] -= 1
            return

        self.send_error(404)

    def log_message(self, fmt, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_http():
    server = Server((HTTP_HOST, HTTP_PORT), Handler)
    threading.Thread(target=server.serve_forever, name="http", daemon=True).start()
    print(f"[http] http://oz64-nico.local:{HTTP_PORT}/", flush=True)
    return server


def gui_loop():
    while not stop_event.is_set():
        with state_lock:
            frame = state["display"]

        if frame is None:
            frame = make_placeholder("Camera OFF - press button")

        cv2.imshow(WINDOW_NAME, frame)
        key = cv2.waitKey(30) & 0xFF

        if key in (27, ord("q")):
            stop_event.set()
            break

        if key == ord(" "):
            toggle()

        try:
            if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                stop_event.set()
                break
        except cv2.error:
            stop_event.set()
            break

    cv2.destroyAllWindows()


def wait_for_stop():
    while not stop_event.is_set():
        time.sleep(0.5)


def main():
    if not MODEL_PATH.is_file():
        raise SystemExit(f"model not found: {MODEL_PATH}")

    print(f"[main] loading {MODEL_PATH}", flush=True)
    model = YOLO(str(MODEL_PATH))

    set_display(make_placeholder("Camera OFF - press button"))
    if START_ON:
        enabled.set()
        set_display(make_placeholder("Starting camera..."))

    threading.Thread(target=button_loop, name="button", daemon=True).start()
    threading.Thread(target=camera_loop, name="camera", daemon=True).start()
    threading.Thread(
        target=inference_loop, args=(model,), name="inference", daemon=True
    ).start()

    server = None
    try:
        server = start_http()
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            print("[http] port 8000 is already in use.", flush=True)
            print("[http] oz64-detection.service may already be running.", flush=True)
            print("[http] Use http://oz64-nico.local:8000/ or stop the service first.", flush=True)
        else:
            print(f"[http] unavailable: {exc}", flush=True)

    window_ok = False
    if ENABLE_WINDOW and os.environ.get("DISPLAY"):
        try:
            cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
            window_ok = True
        except cv2.error as exc:
            print(f"[main] no window display: {exc}", flush=True)
            print("[main] serving HTTP only; Ctrl+C to stop.", flush=True)
    elif ENABLE_WINDOW:
        print("[main] DISPLAY is not set; serving HTTP only.", flush=True)

    if not window_ok and server is None:
        print("[main] neither a window nor HTTP is available; exiting.", flush=True)
        stop_event.set()
        return

    try:
        if window_ok:
            gui_loop()
        else:
            wait_for_stop()
    except KeyboardInterrupt:
        print("\n[main] stopping", flush=True)
    except cv2.error as exc:
        print(f"[main] window error: {exc}", flush=True)
        if server is not None:
            print("[main] continuing with HTTP only; Ctrl+C to stop.", flush=True)
            try:
                wait_for_stop()
            except KeyboardInterrupt:
                print("\n[main] stopping", flush=True)
    finally:
        stop_event.set()
        if server is not None:
            server.shutdown()
            server.server_close()
        if window_ok:
            try:
                cv2.destroyAllWindows()
            except cv2.error:
                pass
        time.sleep(0.2)


if __name__ == "__main__":
    main()