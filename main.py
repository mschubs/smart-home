"""
FastAPI Vibe Server - Local smart light control via LLM

This server accepts natural language "vibe" descriptions and uses Grok LLM
to translate them into smart light settings.
"""

import os
import json
import time
import httpx
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

app = FastAPI(title="Vibe Light Server")

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
# NOTE: Adjust these according to actual xAI/Grok API documentation
GROK_API_URL = "https://api.x.ai/v1/chat/completions"  # Adjust to actual endpoint
GROK_MODEL = "grok-3-mini-fast"  # Fast, efficient model for quick responses
GROK_API_KEY = os.getenv("GROK_API_KEY")

if not GROK_API_KEY:
    print("WARNING: GROK_API_KEY environment variable not set!")

# System prompt that instructs Grok how to generate light settings
SYSTEM_PROMPT = """You are a smart home lighting assistant. Your job is to convert natural language descriptions of moods/vibes into specific light settings.

You MUST respond with ONLY a valid JSON object (no markdown, no explanation) with this exact structure:
{
  "brightness": <integer 0-100, percentage>,
  "color_temp": <integer 2700-6500, Kelvin, or null if color mode>,
  "color": {
    "hue": <integer 0-360, or null if white mode>,
    "saturation": <integer 0-100, percentage, or null if white mode>
  },
  "mode": "<string: 'white' or 'color'>",
  "transition_time": <integer, seconds for smooth transition>
}

Examples:
- "cozy rainy night reading" → warm white, medium-high brightness
- "party time" → saturated colors, high brightness, quick transitions
- "focus work mode" → cool white, high brightness
- "romantic dinner" → warm, low brightness, slow transitions
- "wake up gently" → warm white, gradually increasing brightness

Respond ONLY with the JSON object, nothing else."""


# -----------------------------------------------------------------------------
# Request/Response Models
# -----------------------------------------------------------------------------
class VibeRequest(BaseModel):
    prompt: str


class VibeResponse(BaseModel):
    prompt: str
    settings: Optional[dict] = None
    error: Optional[str] = None


# -----------------------------------------------------------------------------
# LLM Integration
# -----------------------------------------------------------------------------
async def call_grok(prompt: str) -> dict:
    """
    Call Grok LLM to convert natural language prompt into light settings.

    Args:
        prompt: Natural language description of desired vibe/mood

    Returns:
        dict: Parsed light settings

    Raises:
        HTTPException: If API call fails or response parsing fails
    """
    if not GROK_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="GROK_API_KEY not configured"
        )

    headers = {
        "Authorization": f"Bearer {GROK_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": GROK_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7,
        "max_tokens": 500
    }

    try:
        # Start timing
        start_time = time.time()

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                GROK_API_URL,
                headers=headers,
                json=payload
            )
            response.raise_for_status()

            data = response.json()

            # Calculate latency
            latency_ms = (time.time() - start_time) * 1000

            # Extract the LLM's response text
            # NOTE: Adjust this path based on actual Grok API response structure
            # Common structures: data['choices'][0]['message']['content']
            llm_response = data.get("choices", [{}])[0].get("message", {}).get("content", "")

            if not llm_response:
                raise ValueError("Empty response from Grok API")

            # Parse the JSON string from LLM
            settings = json.loads(llm_response.strip())

            print(f"[GROK] Prompt: {prompt}")
            print(f"[GROK] ⏱️  Latency: {latency_ms:.0f}ms")
            print(f"[GROK] Raw response: {llm_response}")
            print(f"[GROK] Parsed settings: {settings}")

            return settings

    except httpx.HTTPStatusError as e:
        print(f"[ERROR] Grok API HTTP error: {e.response.status_code} - {e.response.text}")
        raise HTTPException(
            status_code=502,
            detail=f"Grok API error: {e.response.status_code}"
        )
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse Grok response as JSON: {e}")
        print(f"[ERROR] Raw response was: {llm_response}")
        raise HTTPException(
            status_code=500,
            detail="Failed to parse LLM response as JSON"
        )
    except Exception as e:
        print(f"[ERROR] Unexpected error calling Grok: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error: {str(e)}"
        )


# -----------------------------------------------------------------------------
# Light Control (Stubbed)
# -----------------------------------------------------------------------------
async def set_light(settings: dict) -> None:
    """
    Apply light settings to smart bulb.

    For now, this is a stub that just prints the settings.
    Later, replace this with actual smart bulb API calls.

    Args:
        settings: Dict containing brightness, color_temp, color, mode, etc.
    """
    print("\n" + "="*60)
    print("🔆 SET LIGHT CALLED (STUB)")
    print("="*60)
    print(json.dumps(settings, indent=2))
    print("="*60 + "\n")

    # TODO: Replace with actual smart bulb API integration
    # Example for future implementation:
    # async with httpx.AsyncClient() as client:
    #     await client.put(
    #         f"http://{BULB_IP}/api/{BULB_TOKEN}/lights/1/state",
    #         json={
    #             "on": True,
    #             "bri": int(settings["brightness"] * 2.54),  # 0-254 scale
    #             "hue": int(settings["color"]["hue"] * 182) if settings["mode"] == "color" else None,
    #             "sat": int(settings["color"]["saturation"] * 2.54) if settings["mode"] == "color" else None,
    #             "ct": int(1000000 / settings["color_temp"]) if settings["mode"] == "white" else None,
    #             "transitiontime": settings["transition_time"] * 10  # 1/10 seconds
    #         }
    #     )


# -----------------------------------------------------------------------------
# API Endpoints
# -----------------------------------------------------------------------------
@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "ok"}


@app.post("/vibe", response_model=VibeResponse)
async def vibe(request: VibeRequest):
    """
    Main endpoint: convert vibe description to light settings.

    Args:
        request: JSON body with {"prompt": "description of vibe"}

    Returns:
        JSON with prompt, settings, and error (if any)
    """
    try:
        # Step 1: Call Grok to get light settings
        settings = await call_grok(request.prompt)

        # Step 2: Apply settings to light (stubbed for now)
        await set_light(settings)

        # Step 3: Return success response
        return VibeResponse(
            prompt=request.prompt,
            settings=settings,
            error=None
        )

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        # Catch any other errors
        print(f"[ERROR] Unexpected error in /vibe: {e}")
        return VibeResponse(
            prompt=request.prompt,
            settings=None,
            error=str(e)
        )


# -----------------------------------------------------------------------------
# Run Server
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting Vibe Light Server on http://localhost:8000")
    print("📖 API docs available at http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000)
