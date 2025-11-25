"""
Voice Client - Microphone to Vibe Server

Records audio from laptop microphone, transcribes it using OpenAI Whisper,
and sends the transcript to the local vibe server.
"""

import os
import sys
import time
import httpx
import sounddevice as sd
import numpy as np
from scipy.io.wavfile import write as write_wav
import tempfile
from pathlib import Path
from pynput import keyboard
from dotenv import load_dotenv

# Platform-specific imports for terminal control
if sys.platform != 'win32':
    import termios
    import tty

# Load environment variables from .env file
load_dotenv()

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
# OpenAI Whisper API
# NOTE: Adjust endpoint if using a different STT service
WHISPER_API_URL = "https://api.openai.com/v1/audio/transcriptions"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Local vibe server
VIBE_SERVER_URL = "http://localhost:8000/vibe"

# Audio recording settings
SAMPLE_RATE = 16000  # 16kHz is good for speech
CHANNELS = 1  # Mono
HOLD_TO_TALK_KEY = keyboard.Key.space  # Hold spacebar to record

# Colors for terminal output
GREEN = "\033[92m"
BLUE = "\033[94m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"

# Global state for hold-to-talk
is_recording = False
audio_chunks = []


# -----------------------------------------------------------------------------
# Speech-to-Text
# -----------------------------------------------------------------------------
def transcribe_audio(audio_file_path: str) -> str:
    """
    Send audio file to OpenAI Whisper API for transcription.

    Args:
        audio_file_path: Path to audio file (WAV format)

    Returns:
        str: Transcribed text

    Raises:
        Exception: If API call fails
    """
    if not OPENAI_API_KEY:
        raise Exception("OPENAI_API_KEY environment variable not set!")

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}"
    }

    # Start timing
    start_time = time.time()

    # NOTE: Whisper API expects multipart/form-data with file upload
    with open(audio_file_path, "rb") as audio_file:
        files = {
            "file": ("audio.wav", audio_file, "audio/wav"),
            "model": (None, "whisper-1"),  # Adjust model name as needed
        }

        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                WHISPER_API_URL,
                headers=headers,
                files=files
            )
            response.raise_for_status()
            data = response.json()

            # Calculate latency
            latency_ms = (time.time() - start_time) * 1000

            # Extract transcribed text
            transcript = data.get("text", "").strip()

            print(f"{BLUE}⏱️  Transcription latency: {latency_ms:.0f}ms{RESET}")

            return transcript


# -----------------------------------------------------------------------------
# Terminal Control
# -----------------------------------------------------------------------------
class TerminalManager:
    """Manage terminal settings to hide key echoes"""

    def __init__(self):
        self.old_settings = None

    def __enter__(self):
        """Disable terminal echo"""
        if sys.platform != 'win32':
            self.old_settings = termios.tcgetattr(sys.stdin)
            new_settings = termios.tcgetattr(sys.stdin)
            new_settings[3] = new_settings[3] & ~termios.ECHO  # Disable echo
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, new_settings)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Restore terminal echo"""
        if sys.platform != 'win32' and self.old_settings:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, self.old_settings)


# -----------------------------------------------------------------------------
# Audio Recording (Hold-to-Talk)
# -----------------------------------------------------------------------------
def audio_callback(indata, _frames, _time_info, _status):
    """Callback for streaming audio recording"""
    global audio_chunks
    if is_recording:
        audio_chunks.append(indata.copy())


def on_press(key):
    """Handle key press - start recording"""
    global is_recording, audio_chunks

    if key == HOLD_TO_TALK_KEY and not is_recording:
        is_recording = True
        audio_chunks = []
        # Use \r to overwrite the current line and avoid showing spaces
        sys.stdout.write(f"\r{BOLD}{YELLOW}🔴 RECORDING... (Release SPACE to stop){RESET}")
        sys.stdout.flush()


def on_release(key):
    """Handle key release - stop recording"""
    global is_recording

    if key == HOLD_TO_TALK_KEY and is_recording:
        is_recording = False
        # Clear the line and print completion message
        sys.stdout.write(f"\r{GREEN}✓ Recording complete!{RESET}" + " " * 40 + "\n")
        sys.stdout.flush()
        return False  # Stop listener


def record_audio_hold_to_talk() -> np.ndarray:
    """
    Record audio while space key is held down.

    Returns:
        numpy array of audio samples, or None if no audio recorded
    """
    global is_recording, audio_chunks

    is_recording = False
    audio_chunks = []

    print(f"\n{BOLD}{GREEN}Press and HOLD SPACEBAR to record{RESET}")
    print(f"{BLUE}Release SPACEBAR when you're done speaking{RESET}")

    # Disable terminal echo to prevent spaces from showing
    with TerminalManager():
        # Start audio stream
        with sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype=np.int16,
            callback=audio_callback
        ):
            # Wait for key press and hold
            with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
                listener.join()

    # Combine all audio chunks
    if not audio_chunks:
        return None

    recording = np.concatenate(audio_chunks, axis=0)
    return recording


def save_audio_to_file(audio_data: np.ndarray) -> str:
    """
    Save audio data to a temporary WAV file.

    Args:
        audio_data: numpy array of audio samples

    Returns:
        str: Path to saved WAV file
    """
    # Create temporary file
    temp_dir = tempfile.gettempdir()
    temp_file = Path(temp_dir) / f"vibe_recording_{int(time.time())}.wav"

    # Save as WAV
    write_wav(str(temp_file), SAMPLE_RATE, audio_data)

    return str(temp_file)


# -----------------------------------------------------------------------------
# Vibe Server Communication
# -----------------------------------------------------------------------------
def send_to_vibe_server(transcript: str) -> dict:
    """
    Send transcript to local vibe server.

    Args:
        transcript: Transcribed text from speech

    Returns:
        dict: Server response

    Raises:
        Exception: If server call fails
    """
    payload = {"prompt": transcript}

    with httpx.Client(timeout=30.0) as client:
        response = client.post(VIBE_SERVER_URL, json=payload)
        response.raise_for_status()
        return response.json()


# -----------------------------------------------------------------------------
# Main Loop
# -----------------------------------------------------------------------------
def check_server_health():
    """Check if vibe server is running"""
    try:
        with httpx.Client(timeout=5.0) as client:
            response = client.get("http://localhost:8000/health")
            response.raise_for_status()
            return True
    except Exception:
        return False


def print_banner():
    """Print welcome banner"""
    print("\n" + "="*70)
    print("🎤 VOICE-CONTROLLED SMART LIGHT CLIENT (Hold-to-Talk)")
    print("="*70)
    print("Hold SPACEBAR to record, type 'quit' to exit")
    print("="*70 + "\n")


def main():
    """Main voice client loop"""
    print_banner()

    # Check if server is running
    if not check_server_health():
        print(f"{RED}❌ Error: Vibe server is not running at http://localhost:8000{RESET}")
        print(f"{YELLOW}Please start the server first: uv run python main.py{RESET}")
        sys.exit(1)

    print(f"{GREEN}✓ Vibe server is running{RESET}\n")

    # Main loop
    while True:
        try:
            # Wait for user to decide
            user_input = input(f"{BLUE}Press Enter to start (or type 'quit' to exit): {RESET}").strip().lower()

            if user_input in ['quit', 'exit', 'q']:
                print(f"\n{YELLOW}👋 Goodbye!{RESET}\n")
                break

            # Start end-to-end timing
            e2e_start = time.time()

            # Step 1: Record audio with hold-to-talk
            audio_data = record_audio_hold_to_talk()

            if audio_data is None or len(audio_data) == 0:
                print(f"{RED}❌ No audio recorded. Try again.{RESET}\n")
                continue

            # Step 2: Save to temporary file
            audio_file = save_audio_to_file(audio_data)
            print(f"{BLUE}💾 Audio saved ({len(audio_data)/SAMPLE_RATE:.1f}s){RESET}")

            # Step 3: Transcribe using Whisper
            print(f"{YELLOW}🔤 Transcribing...{RESET}")
            transcript = transcribe_audio(audio_file)

            if not transcript:
                print(f"{RED}❌ No speech detected. Try again.{RESET}\n")
                continue

            print(f"{GREEN}📝 Transcript: \"{transcript}\"{RESET}")

            # Step 4: Send to vibe server
            print(f"{YELLOW}🚀 Sending to vibe server...{RESET}")
            vibe_start = time.time()
            response = send_to_vibe_server(transcript)
            vibe_latency_ms = (time.time() - vibe_start) * 1000

            # Step 5: Display results
            e2e_total_ms = (time.time() - e2e_start) * 1000

            print(f"\n{GREEN}{'='*70}{RESET}")
            print(f"{GREEN}✨ VIBE SETTINGS{RESET}")
            print(f"{GREEN}{'='*70}{RESET}")
            print(f"{BLUE}Prompt:{RESET} {response['prompt']}")

            if response.get('error'):
                print(f"{RED}Error:{RESET} {response['error']}")
            else:
                settings = response.get('settings', {})
                print(f"\n{YELLOW}Light Settings:{RESET}")
                print(f"  Brightness: {settings.get('brightness')}%")
                print(f"  Mode: {settings.get('mode')}")

                if settings.get('mode') == 'white':
                    print(f"  Color Temp: {settings.get('color_temp')}K")
                elif settings.get('mode') == 'color':
                    color = settings.get('color', {})
                    print(f"  Hue: {color.get('hue')}°")
                    print(f"  Saturation: {color.get('saturation')}%")

                print(f"  Transition: {settings.get('transition_time')}s")

            # Performance metrics
            print(f"\n{BLUE}⏱️  Performance:{RESET}")
            print(f"  Vibe API (includes Grok): {vibe_latency_ms:.0f}ms")
            print(f"  End-to-end (excluding recording): {e2e_total_ms:.0f}ms")

            print(f"{GREEN}{'='*70}{RESET}\n")

            # Clean up temp file
            try:
                Path(audio_file).unlink()
            except Exception:
                pass

        except KeyboardInterrupt:
            print(f"\n\n{YELLOW}👋 Interrupted. Goodbye!{RESET}\n")
            break
        except httpx.HTTPStatusError as e:
            print(f"{RED}❌ HTTP Error: {e.response.status_code} - {e.response.text}{RESET}\n")
        except Exception as e:
            print(f"{RED}❌ Error: {e}{RESET}\n")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()
