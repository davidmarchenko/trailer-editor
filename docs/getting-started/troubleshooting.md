# Troubleshooting

Solutions to common issues when running the Trailer Editor Agent.

## Installation Issues

### "No .env file found"

**Cause:** The configuration file doesn't exist.

**Solution:**

```bash
cp .env.example .env
nano .env  # Add your API keys
```

---

### Python version mismatch

**Error:** `SyntaxError` or `ModuleNotFoundError` on startup.

**Cause:** Python version is below 3.11.

**Solution:**

```bash
# Check version
python3 --version

# Install Python 3.12 (macOS)
brew install python@3.12

# Install Python 3.12 (Ubuntu)
sudo apt install python3.12 python3.12-venv

# Delete and recreate venv
rm -rf .venv
./run.sh --help
```

---

### FFmpeg not found

**Error:** `ffmpeg: command not found` or assembly errors.

**Cause:** FFmpeg is not installed or not in PATH.

**Solution:**

```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg

# Verify
ffmpeg -version
```

---

### Permission denied running run.sh

**Error:** `Permission denied: ./run.sh`

**Solution:**

```bash
chmod +x run.sh
./run.sh --help
```

---

### Essentia installation fails

**Message:** `Essentia not available - using Librosa (works fine)`

**Cause:** Essentia has C++ dependencies that may not compile on all systems.

**Solution:** This is fine - the agent works with Librosa. No action needed.

If you want to try installing Essentia:

```bash
# macOS - install dependencies first
brew install cmake fftw eigen libyaml

# Then try pip
source .venv/bin/activate
pip install essentia
```

---

## API Errors

### "ANTHROPIC_API_KEY is required"

**Cause:** No LLM API key configured.

**Solutions:**

1. Add your Anthropic key to `.env`:
   ```bash
   ANTHROPIC_API_KEY=sk-ant-api03-...
   ```

2. Or switch to Gemini:
   ```bash
   LLM_PROVIDER=gemini
   GEMINI_API_KEY=AIza...
   ```

3. Or use mock mode for testing:
   ```bash
   ./run.sh --mock "Test trailer"
   ```

---

### Invalid API key

**Error:** `401 Unauthorized` or `Invalid API key`

**Cause:** The API key is incorrect, expired, or doesn't have required permissions.

**Solution:**

1. Verify the key is correct (no extra spaces or characters)
2. Test the key directly:
   ```bash
   # Anthropic
   curl https://api.anthropic.com/v1/messages \
     -H "x-api-key: $ANTHROPIC_API_KEY" \
     -H "anthropic-version: 2023-06-01" \
     -d '{"model":"claude-sonnet-4-20250514","max_tokens":10,"messages":[{"role":"user","content":"Hi"}]}'
   ```
3. Generate a new key from the provider's console

---

### Rate limiting (429 errors)

**Error:** `429 Too Many Requests` or `rate_limit_error`

**Cause:** Too many API requests in a short time.

**Solutions:**

1. Wait a few minutes and try again
2. Add a backup API key:
   ```bash
   ANTHROPIC_API_KEY_BACKUP=sk-ant-api03-backup...
   ```
3. Use a different API key
4. Check your usage limits on the provider's console

---

### Gemini 500 Internal Server Error

**Error:** `500 INTERNAL` from Gemini API

**Cause:** Transient server issue on Google's side.

**Solution:** The agent automatically retries with exponential backoff. If it persists:

1. Wait a few minutes and try again
2. Try a different model:
   ```bash
   GEMINI_MODEL=gemini-3-flash-preview
   ```
3. Check [Google Cloud Status](https://status.cloud.google.com/)

---

### File not in ACTIVE state (Gemini)

**Error:** `400 FAILED_PRECONDITION: File not in ACTIVE state`

**Cause:** Gemini Files API requires uploaded files to finish processing before use.

**Solution:** The agent should handle this automatically by polling for ACTIVE status. If you see this error:

1. Try running again - it may be a timeout issue
2. Check that the file isn't corrupted
3. Try a smaller or shorter audio/video file

---

## Music Analysis Errors

### "No music analysis backend available"

**Error:** `MusicAnalysisError: No backend available`

**Cause:** Neither Essentia nor Librosa is installed.

**Solution:**

```bash
source .venv/bin/activate
pip install librosa
```

---

### Empty analysis results

**Error:** Music analysis returns empty beats or sections.

**Cause:** The audio file may be too short, silent, or in an unsupported format.

**Solutions:**

1. Use a longer audio file (at least 10 seconds)
2. Ensure the file has actual audio content (not silence)
3. Convert to WAV format:
   ```bash
   ffmpeg -i input.mp3 -acodec pcm_s16le -ar 44100 output.wav
   ```

---

### Beat detection seems wrong

**Cause:** The music has complex or unusual timing that confuses the detector.

**Solutions:**

1. Try installing Essentia for more accurate detection:
   ```bash
   pip install essentia
   ```
2. Use a different music track
3. Use manual cut points instead of automatic beat detection

---

### ACE-Step cold start / timeout

**Error:** `Music generation timed out` or very slow first request.

**Cause:** ACE-Step is self-hosted and needs to load the model into GPU memory on the first request after a period of inactivity.

**Solutions:**

1. Use `music_check_available` to warm up the service before generating:
   ```
   The agent will automatically call music_check_available to verify the service is ready.
   ```

2. Increase the generation timeout:
   ```bash
   MUSIC_GENERATION_TIMEOUT=300.0  # 5 minutes for cold start
   ```

3. Keep the service warm by sending periodic health checks

---

### ACE-Step minimum duration error

**Error:** `Duration must be at least 10 seconds for ACE-Step` or unexpectedly longer output.

**Cause:** ACE-Step enforces a minimum duration of 10 seconds. Requests below this threshold are automatically raised to 10s.

**Solutions:**

1. Request at least 10 seconds of music when using ACE-Step
2. If you need shorter clips, generate 10+ seconds and use `music_extract_section` to trim

---

## Assembly Errors

### FFmpeg failure during assembly

**Error:** FFmpeg crashes or produces no output.

**Solutions:**

1. Check FFmpeg version (need 4.0+):
   ```bash
   ffmpeg -version
   ```

2. Check disk space:
   ```bash
   df -h .
   ```

3. Try with debug mode to see FFmpeg commands:
   ```bash
   ./run.sh --debug "Your prompt"
   ```

4. Check file permissions on output directory:
   ```bash
   ls -la output/
   ```

---

### Duration mismatch

**Error:** Final trailer is longer or shorter than expected.

**Cause:** Music duration doesn't match visual content.

**Solution:** This is usually handled automatically. If it persists:

1. Check the music file duration:
   ```bash
   ffprobe -i output/music/track.wav
   ```

2. Ensure the `--duration` flag matches your expectations:
   ```bash
   ./run.sh --preview --duration 30 "Your prompt"
   ```

---

### Codec errors

**Error:** `Unknown encoder` or `Codec not found`

**Cause:** FFmpeg installation is missing codecs.

**Solution:**

```bash
# macOS - reinstall with all codecs
brew reinstall ffmpeg

# Ubuntu - install full version
sudo apt install ffmpeg libavcodec-extra
```

---

## Common Mistakes

### Forgot --preview flag

**Symptom:** Agent tries to generate real footage but fails.

**Solution:** Use `--preview` for placeholder clips:

```bash
./run.sh --preview "Your prompt"
```

---

### Music path not found

**Error:** `Music not found: my_track`

**Cause:** The `--music` value doesn't match a sample or file path.

**Solutions:**

1. List available samples:
   ```bash
   ./run.sh --list-music
   ```

2. Use a full path:
   ```bash
   ./run.sh --music /full/path/to/track.mp3 "Your prompt"
   ```

3. Add files to samples directory:
   ```bash
   mkdir -p samples/music
   cp ~/Downloads/track.mp3 samples/music/
   ./run.sh --music track "Your prompt"
   ```

---

### Output directory doesn't exist

**Error:** `FileNotFoundError` or `No such file or directory`

**Solution:** The agent should create directories automatically. If not:

```bash
mkdir -p output
./run.sh --preview "Your prompt"
```

Or specify a custom directory:

```bash
./run.sh --preview -o ~/my-trailers "Your prompt"
```

---

### Agent seems stuck

**Symptoms:** No progress for several minutes, no output.

**Solutions:**

1. Press Ctrl+C to cancel
2. Run with debug mode:
   ```bash
   ./run.sh --preview --debug "Your prompt"
   ```
3. Check for rate limiting (see API Errors above)
4. Try a simpler prompt or shorter duration

---

## Getting Help

If you can't solve the issue:

1. **Run with debug mode** to capture full logs:
   ```bash
   ./run.sh --preview --debug "Your prompt" 2>&1 | tee debug.log
   ```

2. **Check the logs** for specific error messages

3. **Search existing issues** on GitHub

4. **Open a new issue** with:
   - Your command and prompt
   - The error message
   - Your OS and Python version
   - The debug log (remove any API keys first!)

---

## Related

- [Installation](installation.md) - Setup instructions
- [Configuration](configuration.md) - Environment variables
- [CLI Reference](../guides/cli-reference.md) - All command options
