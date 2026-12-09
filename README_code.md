# Oz64 Dice Detection — Window + HTTP Live Feed

This document explains `project_code.py` in `detection_project/`. The program
runs on the Pine64 Oz64, reads a USB camera, runs the YOLO model in `best.pt`,
and provides the annotated live feed through **both**:

- an HTTP MJPEG page you can open in your laptop browser, and
- a native OpenCV window when a display is available.

A GPIO button toggles the camera and detection on and off.

## Live feed

- **Preferred link:** [http://oz64-nico.local:8000/](http://oz64-nico.local:8000/)
- **Current IP link:** [http://10.202.96.18:8000/](http://10.202.96.18:8000/)

The `oz64-nico.local` link uses mDNS. It works while the board is reachable
under that name and the program is running. The IP link is the board's current
address on the `10.202.96.0/24` network; the address can change after a
reconnect, so the mDNS link is preferred.

Open the link while `project_code.py` is running on the board. The page has a
live image and a **Toggle camera** button. The physical GPIO button and the
window's Space key do the same thing.

---

## 1. Files and requirements

| Item | Purpose |
|---|---|
| `project_code.py` | The detection program |
| `best.pt` | YOLO weights; must be in the same folder as the script |
| Python environment | Must provide `ultralytics`, OpenCV (`cv2`), NumPy, and PyTorch |
| X display (optional) | Needed only for the native window |

Use the GUI build of OpenCV if you want the window, **not** a headless-only
build. The HTTP page works with either build, but the window does not exist in
a headless build.

### On a normal laptop (x86/ARM)

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install ultralytics opencv-python numpy
```

### On the Oz64 (Debian 13 trixie, RISC-V)

Do **not** use `pip install opencv-python`, `pip install torch`, or
`pip install numpy` on the board. PyPI does not publish RISC-V wheels for
those packages, so pip tries to build them from source and usually fails
(OpenCV and PyTorch are especially impractical on the SG2000). Debian's
`python3-*` packages provide the compiled stack instead:

```bash
sudo apt update
sudo apt install -y python3-venv python3-opencv python3-numpy python3-torch \
    python3-torchvision python3-matplotlib python3-pil python3-requests \
    python3-psutil python3-yaml python3-tqdm

cd ~/detection_project
mv .venv .venv.old 2>/dev/null || true
python3 -m venv --system-site-packages .venv
.venv/bin/pip install --no-deps ultralytics==8.4.216
```

`--system-site-packages` lets the venv see the Debian OpenCV/NumPy/PyTorch
packages. `--no-deps` stops pip from trying to replace them with source builds.
Ultralytics' `polars`, `ultralytics-thop`, `ultralytics-platform`, and
`nvidia-ml-py` dependencies are not needed for ordinary inference; their
imports are lazy/scoped in the version used here.

Verify the whole stack before running:

```bash
cd ~/detection_project
./.venv/bin/python -c "import cv2, numpy, torch, torchvision, ultralytics; print('deps OK', cv2.__version__, numpy.__version__, torch.__version__, ultralytics.__version__)"
```

If you already have a venv you want to keep, make it see the system packages:

```bash
sed -i 's/include-system-site-packages = false/include-system-site-packages = true/' .venv/pyvenv.cfg
.venv/bin/pip install --no-deps ultralytics==8.4.216
```

`MODEL_PATH` resolves `best.pt` relative to the script, so it does not matter
which directory you launch from.

---

## 2. Hardware setup

### Camera

The script opens camera index `0` (`/dev/video0`) through V4L2.

```bash
ls /dev/video*
v4l2-ctl --list-devices      # if v4l2-utils is installed
```

Change `CAMERA_INDEX` if the camera is not `video0`. Use a **USB/UVC camera**.
The `SECOND_CPU=arduino` image sets `ION_SIZE=0` and skips the ISP/vcodec
modules, so a MIPI-CSI camera is not supported by that image.

### Button

Default wiring uses **J3 pin 7 / B18** (`gpiochip1` line 18, sysfs gpio 466),
the pin used in the LED/blink examples:

```
J3 pin 7  ── button ── GND (J3 pin 9 or 14)
J3 pin 7  ── 10k resistor ── 3V3 (J3 pin 1 or 17)
```

With this wiring the pin is high when idle and low when pressed, so
`BUTTON_ACTIVE_LOW = True`.

The pull-up is required: it holds the GPIO at 3.3 V while the button is open,
and the button pulls it to 0 V when pressed. The pin floats low without it, so
a button to GND alone produces no edge. The SoC internal bias was tested with
`gpioget -b pull-up`; it still read inactive, so use the external 10 kΩ
resistor.

- Remove any LED still attached to pin 7 from the blink demos.
- If you use a 3-pin button module whose output goes **high** when pressed,
  set `BUTTON_ACTIVE_LOW = False`.
- To use J3 pin 11 / B11 instead, set `BUTTON_GPIO = 459`. First verify the pin
  is free and not owned by PWM/UART:

  ```bash
  sudo gpioinfo gpiochip1
  ```

  Pin 7 is the only pin verified as a usable GPIO in the existing board notes,
  so it is the safest default.

The GPIO interface used here is sysfs (`/sys/class/gpio`), which requires root.
Without root, the GPIO reader logs a message and the HTTP/Space toggles still
work.

---

## 3. Running the program

### Option A — HTTP only (recommended for the headless board)

The board already starts `oz64-detection.service` automatically. **Do not
start a second copy** while the service is running: port 8000 is already in
use, and the new process will report that neither HTTP nor a window is
available.

Just open:

[http://oz64-nico.local:8000/](http://oz64-nico.local:8000/)

If you need to run it manually for debugging, stop the service first:

```bash
sudo systemctl stop oz64-detection.service
cd ~/detection_project
sudo ./.venv/bin/python project_code.py
```

Starting it manually while the service is active prints:

```text
[http] port 8000 is already in use.
[http] oz64-detection.service may already be running.
```

If the board has a display session but you still want HTTP only, set
`ENABLE_WINDOW = False` in the configuration.

### Installed systemd services on this board

The board now starts the service automatically:

```bash
sudo systemctl status oz64-detection.service oz64-usb-host.service
sudo journalctl -u oz64-detection.service -f
```

`oz64-usb-host.service` unbinds the USB gadget, disables the RNDIS gadget
units at boot, and puts the OTG controller in host mode so the USB-A port can
accept the camera. `oz64-detection.service` runs the Python program as root
with an empty `DISPLAY`, so it serves HTTP only. Startup takes roughly
100 seconds on this board.

Do not start another copy manually while this service is active; the new copy
cannot bind port 8000. Stop the service first if you want to run interactively.

Manual control:

```bash
sudo systemctl restart oz64-detection.service
sudo systemctl stop oz64-detection.service
```

### Option B — window and HTTP from your laptop desktop

Use SSH X11 forwarding:

```bash
ssh -C -X debian@oz64-nico.local
cd ~/detection_project
sudo DISPLAY="$DISPLAY" XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}" HOME="$HOME" \
    ./.venv/bin/python project_code.py
```

`DISPLAY`, `XAUTHORITY`, and `HOME` are passed explicitly because `sudo`
resets them. `-C` enables SSH compression, which helps the window because
every frame crosses the network. The HTTP link is also available in this
mode.

### Option C — local desktop on the board

If the Oz64 has a monitor and a desktop/X server:

```bash
cd ~/detection_project
sudo DISPLAY=:0 XAUTHORITY=/home/debian/.Xauthority \
    ./.venv/bin/python project_code.py
```

Use the values that `echo "$DISPLAY"` and `echo "$XAUTHORITY"` print in a
terminal inside that desktop session; some display managers store the
Xauthority file under `/run/user/<uid>/...` instead of the home directory.

### Option D — test without GPIO

Run as the normal user to test the camera and HTTP page. The button reader
reports that GPIO is unavailable, but the web Toggle button and the window's
Space key still work:

```bash
cd ~/detection_project
./.venv/bin/python project_code.py
```

### Controls

| Input | Action |
|---|---|
| Physical GPIO button | Toggle camera/detection on or off |
| Web **Toggle camera** button | Same toggle from the browser |
| `Space` in the window | Same toggle without GPIO |
| `q` or `Esc` in the window | Quit the whole program |
| Window close button | Quit the whole program |
| `Ctrl+C` in the terminal | Quit the whole program |

The feed starts **off** unless `START_ON = True`. If no X display is found,
the program automatically continues in HTTP-only mode instead of exiting.

---

## 4. Architecture

The program uses four background worker threads and an optional GUI loop in
the main thread:

```
                    +-----------------------------+
                    | main thread                 |
                    | gui_loop() or wait_for_stop |
                    +--------------+--------------+
                                   |
             reads state["display"] under state_lock
                                   |
   +---------------+  +------------+------------+  +-----------------+
   | button_loop() |  | camera_loop()           |  | inference_loop()|
   | GPIO polling  |  | capture, draw, encode   |  | YOLO on newest  |
   |               |  | display + jpeg          |  | raw frame       |
   +-------+-------+  +------------+------------+  +--------+--------+
           |                       |                        |
           |                       |                  boxes -> state
           |                       |                        |
           |               +-------+--------+               |
           +-------------->| state (lock)   |<--------------+
                           | frame          |
                           | detections     |
                           | display        |
                           | jpeg           |
                           +-------+--------+
                                   |
                        +----------+---------+
                        | HTTP server thread |
                        | /, /stream, /toggle|
                        +--------------------+
```

- `enabled` is the on/off switch shared by all threads.
- `stop_event` tells every thread and the HTTP stream to exit.
- `state_lock` protects `state["frame"]`, `state["detections"]`,
  `state["display"]`, and `state["jpeg"]`.

Why the threads exist:

- **Button thread** keeps the button responsive while YOLO is busy.
- **Camera thread** keeps the window and HTTP stream updating at a steady
  rate even when inference is slow.
- **Inference thread** isolates the slow model; boxes refresh at whatever
  rate the SG2000 can manage.
- **HTTP thread** serves the browser independently of the GUI.
- **Main thread** runs OpenCV GUI functions when a window is available,
  otherwise it waits for Ctrl+C while HTTP continues.

---

## 5. Code walkthrough

### 5.1 Imports

- `threading` — worker threads, events, and the lock.
- `time` — sleeps, debounce timing, and startup timing.
- `http.server` — `BaseHTTPRequestHandler` and `ThreadingHTTPServer` for the
  MJPEG page.
- `pathlib.Path` — locating `best.pt` and sysfs GPIO files.
- `cv2` — capture, drawing, JPEG encoding, window, and keyboard.
- `numpy` — the placeholder image.
- `ultralytics.YOLO` — model loading and inference.

`cv2.setNumThreads(1)` limits OpenCV's internal thread pool so it does not
compete with inference on the board's small CPU.

### 5.2 Configuration constants

| Constant | Meaning |
|---|---|
| `MODEL_PATH` | `best.pt` next to this script |
| `CAMERA_INDEX` | V4L2 camera number (`0` = `/dev/video0`) |
| `FRAME_WIDTH`, `FRAME_HEIGHT` | Requested capture size (640×480) |
| `TARGET_FPS` | Camera, HTTP stream, and window update cap (15) |
| `JPEG_QUALITY` | JPEG quality for the HTTP stream (80) |
| `WINDOW_NAME` | Native window title |
| `ENABLE_WINDOW` | Set `False` to force HTTP-only |
| `IMGSZ` | YOLO input size (320; smaller is faster) |
| `CONF` | Minimum detection confidence |
| `IOU` | Non-max-suppression overlap threshold |
| `MAX_DET` | Maximum boxes per frame |
| `DETECT_INTERVAL` | Pause after each inference to yield CPU |
| `BUTTON_GPIO` | Sysfs GPIO number (466 = bank B line 18) |
| `BUTTON_ACTIVE_LOW` | `True` if pressing connects the pin to GND |
| `DEBOUNCE_SECONDS` | Ignore repeated contact for this long |
| `START_ON` | Start with the feed on instead of waiting for a press |
| `HTTP_HOST`, `HTTP_PORT` | Bind address and port for the page (`0.0.0.0:8000`) |

### 5.3 Shared state

```python
stop_event = threading.Event()
enabled = threading.Event()
state_lock = threading.Lock()
state = {"frame": None, "detections": [], "display": None, "jpeg": b""}
```

- `stop_event` — set on quit; every loop checks it.
- `enabled` — set when the feed should be on.
- `state["frame"]` — latest raw camera frame for inference.
- `state["detections"]` — latest boxes for the camera thread to draw.
- `state["display"]` — latest annotated BGR image for the window.
- `state["jpeg"]` — latest encoded JPEG for the HTTP stream.

### 5.4 `make_placeholder(text)`

Creates a black 640×480 BGR image with white status text. Used for "Camera
OFF", "Starting camera...", "Camera not available", and "Camera read failed".
It does not touch the GUI, so worker threads can call it safely.

### 5.5 `encode_jpeg(img)` and `set_display(img)`

`encode_jpeg` converts a BGR image to JPEG bytes using `JPEG_QUALITY`.
`set_display` encodes the image once and atomically stores both the BGR image
(for the window) and the JPEG bytes (for HTTP) under `state_lock`. Encoding
once per frame serves every browser client without re-encoding per request.

`get_jpeg()` returns a copy of the latest bytes under the lock for the stream
handler.

### 5.6 `toggle()`

The central switch, safe to call from the GPIO thread, the web handler, or the
GUI thread:

- **On → off:** clear `enabled`, clear the raw frame and detections, set the
  "Camera OFF" placeholder.
- **Off → on:** set `enabled`, set the "Starting camera..." placeholder.

Both the window and the HTTP page see the new placeholder immediately.

### 5.7 `setup_button()` and `button_loop()`

`setup_button()` builds `/sys/class/gpio/gpio466`, exports it if necessary,
waits for the directory, writes `in` to `direction`, and returns the `value`
path. Exporting/configuring sysfs GPIO requires root.

`button_loop()`:

- If setup fails, logs the reason and returns; HTTP and Space still work.
- Polls the value every 20 ms.
- Converts the raw value to `pressed` using `BUTTON_ACTIVE_LOW`.
- Detects the transition from not-pressed to pressed.
- Ignores transitions within `DEBOUNCE_SECONDS` of the last one.
- Calls `toggle()` on an accepted press.
- Updates `was_pressed`, so holding the button does not repeat.

### 5.8 `open_camera()` and `camera_loop()`

`open_camera()` tries V4L2 first, then the default backend, then requests the
configured size and `BUFFERSIZE = 1` (keep only the newest frame).

`camera_loop()`:

1. If `enabled` is off, release the camera and sleep. Releasing frees
   `/dev/video0` for the next start.
2. If on and no camera is open, open it; on failure show "Camera not
   available" and retry.
3. Read a frame; on failure release and show "Camera read failed".
4. If the feed was switched off during the read, skip the frame.
5. Under the lock, copy the latest detections and store a raw frame copy for
   inference.
6. Draw each cached box: clamp coordinates, green rectangle, green label with
   confidence.
7. Call `set_display(frame)`, which updates the window image and the JPEG.
8. Sleep `1 / TARGET_FPS`.

Boxes come from the last completed inference, so the video stays smooth while
the boxes update more slowly.

### 5.9 `inference_loop(model)`

1. If `enabled` is off, sleep.
2. Copy the newest raw frame under the lock.
3. Wait briefly if no frame is available.
4. Run `model.predict(...)` with the configured image size and thresholds.
5. Convert each Ultralytics box to `(x1, y1, x2, y2, label, confidence)`.
6. Store the list in `state["detections"]` only if still enabled.
7. Sleep `DETECT_INTERVAL` to give other threads CPU.

This is the slow part on the SG2000 and is deliberately decoupled from the
camera and HTTP loops.

### 5.10 HTTP page

`PAGE` is the HTML with the live image, a Toggle form, and a short message.

`Handler` implements:

- **`GET /`** — returns the HTML page.
- **`GET /toggle`** — calls the same `toggle()` as the button, then redirects
  back to `/` with a 303.
- **`GET /stream`** — returns `Content-Type:
  multipart/x-mixed-replace; boundary=frame` and repeatedly writes:
  `--frame`, `Content-Type: image/jpeg`, `Content-Length`, then the JPEG.
  Browsers replace the image on each part. Broken pipes from closing a tab
  are ignored.
- Any other path returns 404.

`log_message` is overridden to keep the terminal quiet.

`Server` is a `ThreadingHTTPServer` with daemon request threads and
`allow_reuse_address`, so multiple browsers can connect and restarts do not
fail with "address already in use".

`start_http()` creates the server, runs `serve_forever()` in a daemon thread,
prints the link, and returns the server object. If the port is busy, `main`
catches the `OSError` and continues without HTTP.

### 5.11 `gui_loop()`

Runs in the main thread when a window is available:

1. Reads `state["display"]` under the lock; falls back to the off placeholder.
2. `cv2.imshow()` updates the window.
3. `cv2.waitKey(30)` processes GUI events and reads keys (~33 Hz).
4. `Space` calls `toggle()`; `q`/`Esc` set `stop_event` and exit.
5. `cv2.getWindowProperty(..., WND_PROP_VISIBLE)` detects the title-bar close
   button.
6. `cv2.destroyAllWindows()` on exit.

`waitKey` is in the main thread for reliable GUI behavior.

### 5.12 `main()`

1. Exits if `best.pt` is missing.
2. Loads the YOLO model.
3. Sets the initial placeholder and, if `START_ON`, turns the feed on.
4. Starts the button, camera, and inference threads.
5. Starts the HTTP server (`start_http`), catching a busy port.
6. Creates the window only if `ENABLE_WINDOW` is true. If no display exists,
   logs that it is continuing HTTP-only.
7. If neither a window nor HTTP is available, exits.
8. Runs `gui_loop()` if there is a window; otherwise waits for `stop_event`.
9. If the window fails mid-run but HTTP is up, continues HTTP-only.
10. On quit, sets `stop_event`, shuts down the HTTP server, destroys the
    window, and exits.

The worker threads are daemons, so they do not keep the process alive after
the main thread ends.

---

## 6. What happens on a toggle

1. The GPIO thread sees a press, the browser hits `/toggle`, or the window
   sees `Space`.
2. `toggle()` flips `enabled`.
3. **Turning on:** the camera thread opens `/dev/video0`; the inference thread
   consumes raw frames; `set_display` updates both the window and JPEG.
4. **Turning off:** the camera is released; inference goes idle; the
   "Camera OFF" placeholder is shown in both views.
5. A second press repeats the cycle.

---

## 7. Performance notes

- `JPEG_QUALITY = 80` and `TARGET_FPS = 15` control the HTTP stream cost.
  Lowering either reduces CPU and bandwidth.
- `set_display` encodes one JPEG per captured frame, not one per browser
  client, so multiple viewers are cheap.
- `IMGSZ = 320` is the biggest inference speed lever; `640` is much slower on
  the SG2000.
- `DETECT_INTERVAL = 0.10` yields after each inference. Set it to `0` for
  back-to-back inference or higher to give more CPU to the camera/HTTP loops.
- HTTP is the better choice for the headless board. SSH X11 sends full frames
  over the network, so lower `TARGET_FPS` and frame size if the window is
  sluggish.
- The window and HTTP can run at the same time; closing the window stops the
  whole program. For a persistent HTTP feed, use `ENABLE_WINDOW = False` or
  run without a display.

### Measured on this Oz64

Hardware: 1 CPU core, 488 MB RAM, 1 GB swapfile, Debian 13 (trixie) RISC-V.

| Task | Time |
|---|---:|
| Model load | ~2.7 s |
| First 320 px inference after startup (warm-up) | ~40 s |
| Steady 320 px inference (the code's `IMGSZ`) | ~7.7 s |
| 192 px inference | ~3.5 s |
| 640 px inference | ~29.6 s |
| Cold process start to HTTP listening | ~45–60 s |

The camera feed and JPEG stream can run at `TARGET_FPS`, but the boxes update
only once per inference. At 320 px that is roughly every 8 s; at 192 px it is
roughly every 3.5 s with less accuracy. The model classes are
`d4, d6, d8, d10, d12, d20`.

### No camera detected on this board

USB host mode is now enabled and the RNDIS gadget units are disabled. The
controller reports `host` and sees a **full-speed USB device**, but the camera
still does not enumerate as `/dev/video0`. This points to the camera/cable/
power path rather than the software:

- Confirm the camera is in the **USB-A host port**, not a Type-C/power-only
  port.
- Try a known-good USB data cable and a powered USB hub.
- Test the camera on a laptop to confirm it works.
- Try a USB 2.0 UVC camera; some USB 1.1/full-speed cameras fail to enumerate
  on this host controller.

A MIPI-CSI camera will not work with the `SECOND_CPU=arduino` image because
that build disables the ISP.

---

## 8. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| The link does not load | Program not running, wrong board address, or port 8000 blocked. Check `getent hosts oz64-nico.local` and try the current IP link. |
| `Connection refused` on port 8000 | The HTTP server failed to start; check the terminal for `[http] unavailable` (port in use). |
| `neither a window nor HTTP is available; exiting` | A second copy is running and port 8000 is already owned by `oz64-detection.service` (and no `DISPLAY` is set). Use the existing link, or stop the service before running manually. |
| `ModuleNotFoundError: No module named 'cv2'` | Wrong interpreter or OpenCV is missing. Run with `./.venv/bin/python`, install `python3-opencv`, and make the venv see system packages (section 1). Do not run `pip install opencv-python` on the board. |
| `No module named 'torch'`, `'numpy'`, or `'ultralytics'` | Same environment problem; install the Debian `python3-*` packages and `ultralytics --no-deps` as shown in section 1. |
| Page loads but image is black/text | Feed is off (press button/web Toggle), camera unavailable, or model still loading. |
| `No window display` message | Expected on the headless board; HTTP continues. Use the browser link, or `ssh -X` for a window. |
| `[main] DISPLAY is not set` | The code skips the window to avoid a Qt abort and serves HTTP only. Set `DISPLAY`/`XAUTHORITY` or use `ENABLE_WINDOW = False`. |
| `cv2.error: The function is not implemented` | `opencv-python-headless` is installed; replace it with `opencv-python` for the window. |
| Window fails only with `sudo` | Pass `DISPLAY`/`XAUTHORITY`/`HOME` as shown in Option B. |
| `[button] GPIO unavailable: Permission denied` | Run with `sudo`, or use the web Toggle/Space. |
| `gpio 466 did not appear after export` | Pin already exported/claimed, sysfs GPIO disabled, or a blink/demo process is using it. Check `gpioinfo gpiochip1` and `ls /sys/class/gpio`. |
| Button toggles twice or not at all | Check wiring/polarity; flip `BUTTON_ACTIVE_LOW`; increase `DEBOUNCE_SECONDS`. |
| `Camera not available` | Wrong `CAMERA_INDEX`, camera not enumerated, or a MIPI camera on the arduino image (ISP disabled). Use a USB/UVC camera. |
| No `/dev/video*` and `lsusb` shows only the root hub | No USB camera is connected. Plug in a USB UVC camera; the running service retries every second. |
| `Camera read failed` | Camera disconnected or unsupported format; check `v4l2-ctl --list-devices`. |
| `model not found` | Put `best.pt` next to `project_code.py`, or update `MODEL_PATH`. |
| Very low frame rate | Lower `IMGSZ`, `TARGET_FPS`, or resolution; prefer HTTP over SSH X11. |

---

## 9. Relationship to the earlier versions

This version combines the two previous approaches:

- The HTTP server and MJPEG page from the first version are back, so the feed
  works on a headless board.
- The native OpenCV window from the second version is still available when a
  display exists.
- If no display is found, the program automatically continues with HTTP only
  instead of exiting.
- The GPIO button, debounce, camera release, and separate inference thread
  are unchanged.

Use `ENABLE_WINDOW = False` if you want HTTP-only even on a machine with a
display.