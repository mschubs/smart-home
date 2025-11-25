"""
Simple test script for the vibe endpoint.

Run this to test the /vibe endpoint without needing voice recording.
Useful for debugging the LLM system prompt and response parsing.
"""

import httpx
import sys

# Test vibes
TEST_VIBES = [
    "cozy rainy night reading, warm and soft but not too dim",
    "energetic morning workout",
    "romantic dinner for two",
    "focus mode for deep work",
    "chill party with friends",
    "gentle wake up in the morning",
    "movie night, dimmed lights",
]


def test_vibe(prompt: str):
    """Test a single vibe prompt"""
    print(f"\n{'='*70}")
    print(f"Testing: {prompt}")
    print('='*70)

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                "http://localhost:8000/vibe",
                json={"prompt": prompt}
            )
            response.raise_for_status()
            data = response.json()

            if data.get('error'):
                print(f"❌ Error: {data['error']}")
            else:
                settings = data.get('settings', {})
                print(f"✅ Success!")
                print(f"\nLight Settings:")
                print(f"  Brightness: {settings.get('brightness')}%")
                print(f"  Mode: {settings.get('mode')}")

                if settings.get('mode') == 'white':
                    print(f"  Color Temp: {settings.get('color_temp')}K")
                elif settings.get('mode') == 'color':
                    color = settings.get('color', {})
                    print(f"  Hue: {color.get('hue')}°")
                    print(f"  Saturation: {color.get('saturation')}%")

                print(f"  Transition: {settings.get('transition_time')}s")

    except httpx.HTTPStatusError as e:
        print(f"❌ HTTP Error: {e.response.status_code}")
        print(f"Response: {e.response.text}")
    except Exception as e:
        print(f"❌ Error: {e}")


def main():
    """Main test function"""
    print("🧪 Vibe Endpoint Tester")
    print("="*70)
    print("Make sure the server is running: python main.py")
    print("="*70)

    # Check server health
    try:
        with httpx.Client(timeout=5.0) as client:
            response = client.get("http://localhost:8000/health")
            response.raise_for_status()
            print("✅ Server is running\n")
    except Exception:
        print("❌ Server is not running. Start it with: python main.py")
        sys.exit(1)

    # Check if user provided a custom prompt
    if len(sys.argv) > 1:
        # Use provided prompt
        custom_prompt = " ".join(sys.argv[1:])
        test_vibe(custom_prompt)
    else:
        # Run all test vibes
        print(f"Running {len(TEST_VIBES)} test vibes...\n")
        for i, vibe in enumerate(TEST_VIBES, 1):
            print(f"\n[{i}/{len(TEST_VIBES)}]")
            test_vibe(vibe)
            if i < len(TEST_VIBES):
                input("\nPress Enter to continue to next test...")

    print(f"\n{'='*70}")
    print("✅ Testing complete!")
    print('='*70 + "\n")


if __name__ == "__main__":
    main()
