import time
import threading
import io
import socket
# import netifaces # Removed to avoid C++ Build Tools dependency
from flask import Flask, render_template, Response, request
from flask_socketio import SocketIO
import dxcam
from pynput.mouse import Button, Controller
from PIL import Image
import ctypes
import soundcard as sc
import soundfile as sf
import numpy as np

# Configuration
# ----------------
# Target FPS (approximate cap)
TARGET_FPS = 100
# JPEG Quality (High for USB)
JPEG_QUALITY = 90
# Scale factor (1.0 = Full HD for USB). 
SCALE = 1.0
# Audio Config
SAMPLE_RATE = 48000
BLOCK_SIZE = 2048

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins='*', async_mode='threading')
mouse = Controller()

# Global state
current_frame = None
lock = threading.Lock()

# --- Monitor Detection & Selection ---
class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long)
    ]

def get_monitors_info():
    """
    Uses ctypes to get information about all monitors (position, resolution).
    Returns a list of dictionaries: [{'x': 0, 'y': 0, 'w': 1920, 'h': 1080}, ...] 
    """
    user32 = ctypes.windll.user32
    monitors = []
    
    def monitor_enum_proc(hMonitor, hdcMonitor, lprcMonitor, dwData):
        monitors.append({
            'x': lprcMonitor.contents.left,
            'y': lprcMonitor.contents.top,
            'w': lprcMonitor.contents.right - lprcMonitor.contents.left,
            'h': lprcMonitor.contents.bottom - lprcMonitor.contents.top
        })
        return True
        
    MonitorEnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_ulong, ctypes.c_ulong, ctypes.POINTER(RECT), ctypes.c_double)
    user32.EnumDisplayMonitors(0, 0, MonitorEnumProc(monitor_enum_proc), 0)
    return monitors

# Initialize DXCam on the LAST monitor (usually the extended one)
try:
    # Get standard monitor info first to help with input mapping
    all_monitors = get_monitors_info()
    num_monitors = len(all_monitors)
    
    print(f"Detected {num_monitors} monitors.")
    for i, m in enumerate(all_monitors):
        print(f"  Monitor {i}: {m['w']}x{m['h']} at ({m['x']}, {m['y']})")

    # Select the last monitor (Extended display is usually added last)
    # Note: DXCam output_idx matches the OS index usually, but let's verify.
    target_monitor_idx = num_monitors - 1
    
    # Store the properties of the target monitor for input mapping
    target_monitor_info = all_monitors[target_monitor_idx]
    
    print(f"Selecting Monitor {target_monitor_idx} for capture.")
    
    # Initialize DXCam
    camera = dxcam.create(output_idx=target_monitor_idx)
    print(f"DXCam initialized on Monitor {target_monitor_idx} successfully.")
    
except Exception as e:
    print(f"Error initializing DXCam: {e}")
    print("Ensure you have a monitor connected (virtual or real).")
    exit(1)

def get_all_ips():
    """Returns a list of all IP addresses using standard socket library."""
    ip_list = []
    try:
        # Method 1: Get hostname IP
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        ip_list.append(local_ip)
        
        # Method 2: Connect to external server to find 'outward facing' IP
        # (This usually finds the Wi-Fi or Ethernet IP)
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            outward_ip = s.getsockname()[0]
            s.close()
            if outward_ip not in ip_list:
                ip_list.append(outward_ip)
        except:
            pass
            
        # Method 3: List all info 
        try:
            _, _, ips = socket.gethostbyname_ex(hostname)
            for ip in ips:
                if ip not in ip_list:
                    ip_list.append(ip)
        except:
            pass

    except Exception as e:
        print(f"Error finding IPs: {e}")
        ip_list.append("127.0.0.1")
        
    return ip_list

def capture_loop():
    """Continuously captures the screen and updates the global frame."""
    global current_frame, camera, target_monitor_info
    
    print(f"Starting capture loop. Target FPS: {TARGET_FPS}")
    
    last_frame_time = time.time()
    
    while True:
        try:
            # Check 1: Is camera object missing?
            if camera is None:
                raise Exception("Camera not initialized")

            # Check 2: Is camera reporting it stopped?
            if not camera.is_capturing:
                print("Camera is not capturing. Attempting start...")
                camera.start(target_fps=TARGET_FPS, video_mode=True)
                time.sleep(0.5)

            # Get the latest frame from dxcam buffer
            raw_frame = camera.get_latest_frame()
            
            if raw_frame is not None:
                # We got a frame! Update heartbeat.
                last_frame_time = time.time()
                
                img = Image.fromarray(raw_frame, 'RGB')
                
                if SCALE != 1.0:
                    width, height = img.size
                    img = img.resize((int(width * SCALE), int(height * SCALE)), Image.Resampling.NEAREST)

                buffer = io.BytesIO()
                img.save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=False)
                buffer.seek(0)
                
                with lock:
                    current_frame = buffer.read()
            else:
                # No new frame. Check heartbeat.
                if time.time() - last_frame_time > 2.0:
                     raise Exception("Frame heartbeat lost (resolution change?)")
            
            time.sleep(0.001) 
            
        except Exception as e:
            print(f"Capture Reset Triggered: {e}")
            # Force full re-initialization
            try:
                if camera:
                    camera.stop()
                    del camera
            except:
                pass
            
            camera = None
            current_frame = None # Clear frame to show it's resetting
            
            print("Re-initializing DXCam...")
            time.sleep(1) # Wait for Windows to settle
            try:
                # Re-scan monitors in case resolution updated dimensions
                all_monitors = get_monitors_info()
                target_monitor_idx = len(all_monitors) - 1
                target_monitor_info = all_monitors[target_monitor_idx]
                
                camera = dxcam.create(output_idx=target_monitor_idx)
                camera.start(target_fps=TARGET_FPS, video_mode=True)
                print(f"DXCam recovered on Monitor {target_monitor_idx} ({target_monitor_info['w']}x{target_monitor_info['h']})")
                last_frame_time = time.time() # Reset heartbeat
            except Exception as init_error:
                print(f"Recovery failed: {init_error}")
                time.sleep(1)

t = threading.Thread(target=capture_loop, daemon=True)
t.start()

# --- Audio Streaming ---
def generate_audio():
    """Generates a continuous stream of RAW PCM audio (Int16) from the default speaker."""
    try:
        # 1. Identify Default Speaker
        default_speaker = sc.default_speaker()
        print(f"Target Speaker: {default_speaker.name}")
        
        # 2. Find corresponding Loopback Microphone
        mics = sc.all_microphones(include_loopback=True)
        loopback_mic = None
        
        for mic in mics:
            if mic.name == default_speaker.name:
                loopback_mic = mic
                break
        
        if loopback_mic is None:
            for mic in mics:
                if default_speaker.name in mic.name:
                    loopback_mic = mic
                    break
        
        if loopback_mic is None:
            print("Error: Could not find loopback device.")
            return

        print(f"Audio Loopback: Capturing from {loopback_mic.name}")
        
        # Open microphone (loopback mode)
        # Reduce block size for lower latency (512 or 256 samples)
        with loopback_mic.recorder(samplerate=SAMPLE_RATE) as mic:
            while True:
                # Record chunk (smaller block = less latency)
                data = mic.record(numframes=BLOCK_SIZE)
                # Convert float32 (-1.0 to 1.0) to int16
                data_int16 = (data * 32767).astype(np.int16)
                
                # Send raw bytes (no WAV header)
                yield data_int16.tobytes()
                
    except Exception as e:
        print(f"Audio Error: {e}")

def generate_feed():
    """Generator function for the MJPEG stream."""
    global current_frame
    while True:
        try:
            with lock:
                if current_frame is None:
                    frame_data = b''
                else:
                    frame_data = current_frame
            
            if frame_data:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_data + b'\r\n')
            
            time.sleep(1.0 / TARGET_FPS)
        except GeneratorExit:
            break
        except Exception as e:
            print(f"Stream error: {e}")
            break

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    return Response(generate_feed(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/audio_feed')
def audio_feed():
    return Response(generate_audio(),
                    mimetype='audio/wav')

# --- Input Handling (Updated for Extended Monitor) ---

@socketio.on('input_event')
def handle_input(data):
    """
    Receives input data from the phone and maps it to the Extended Monitor.
    """
    try:
        # Use dimensions and offset of the CAPTURED monitor
        # Re-fetch info just in case resolution changed (simple way)
        # For perf, better to update this in the capture loop, but this is safer for now.
        
        screen_w = target_monitor_info['w']
        screen_h = target_monitor_info['h']
        offset_x = target_monitor_info['x']
        offset_y = target_monitor_info['y']
        
        # Calculate absolute position on the virtual desktop
        x = int(offset_x + (data['x'] * screen_w))
        y = int(offset_y + (data['y'] * screen_h))
        
        # Clamp to monitor bounds to prevent jumping to main screen
        # Max X is offset_x + width - 1
        x = max(offset_x, min(x, offset_x + screen_w - 1))
        y = max(offset_y, min(y, offset_y + screen_h - 1))
        
        if data['type'] == 'move':
            mouse.position = (x, y)
        elif data['type'] == 'click':
            mouse.click(Button.left, 1)
            
    except Exception as e:
        pass 

if __name__ == '__main__':
    all_ips = get_all_ips()
    port = 5000
    print(f"\n=======================================================")
    print(f"  Phone Second Screen (USB High-Res Mode)")
    print(f"  1. Connect Phone via USB & Enable USB Tethering.")
    print(f"  2. Try these URLs on your phone (One is USB):")
    for ip in all_ips:
        print(f"     -> http://{ip}:{port}")
    print(f"=======================================================\n")
    
    socketio.run(app, host='0.0.0.0', port=port, log_output=False)
