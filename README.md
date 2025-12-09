# Phone as Second Screen (High Performance)

Turn your Android or iOS device into a high-performance **Wired Extended Monitor** and **Wireless Speaker** for your Windows PC. 

This project uses **USB Tethering** to achieve near-zero latency video (60FPS+) and synchronized audio, making it suitable for watching videos, gaming, or productivity.

## ✨ Features
*   **Extended Desktop:** Uses a Virtual Display Driver to create a genuine second monitor in Windows (not just mirroring).
*   **Low Latency Video:** MJPEG streaming optimized for local USB networks (1080p @ 60FPS).
*   **System Audio Streaming:** Captures PC audio (WASAPI Loopback) and streams it to the phone via Web Audio API (Raw PCM) for minimal delay.
*   **Touch Input:** Maps phone touch events to the PC cursor on the extended display.
*   **Auto-Recovery:** Automatically detects resolution changes or crashes and re-initializes the stream without restarting the app.

## 🛠️ Requirements

### Hardware
*   **PC:** Windows 10 or 11.
*   **Phone:** Android & iPhone NOOB.
*   **Cable:** USB Data Cable.

### Software
*   **Python:** Version 3.12 or newer.
*   **Virtual Display Driver:** `usbmmidd_v2` (Required to create the virtual monitor).

## 🚀 Installation Guide

### 1. Install the Virtual Display Driver
1.  Download `usbmmidd_v2` (Search for it or check [Virtual Display Driver](https://www.amyuni.com/downloads/usbmmidd_v2.zip)).
2.  Extract the zip file.
3.  Open Command Prompt as **Administrator** inside the extracted folder.
4.  Run: `deviceinstaller64.exe enable_idd 1`
    *   *Result:* A new "Wired Display" should appear in your Windows Display Settings. Set it to **"Extend these displays"**.

### 2. Install Project Dependencies
1.  Clone or download this project folder.
2.  Open a terminal in the project directory.
3.  Install the required Python libraries:
    ```bash
    pip install -r requirements.txt
    ```

## 🎮 How to Run

1.  **Connect via USB:**
    *   Plug your phone into the PC.
    *   **Enable USB Tethering** in your phone settings (Network & Internet > Hotspot & Tethering).

2.  **Start the Server:**
    ```bash
    python main.py
    ```

3.  **Connect the Phone:**
    *   The script will print a list of IP addresses. Look for the one related to the USB network (usually distinct from your `192.168.1.x` Wi-Fi).
    *   Open Chrome or Safari on your phone.
    *   Type the URL: `http://<YOUR_USB_IP>:5000`

4.  **Enable Audio:**
    *   Tap the **"🔇 Enable Audio"** button on the phone screen to start the sound stream.

## ⚙️ Configuration
You can fine-tune the performance by editing variables at the top of `main.py` and `templates/index.html`.

### `main.py`
*   **`TARGET_FPS`**: Max framerate (Default: `60`).
*   **`JPEG_QUALITY`**: Video compression (1-100). Default `90` is high quality.
*   **`SCALE`**: Resolution scale. `1.0` is native 1080p. Set to `0.75` if you experience lag.

### `templates/index.html` (Lip Sync Tuning)
*   **`LATENCY_BUFFER`**: Controls the audio buffer in seconds.
    *   Default: `0.25` (250ms) - Stable.
    *   Lower it (e.g., `0.15`) for tighter lip sync.
    *   Increase it (e.g., `0.35`) if you hear crackling/glitches.

## ❓ Troubleshooting
*   **"Audio blocked by browser":** You must manually tap the "Enable Audio" button. Browsers do not allow auto-playing audio.
*   **Audio Crackling:** Your USB connection might be congested, or the `LATENCY_BUFFER` in `index.html` is too low. Try increasing it.
*   **Black Screen on Phone:** The `dxcam` library might have failed to initialize. Check the console output. If you changed resolution, give it 5 seconds to auto-recover.
*   **Mouse Clicking Wrong Spot:** Ensure your Windows Display Settings are aligned correctly. The script tries to map coordinates automatically, but weird layouts (monitor 2 above monitor 1) can sometimes confuse the mapping logic.

## 📜 License
Open Source. Feel free to modify!
