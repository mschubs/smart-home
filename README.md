# Voice-Controlled Smart Light System

A local development setup for controlling smart lights with your voice using natural language descriptions of "vibes."

**Hold-to-Talk Interface**: Press and hold SPACEBAR to record - just like a walkie-talkie!

## Architecture

This system consists of two Python components:

1. **FastAPI Server** (`main.py`): Receives text prompts, calls Grok LLM to generate light settings, and controls smart lights
2. **Voice Client** (`voice_client.py`): Hold-to-talk recording, transcribes speech using OpenAI Whisper, and sends to the server

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌──────────────┐
│ Microphone  │────▶│ Whisper API  │────▶│ FastAPI     │────▶│ Smart Bulbs  │
│             │     │ (STT)        │     │ + Grok LLM  │     │ (stubbed)    │
└─────────────┘     └──────────────┘     └─────────────┘     └──────────────┘
```

## Quick Start

```bash
# 1. Install dependencies
uv sync

# 2. Configure API keys
cp .env.example .env
# Edit .env and add your GROK_API_KEY and OPENAI_API_KEY

# 3. Start the server (Terminal 1)
uv run python main.py

# 4. Test without voice (Terminal 2)
uv run python test_vibe.py

# 5. Or use voice client (Terminal 2)
uv run python voice_client.py
```

## Setup

### 1. Install Python Dependencies

Using `uv` (recommended):

```bash
uv sync
```

Or using pip:

```bash
pip install -r requirements.txt
```

### 2. Configure API Keys

Copy the example environment file:

```bash
cp .env.example .env
```

Edit `.env` and add your API keys:

```bash
# Get Grok API key from xAI (adjust URL based on actual xAI docs)
GROK_API_KEY=your_grok_api_key_here

# Get OpenAI API key from https://platform.openai.com/api-keys
OPENAI_API_KEY=your_openai_api_key_here
```

### 3. Verify Audio Input

Make sure your laptop microphone is working:

```bash
uv run python -c "import sounddevice as sd; print(sd.query_devices())"
```

This will list available audio devices. The voice client will use your default microphone.

## Usage

### Start the Vibe Server

In one terminal:

```bash
uv run python main.py
```

The server will start on `http://localhost:8000`

You can test it manually:
- Health check: http://localhost:8000/health
- API docs: http://localhost:8000/docs

### Run the Voice Client

In another terminal:

```bash
uv run python voice_client.py
```

Then:
1. Press Enter when you're ready to start
2. **Hold down SPACEBAR** and speak your vibe description
3. **Release SPACEBAR** when you're done speaking
4. Wait for transcription and processing
5. See the generated light settings
6. Press Enter again to record another vibe, or type 'quit' to exit

**Hold-to-Talk**: Like a walkie-talkie - audio is only recorded while you hold the spacebar. No time limits!

**Performance Metrics**: The system logs timing information:
- Client-side: Whisper transcription latency
- Server-side: Grok LLM latency (logged to server console)
- End-to-end: Total time from transcription to light settings

### Example Vibes to Try

- "cozy rainy night reading, warm and soft but not too dim"
- "energetic morning workout"
- "romantic dinner for two"
- "focus mode for coding"
- "chill party with friends"
- "gentle wake up"

## API Reference

### POST /vibe

Send a natural language vibe description to get light settings.

**Request:**
```json
{
  "prompt": "cozy rainy night reading"
}
```

**Response:**
```json
{
  "prompt": "cozy rainy night reading",
  "settings": {
    "brightness": 65,
    "color_temp": 2700,
    "color": {
      "hue": null,
      "saturation": null
    },
    "mode": "white",
    "transition_time": 2
  },
  "error": null
}
```

### GET /health

Health check endpoint.

**Response:**
```json
{
  "status": "ok"
}
```

## Configuration

### Server Configuration (main.py)

Edit these constants at the top of `main.py`:

- `GROK_API_URL`: The xAI API endpoint (adjust based on actual xAI documentation)
- `GROK_MODEL`: The Grok model name (e.g., "grok-beta")
- `SYSTEM_PROMPT`: The LLM instructions for generating light settings

### Voice Client Configuration (voice_client.py)

Edit these constants at the top of `voice_client.py`:

- `HOLD_TO_TALK_KEY`: Key to hold for recording (default: `keyboard.Key.space`)
- `SAMPLE_RATE`: Audio sample rate (default: 16000 Hz)
- `VIBE_SERVER_URL`: Local server endpoint (default: http://localhost:8000/vibe)

## Light Settings Schema

The LLM generates settings with this structure:

```json
{
  "brightness": 0-100,           // Percentage
  "color_temp": 2700-6500,       // Kelvin (warm to cool), null if color mode
  "color": {
    "hue": 0-360,                // Degrees, null if white mode
    "saturation": 0-100          // Percentage, null if white mode
  },
  "mode": "white" | "color",     // White or color mode
  "transition_time": 0-10        // Seconds for smooth transition
}
```

## Integrating Real Smart Bulbs

Currently, `set_light()` in `main.py:102` is stubbed to just print settings.

To integrate real bulbs:

1. Find the API documentation for your bulb (e.g., Philips Hue, LIFX, etc.)
2. Replace the `set_light()` function with actual API calls
3. Example for Philips Hue:

```python
async def set_light(settings: dict) -> None:
    async with httpx.AsyncClient() as client:
        await client.put(
            f"http://{HUE_BRIDGE_IP}/api/{HUE_TOKEN}/lights/1/state",
            json={
                "on": True,
                "bri": int(settings["brightness"] * 2.54),  # 0-254 scale
                "hue": int(settings["color"]["hue"] * 182) if settings["mode"] == "color" else None,
                "sat": int(settings["color"]["saturation"] * 2.54) if settings["mode"] == "color" else None,
                "ct": int(1000000 / settings["color_temp"]) if settings["mode"] == "white" else None,
                "transitiontime": settings["transition_time"] * 10
            }
        )
```

## Troubleshooting

### "GROK_API_KEY not configured"

Make sure you've set the environment variable:
```bash
export GROK_API_KEY=your_key_here
```

### "OPENAI_API_KEY environment variable not set"

Make sure you've set the OpenAI API key:
```bash
export OPENAI_API_KEY=your_key_here
```

### "Vibe server is not running"

Start `main.py` before running `voice_client.py`:
```bash
# Terminal 1
uv run python main.py

# Terminal 2 (after server starts)
uv run python voice_client.py
```

### Keyboard/Input monitoring permissions (macOS)

On macOS, you may need to grant **Accessibility** or **Input Monitoring** permissions for keyboard detection:

1. Go to System Preferences > Security & Privacy > Privacy
2. Select "Accessibility" or "Input Monitoring"
3. Add Terminal (or your terminal app) to the allowed list
4. Restart your terminal

Without this permission, the spacebar hold-to-talk feature won't work.

### No audio detected / Microphone not working

1. Check available devices:
   ```bash
   uv run python -c "import sounddevice as sd; print(sd.query_devices())"
   ```

2. On macOS, you may need to grant microphone permissions in System Preferences > Security & Privacy > Microphone

3. Test recording manually:
   ```bash
   uv run python -c "import sounddevice as sd; import numpy as np; print('Recording...'); audio = sd.rec(int(5 * 16000), samplerate=16000, channels=1); sd.wait(); print('Done! Max amplitude:', np.max(np.abs(audio)))"
   ```

### Grok API returns errors

The Grok API endpoint and model names in this code are placeholders. Check the official xAI documentation for:
- Correct API endpoint URL
- Correct model names
- Request/response format
- Authentication method

Update `GROK_API_URL` and `GROK_MODEL` in `main.py` accordingly.

### Whisper API errors

Make sure you're using a valid OpenAI API key with Whisper access. Check https://platform.openai.com/docs/guides/speech-to-text for the latest documentation.

## Next Steps

1. **Tune the system prompt**: Edit `SYSTEM_PROMPT` in `main.py` to adjust how Grok interprets vibes
2. **Test different vibes**: Try various descriptions and see what light settings are generated
3. **Wire up real bulbs**: Replace the stubbed `set_light()` function with actual API calls
4. **Add more endpoints**: Consider adding endpoints for specific scenes, schedules, etc.
5. **Mobile app**: Once tuned, build a mobile app using the same `/vibe` API

## License

MIT
