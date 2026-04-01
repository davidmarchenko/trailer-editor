#!/usr/bin/env python3
"""Test script for multimodal service - tests file upload and ACTIVE state waiting."""

import asyncio
import os
import sys

# Add project to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Load .env file manually
def load_env():
    env_path = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ.setdefault(key.strip(), value.strip())

load_env()

from video_editor.services.multimodal_service import GeminiMultimodalService


async def test_multimodal():
    """Test the multimodal service with a real video file."""

    # Get API key
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("ERROR: GEMINI_API_KEY environment variable not set")
        print("Set it with: export GEMINI_API_KEY=your_key_here")
        return False

    print("=" * 60)
    print("Testing Multimodal Service")
    print("=" * 60)

    # Initialize service
    print("\n1. Initializing service...")
    service = GeminiMultimodalService(api_key=api_key)
    await service.connect()

    if not service.is_available:
        print("ERROR: Service not available. Check API key and google-genai installation.")
        return False

    print(f"   Service available: {service.is_available}")
    print(f"   Model: {service._model}")

    # Test with the main trailer (this is what was failing)
    test_video = "output/trailer.mp4"

    if not os.path.exists(test_video):
        # Fall back to a small clip
        test_video = "output/2026-02-01_23-27_high-energy-crime-thriller/clips/clip_027.mp4"
        if not os.path.exists(test_video):
            print(f"ERROR: No test video found")
            return False

    print(f"\n2. Testing video upload with: {test_video}")
    print("   (This will upload and wait for ACTIVE state...)")

    try:
        # Test the upload and wait mechanism
        uri, mime_type = await service._upload_file(test_video)
        print(f"   SUCCESS! File is ACTIVE")
        print(f"   URI: {uri}")
        print(f"   MIME type: {mime_type}")
    except TimeoutError as e:
        print(f"   TIMEOUT: {e}")
        return False
    except Exception as e:
        print(f"   ERROR: {e}")
        return False

    # Test a simple analysis
    print("\n3. Testing video analysis...")
    try:
        result = await service.analyze_video_clip(test_video)
        print(f"   SUCCESS!")
        print(f"   Description: {result.description[:100]}...")
        print(f"   Mood: {result.mood}")
        print(f"   Action level: {result.action_level}")
    except Exception as e:
        print(f"   ERROR: {e}")
        return False

    # Test trailer review (this was the one that was failing)
    print("\n4. Testing trailer review...")
    try:
        result = await service.review_trailer(test_video, genre="thriller", target_duration=60)
        print(f"   SUCCESS!")
        print(f"   Rating: {result.overall_rating}/10")
        print(f"   Strengths: {len(result.strengths)} found")
        print(f"   Issues: {len(result.issues)} found")
    except Exception as e:
        print(f"   ERROR: {e}")
        return False

    # Test QA check (this was also failing)
    print("\n5. Testing QA check...")
    try:
        result = await service.quality_check(test_video)
        print(f"   SUCCESS!")
        print(f"   Verdict: {'PASS' if result.passed else 'FAIL'}")
        print(f"   Score: {result.score}/10")
        print(f"   Critical issues: {len(result.critical_issues)}")
    except Exception as e:
        print(f"   ERROR: {e}")
        return False

    # Clean up
    await service.close()

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED!")
    print("=" * 60)
    return True


if __name__ == "__main__":
    success = asyncio.run(test_multimodal())
    sys.exit(0 if success else 1)
