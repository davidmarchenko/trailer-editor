#!/usr/bin/env python3
"""Video Editor Agent - CLI entry point.

Usage:
    python -m video_editor "Create a sci-fi thriller trailer"
    python -m video_editor --mock "Action movie trailer"
    python -m video_editor --help
"""

import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path

from video_editor.config import Config
from video_editor.agent.core import VideoEditorAgent, TrailerBrief
from video_editor.llm import create_llm_client
from video_editor.services import setup_logging, get_logger


def load_env():
    """Load environment variables from .env file."""
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    key = key.strip()
                    value = value.strip()
                    if key and value:
                        os.environ.setdefault(key, value)


def extract_duration_from_prompt(prompt: str) -> int | None:
    """Extract trailer duration from natural language prompt.

    Looks for patterns like "60 second", "90s", "2 minute", "1.5 min", etc.
    Returns duration in seconds, or None if not found.
    """
    # "60 second trailer", "a 90-second trailer", "30 sec"
    m = re.search(r'(\d+)\s*[-–]?\s*(?:second|sec)\b', prompt, re.IGNORECASE)
    if m:
        return int(m.group(1))

    # "2 minute trailer", "1 min trailer"
    m = re.search(r'(\d+(?:\.\d+)?)\s*[-–]?\s*(?:minute|min)\b', prompt, re.IGNORECASE)
    if m:
        return int(float(m.group(1)) * 60)

    return None


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Video Editor Agent - AI-powered trailer creation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create a trailer
  python -m video_editor "A sci-fi thriller about AI awakening"

  # Run with mock services (for testing)
  python -m video_editor --mock "Action movie trailer"

  # Specify mood and genre
  python -m video_editor --mood epic --genre orchestral "Fantasy adventure"

  # Interactive mode with LLM reasoning
  python -m video_editor --interactive

  # Output JSON only
  python -m video_editor --json "Horror movie trailer"
        """,
    )

    parser.add_argument(
        "prompt",
        nargs="?",
        type=str,
        help="Trailer description/brief (e.g., 'A sci-fi thriller about AI awakening')",
    )

    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="Run in interactive mode with LLM reasoning",
    )

    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use mock services instead of real APIs (for testing)",
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Output result as JSON only",
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging (show agent's thinking and tool calls)",
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show full LLM thinking (no truncation) + debug logging",
    )

    parser.add_argument(
        "--output-dir", "-o",
        default="./output",
        help="Output directory (default: ./output)",
    )

    parser.add_argument(
        "--duration", "-d",
        type=int,
        default=None,
        help="Trailer duration in seconds (default: 30, or extracted from prompt)",
    )

    parser.add_argument(
        "--mood",
        choices=["epic", "tense", "melancholic", "uplifting", "mysterious",
                 "action", "romantic", "dark", "hopeful", "ethereal"],
        help="Music mood",
    )

    parser.add_argument(
        "--genre",
        choices=["cinematic", "orchestral", "electronic", "ambient",
                 "rock", "hip_hop", "pop", "classical", "hybrid"],
        help="Music genre",
    )

    parser.add_argument(
        "--music-only",
        action="store_true",
        help="Only generate and edit music (skip footage and assembly)",
    )

    parser.add_argument(
        "--preview",
        action="store_true",
        help="Use placeholder clips (colored rectangles with labels) instead of real footage",
    )

    parser.add_argument(
        "--music",
        type=str,
        help="Use existing music track. Can be: sample name (from samples/music/), local path, or URL",
    )

    parser.add_argument(
        "--list-music",
        action="store_true",
        help="List available sample music files and exit",
    )

    return parser.parse_args()


# Sample music directory (relative to project root)
SAMPLES_MUSIC_DIR = Path(__file__).parent.parent / "samples" / "music"


def resolve_music_path(music_input: str) -> str | None:
    """Resolve music input to a full path.

    Checks in order:
    1. If it's a URL, return as-is (will be downloaded later)
    2. If it's an existing file path, return as-is
    3. If it's a name, look in samples/music/ folder

    Args:
        music_input: URL, path, or sample name

    Returns:
        Resolved path or URL, or None if not found
    """
    # URL - return as-is
    if music_input.startswith(("http://", "https://")):
        return music_input

    # Existing path - return as-is
    if Path(music_input).exists():
        return music_input

    # Try samples/music/ folder with common extensions
    extensions = ["", ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"]
    for ext in extensions:
        sample_path = SAMPLES_MUSIC_DIR / f"{music_input}{ext}"
        if sample_path.exists():
            return str(sample_path)

    # Not found
    return None


def list_sample_music() -> list[str]:
    """List available sample music files."""
    if not SAMPLES_MUSIC_DIR.exists():
        return []

    samples = []
    for f in SAMPLES_MUSIC_DIR.iterdir():
        if f.is_file() and f.suffix.lower() in [".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"]:
            samples.append(f.stem)  # Name without extension
    return sorted(samples)


async def download_music_from_url(url: str, output_dir: str) -> str:
    """Download music from URL to local file.

    Args:
        url: URL to download from
        output_dir: Directory to save the file

    Returns:
        Local path to downloaded file
    """
    import httpx
    from urllib.parse import urlparse, unquote

    # Extract filename from URL
    parsed = urlparse(url)
    filename = unquote(parsed.path.split("/")[-1])
    if not filename or "." not in filename:
        filename = "downloaded_music.mp3"

    output_path = Path(output_dir) / filename
    output_path.parent.mkdir(parents=True, exist_ok=True)

    async with httpx.AsyncClient(follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()
        output_path.write_bytes(response.content)

    return str(output_path)


async def run_agent(
    prompt: str,
    mock: bool = False,
    verbose: bool = False,
    debug: bool = False,
    output_dir: str = "./output",
    duration: int = 30,
    mood: str = None,
    genre: str = None,
    music_only: bool = False,
    preview: bool = False,
    music_path: str = None,
) -> dict:
    """Run the Video Editor Agent.

    Args:
        prompt: The trailer description/brief
        mock: Use mock services (no API calls)
        verbose: Show detailed output
        output_dir: Directory for output files
        duration: Trailer duration in seconds
        mood: Music mood (epic, tense, etc.)
        genre: Music genre (cinematic, electronic, etc.)
        music_only: Only generate/edit music, skip footage
        preview: Use placeholder clips instead of real footage
        music_path: Path or URL to existing music track (skips generation)

    Returns:
        Result dictionary with success status and details
    """
    logger = get_logger("main")

    # Build config
    config = Config.from_env()

    # Validate config
    missing = config.validate()
    if missing and not mock:
        return {
            "success": False,
            "error": f"Missing required configuration: {', '.join(missing)}",
            "hint": "Set environment variables or use --mock for testing",
        }

    # Get LLM client based on configured provider
    llm_client = None
    provider = config.llm_provider
    api_keys = config.get_llm_api_keys()

    if api_keys and not mock:
        try:
            llm_client = create_llm_client(api_keys, provider=provider)
            logger.info("LLM client initialized", provider=provider, key_count=len(api_keys))
        except Exception as e:
            logger.warning("LLM client init failed", error=str(e), provider=provider)
            # Continue without LLM - will use deterministic mode

    # Create agent - always show progress display (it's the main UI)
    agent = VideoEditorAgent(config=config, llm_client=llm_client, verbose=True, debug=debug)

    try:
        await agent.connect()

        if verbose and not llm_client:
            logger.info(
                "Agent ready",
                tool_count=len(agent.tools),
                llm_mode=llm_client is not None,
            )

        # Handle music path (resolve name, download if URL)
        resolved_music_path = None
        if music_path:
            # First resolve the input (could be URL, path, or sample name)
            resolved = resolve_music_path(music_path)

            if resolved is None:
                # Not found - show helpful error
                samples = list_sample_music()
                hint = "Check the file path or provide a URL"
                if samples:
                    hint += f"\n\nAvailable samples: {', '.join(samples)}"
                else:
                    hint += "\n\nTip: Add music files to samples/music/ folder"
                return {
                    "success": False,
                    "error": f"Music not found: {music_path}",
                    "hint": hint,
                }

            if resolved.startswith(("http://", "https://")):
                logger.info("Downloading music from URL", url=resolved)
                resolved_music_path = await download_music_from_url(resolved, output_dir)
                logger.info("Music downloaded", path=resolved_music_path)
            else:
                resolved_music_path = resolved
                logger.info("Using music file", path=resolved_music_path)

        # Create brief from prompt
        brief = TrailerBrief(
            title=prompt[:50],  # Use first 50 chars as title
            description=prompt,
            duration_seconds=duration,
            music_mood=mood,
            music_genre=genre,
            music_path=resolved_music_path,
            music_only=music_only,
            preview_mode=preview,
            output_path=str(Path(output_dir) / "trailer.mp4"),
        )

        # Run trailer creation
        result = await agent.create_trailer(brief)

        return {
            "success": result.success,
            "output_path": result.output_path,
            "duration": result.duration,
            "music_path": result.music_path,
            "scene_count": result.scene_count,
            "error": result.error,
            "messages": result.messages,
        }

    finally:
        await agent.close()


async def run_interactive(config: Config, verbose: bool = False):
    """Run agent in interactive mode with LLM reasoning."""
    logger = get_logger("interactive")

    provider = config.llm_provider
    api_keys = config.get_llm_api_keys()

    if not api_keys:
        if provider == "gemini":
            print("Error: GEMINI_API_KEY (or GOOGLE_API_KEY) required for interactive mode")
            print("\nGet a key from: https://aistudio.google.com/apikey")
        else:
            print("Error: ANTHROPIC_API_KEY required for interactive mode")
            print("\nGet a key from: https://console.anthropic.com")
        sys.exit(1)

    llm_client = create_llm_client(api_keys, provider=provider)

    agent = VideoEditorAgent(config=config, llm_client=llm_client, verbose=True)

    try:
        await agent.connect()

        print("\n" + "=" * 60)
        print("VIDEO EDITOR AGENT - Interactive Mode")
        print("=" * 60)
        print(f"\nTools available: {len(agent.tools)}")
        print("Type 'quit' to exit\n")

        # Get system prompt
        system_prompt = agent.get_system_prompt()

        messages = []

        while True:
            try:
                user_input = input("\nYou: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\nGoodbye!")
                break

            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit", "q"):
                print("Goodbye!")
                break

            messages.append({"role": "user", "content": user_input})

            # Get LLM response
            response = llm_client.generate(
                system_prompt=system_prompt,
                messages=messages,
                tools=agent.tools.get_all_definitions(),
                model=agent._model,
                max_tokens=4096,
            )

            # Process response
            while response.stop_reason == "tool_use":
                # Show assistant message
                assistant_content = []
                for block in response.content:
                    if block.get("type") == "text":
                        print(f"\nAssistant: {block['text']}")
                    assistant_content.append(block)

                messages.append({"role": "assistant", "content": assistant_content})

                # Execute tools
                tool_results = []
                for block in response.content:
                    if block.get("type") == "tool_use":
                        tool_name = block["name"]
                        tool_input = block["input"]
                        print(f"\n[Calling {tool_name}...]")

                        try:
                            result = await agent.tools.execute(tool_name, tool_input)
                            if verbose:
                                print(f"[Result: {json.dumps(result, indent=2)[:500]}...]")
                            else:
                                # Show brief result
                                if isinstance(result, dict):
                                    if result.get("success"):
                                        print(f"[OK]")
                                    else:
                                        print(f"[Error: {result.get('error', 'Unknown')}]")
                                else:
                                    print(f"[Done]")
                        except Exception as e:
                            result = {"success": False, "error": str(e)}
                            print(f"[Error: {e}]")

                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block["id"],
                            "content": json.dumps(result),
                        })

                messages.append({"role": "user", "content": tool_results})

                # Get next response
                response = llm_client.generate(
                    system_prompt=system_prompt,
                    messages=messages,
                    tools=agent.tools.get_all_definitions(),
                    model=agent._model,
                    max_tokens=4096,
                )

            # Show final response
            final_text = response.get_text()
            if final_text:
                print(f"\nAssistant: {final_text}")
                messages.append({"role": "assistant", "content": response.content})

    finally:
        await agent.close()


async def main_async(args: argparse.Namespace) -> dict:
    """Async main function.

    Args:
        args: Parsed command line arguments

    Returns:
        Result dict from agent
    """
    # Handle --list-music before anything else
    if args.list_music:
        samples = list_sample_music()
        print("\n📁 Sample Music Directory:")
        print(f"   {SAMPLES_MUSIC_DIR}\n")
        if samples:
            print("🎵 Available samples:")
            for name in samples:
                print(f"   - {name}")
            print(f"\nUsage: ./run.sh --music {samples[0]} \"Your trailer prompt\"")
        else:
            print("   (no samples found)")
            print("\n   Add .mp3, .wav, or .m4a files to the samples/music/ folder")
        return {"success": True}

    # Setup logging
    # In verbose mode without debug, suppress structlog to let progress display show cleanly
    log_level = "DEBUG" if args.debug else "WARNING"
    setup_logging(level=log_level)

    # Load env
    load_env()

    # Load config
    config = Config.from_env()

    # Check for LLM API key
    api_keys = config.get_anthropic_api_keys()
    if not api_keys and not args.mock:
        print("Error: ANTHROPIC_API_KEY is required")
        print("\nClaude powers the agent's reasoning. Get a key from:")
        print("  https://console.anthropic.com")
        print("\nTip: Use --mock to test without API calls")
        sys.exit(1)

    if args.interactive:
        await run_interactive(config, verbose=args.verbose or args.debug)
        return {"success": True}

    if not args.prompt:
        print("Error: prompt is required (or use --interactive)")
        sys.exit(1)

    # Validate services config
    if not args.mock:
        missing = config.validate()
        if missing:
            print(f"Error: Missing required environment variables: {', '.join(missing)}")
            print("\nRequired environment variables:")
            print("  ANTHROPIC_API_KEY - Claude API key for reasoning")
            print("  FAL_API_KEY - FAL AI API key for music generation")
            print("\nOptional environment variables:")
            print("  CONTENT_AGENT_PATH - Path to Content Agent (for footage)")
            print("\nTip: Use --mock to skip API calls and test with mock data")
            sys.exit(1)

    # Resolve duration: explicit flag > extracted from prompt > default 30
    duration = args.duration
    if duration is None:
        duration = extract_duration_from_prompt(args.prompt) or 30

    # Run agent
    verbose = args.verbose or args.debug
    result = await run_agent(
        prompt=args.prompt,
        mock=args.mock,
        verbose=verbose,
        debug=args.debug,
        output_dir=args.output_dir,
        duration=duration,
        mood=args.mood,
        genre=args.genre,
        music_only=args.music_only,
        preview=args.preview,
        music_path=args.music,
    )

    return result


def main() -> None:
    """Main entry point."""
    args = parse_args()

    # Run async main
    result = asyncio.run(main_async(args))

    # Output result
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if result.get("success"):
            print("\n" + "=" * 60)
            print("TRAILER CREATED SUCCESSFULLY")
            print("=" * 60)
            print(f"\nOutput: {result.get('output_path', 'N/A')}")
            print(f"Duration: {result.get('duration', 0):.1f}s")

            if result.get("music_path"):
                print(f"Music: {result.get('music_path')}")

            if result.get("scene_count"):
                print(f"Scenes: {result.get('scene_count')}")

            print("\n" + "=" * 60)
        else:
            print("\n" + "=" * 60)
            print("TRAILER CREATION FAILED")
            print("=" * 60)
            print(f"\nError: {result.get('error', 'Unknown error')}")

            if result.get("hint"):
                print(f"Hint: {result.get('hint')}")

            if result.get("messages"):
                print("\nMessages:")
                for msg in result.get("messages", []):
                    print(f"  - {msg}")

            print("\n" + "=" * 60)
            sys.exit(1)


if __name__ == "__main__":
    main()
