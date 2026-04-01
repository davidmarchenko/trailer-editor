# Configuration

All settings are configured through environment variables in the `.env` file. This guide documents every available option.

## Creating the Configuration File

```bash
# Create from template
cp .env.example .env

# Edit with your values
nano .env
```

## LLM Provider Selection

### LLM_PROVIDER

**Required:** Yes
**Default:** `anthropic`
**Values:** `anthropic`, `gemini`

Selects which LLM powers the agent's reasoning.

```bash
LLM_PROVIDER=anthropic
```

**Comparison:**

| Feature | Anthropic (Claude) | Gemini |
|---------|-------------------|--------|
| Reasoning | Excellent | Excellent |
| Tool use | Native support | Native support |
| Multimodal | Text only | Audio + Video analysis |
| Cost | Higher | Lower |

**Recommendation:** Use Gemini if you want the agent to watch and listen to the trailer for review. Use Anthropic for reliable reasoning without multimodal features.

---

## Anthropic Configuration

### ANTHROPIC_API_KEY

**Required:** Yes (if `LLM_PROVIDER=anthropic`)
**Default:** None
**Example:** `sk-ant-api03-...`

Your primary Anthropic API key. Get one from [console.anthropic.com](https://console.anthropic.com).

```bash
ANTHROPIC_API_KEY=sk-ant-api03-your-key-here
```

### ANTHROPIC_API_KEY_BACKUP

**Required:** No
**Default:** None
**Example:** `sk-ant-api03-...`

Backup API key used automatically if the primary key fails (rate limits, errors).

```bash
ANTHROPIC_API_KEY_BACKUP=sk-ant-api03-backup-key-here
```

**Tip:** Using a backup key improves reliability, especially during long trailer creation sessions.

---

## Google Gemini Configuration

### GEMINI_API_KEY

**Required:** Yes (if `LLM_PROVIDER=gemini`)
**Default:** None
**Example:** `AIza...`

Your Gemini API key. Get one from [aistudio.google.com/apikey](https://aistudio.google.com/apikey).

```bash
GEMINI_API_KEY=AIzaSy...your-key-here
```

**Alternative:** You can also use `GOOGLE_API_KEY` - both work.

### GEMINI_API_KEY_BACKUP

**Required:** No
**Default:** None

Backup key for automatic failover.

```bash
GEMINI_API_KEY_BACKUP=AIzaSy...backup-key-here
```

### GEMINI_MODEL

**Required:** No
**Default:** `gemini-3-pro-preview`
**Values:** `gemini-3-pro-preview`, `gemini-3-flash-preview`

Which Gemini model to use.

```bash
GEMINI_MODEL=gemini-3-pro-preview
```

**Model comparison:**

| Model | Speed | Quality | Cost | Multimodal |
|-------|-------|---------|------|------------|
| gemini-3-pro-preview | Slower | Higher | Higher | Full |
| gemini-3-flash-preview | Faster | Good | Lower | Full |

---

## Music Generation

### FAL_API_KEY

**Required:** Yes (for music generation)
**Default:** None

API key for FAL, which provides access to ElevenLabs music generation.

```bash
FAL_API_KEY=your-fal-key-here
```

Get one from [fal.ai](https://fal.ai).

### ELEVENLABS_API_KEY

**Required:** No (alternative to FAL)
**Default:** None

Direct ElevenLabs API key. Only needed if not using FAL.

```bash
ELEVENLABS_API_KEY=your-elevenlabs-key
```

### ELEVENLABS_MUSIC_API_KEY

**Required:** No
**Default:** None

Separate key specifically for ElevenLabs music features.

```bash
ELEVENLABS_MUSIC_API_KEY=your-music-key
```

### ACE-Step (Self-Hosted)

#### ACE_STEP_SERVICE_URL

**Required:** Yes (for ACE-Step backend)
**Default:** None
**Example:** `http://localhost:8000`

URL of the self-hosted ACE-Step music generation service.

```bash
ACE_STEP_SERVICE_URL=http://localhost:8000
```

#### ACE_STEP_API_KEY

**Required:** No
**Default:** None

Optional API key for authenticating with the ACE-Step service.

```bash
ACE_STEP_API_KEY=your-ace-step-key
```

### Backend Selection Priority

The agent initializes music generation backends in this priority order:

1. **FAL** — if `FAL_API_KEY` is set
2. **ElevenLabs** — if `ELEVENLABS_API_KEY` or `ELEVENLABS_MUSIC_API_KEY` is set
3. **ACE-Step** — if `ACE_STEP_SERVICE_URL` is set

If only one backend is configured, it is used directly. When multiple backends are configured, the agent wraps them with automatic fallback: if the primary backend fails, the request is retried on the next backend in priority order. Configure multiple backends for higher reliability.

---

## Content Agent Integration

### CONTENT_AGENT_PATH

**Required:** No
**Default:** None
**Example:** `../Content Agent`

Path to the Content Agent installation for generating real video footage.

```bash
CONTENT_AGENT_PATH=../Content Agent
```

Without this, use `--preview` mode for placeholder clips.

**Setup:**

```bash
# Clone Content Agent next to Video Editor
cd ..
git clone https://github.com/user/content-agent.git "Content Agent"
```

---

## Output Settings

### MUSIC_OUTPUT_DIR

**Required:** No
**Default:** `./output/music`

Directory where generated music files are saved.

```bash
MUSIC_OUTPUT_DIR=./output/music
```

### MUSIC_GENERATION_TIMEOUT

**Required:** No
**Default:** `120.0`

Maximum time (seconds) to wait for music generation requests.

```bash
MUSIC_GENERATION_TIMEOUT=120.0
```

Increase this if you experience timeouts on longer tracks:

```bash
MUSIC_GENERATION_TIMEOUT=300.0  # 5 minutes
```

---

## Complete Example

Here's a complete `.env` file using Gemini:

```bash
# LLM Provider
LLM_PROVIDER=gemini

# Gemini (with backup)
GEMINI_API_KEY=AIzaSy...your-key
GEMINI_API_KEY_BACKUP=AIzaSy...backup-key
GEMINI_MODEL=gemini-3-pro-preview

# Music Generation (FAL backend)
FAL_API_KEY=your-fal-key

# Content Agent (optional)
CONTENT_AGENT_PATH=../Content Agent

# Output
MUSIC_OUTPUT_DIR=./output/music
MUSIC_GENERATION_TIMEOUT=180.0
```

Here's a complete `.env` file using ACE-Step for music:

```bash
# LLM Provider
LLM_PROVIDER=gemini

# Gemini
GEMINI_API_KEY=AIzaSy...your-key

# Music Generation (ACE-Step backend — highest priority)
ACE_STEP_SERVICE_URL=http://localhost:8000
ACE_STEP_API_KEY=your-ace-step-key

# Content Agent (optional)
CONTENT_AGENT_PATH=../Content Agent
```

Here's a complete `.env` file using Anthropic:

```bash
# LLM Provider
LLM_PROVIDER=anthropic

# Anthropic (with backup)
ANTHROPIC_API_KEY=sk-ant-api03-...your-key
ANTHROPIC_API_KEY_BACKUP=sk-ant-api03-...backup-key

# Music Generation
FAL_API_KEY=your-fal-key

# Content Agent (optional)
CONTENT_AGENT_PATH=../Content Agent
```

---

## Environment Variable Precedence

Variables are loaded in this order (later overrides earlier):

1. System environment variables
2. `.env` file in the project root
3. Command-line overrides (where supported)

The `run.sh` script loads `.env` automatically:

```bash
# .env is loaded before running
./run.sh "Your prompt"

# System env vars override .env
GEMINI_MODEL=gemini-3-flash-preview ./run.sh "Your prompt"
```

---

## Validating Configuration

Test your configuration without making API calls:

```bash
./run.sh --mock "Test"
```

If configuration is missing, you'll see:

```
Error: Missing required environment variables: ANTHROPIC_API_KEY

Required environment variables:
  ANTHROPIC_API_KEY - Claude API key for reasoning
  FAL_API_KEY - FAL AI API key for music generation
```

---

## Security Notes

**Never commit `.env` to version control.** The `.gitignore` file excludes it by default.

```bash
# Check that .env is ignored
git status
# Should NOT show .env as an untracked file
```

**Keep backup keys separate.** If your primary key is compromised, having a separate backup reduces risk.

**Rotate keys periodically.** Update your API keys every few months for security.

---

## Related

- [Installation](installation.md) - Initial setup
- [Troubleshooting](troubleshooting.md) - Common configuration issues
- [Environment Variables Reference](../reference/environment-variables.md) - Quick reference table
