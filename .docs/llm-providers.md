# LLM Providers

The Video Editor Agent supports two LLM providers for reasoning and tool orchestration.

## Provider Comparison

| Feature | Gemini | Anthropic |
|---------|--------|-----------|
| **Models** | gemini-3-pro-preview, gemini-3-flash-preview | claude-sonnet-4-20250514 |
| **Multimodal Tools** | Yes | No |
| **Tool Use** | Excellent | Excellent |
| **Reasoning** | Strong | Very strong |
| **Cost** | Lower | Higher |
| **Speed** | Fast (esp. flash) | Moderate |
| **Rate Limits** | Higher | Lower |

## Configuration

### Using Gemini

```bash
# .env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-3-pro-preview  # or gemini-3-flash-preview

# Optional: backup key for automatic failover
GEMINI_API_KEY_BACKUP=backup-key
```

Get a key from: https://aistudio.google.com/apikey

### Using Anthropic

```bash
# .env
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...

# Optional: backup key for automatic failover
ANTHROPIC_API_KEY_BACKUP=sk-ant-backup
```

Get a key from: https://console.anthropic.com

---

## Gemini Features

### Multimodal Tools

When using Gemini, you get access to multimodal analysis tools:

| Tool | Description |
|------|-------------|
| `audio_listen` | AI listens to music and describes mood/structure |
| `video_analyze_clip` | AI watches video and describes content |
| `trailer_review` | AI reviews assembled trailer with feedback |
| `trailer_quality_check` | Pass/fail quality gate |

These tools upload media to Gemini and use its native audio/video understanding.

### Model Options

| Model | Best For |
|-------|----------|
| `gemini-3-pro-preview` | Complex reasoning, detailed planning |
| `gemini-3-flash-preview` | Fast iterations, simpler tasks |
| `gemini-2.5-pro-preview-05-06` | Alternative pro model |
| `gemini-2.5-flash-preview-05-20` | Alternative flash model |

### Extended Thinking

Gemini 2.5+ models support extended thinking for complex reasoning:

```python
# In code (not .env)
client = GeminiLLMClient(api_keys, thinking_budget=8192)
```

---

## Anthropic Features

### Reliable Tool Use

Anthropic Claude excels at:
- Following complex tool sequences
- Understanding tool errors and recovering
- Detailed reasoning about tool choices

### Model

Currently uses `claude-sonnet-4-20250514` for balance of capability and speed.

---

## Automatic Failover

Both providers support backup API keys for automatic failover:

```
Primary Key → Rate Limit → Switch to Backup → Continue
```

### How It Works

1. Agent starts with primary key
2. On rate limit or auth error, automatically switches to backup
3. Continues operation without interruption
4. Logs the switch for monitoring

### Configuration

```bash
# Gemini
GEMINI_API_KEY=primary-key
GEMINI_API_KEY_BACKUP=backup-key

# Anthropic
ANTHROPIC_API_KEY=primary-key
ANTHROPIC_API_KEY_BACKUP=backup-key
```

---

## Provider Selection Guide

### Choose Gemini When

- You want multimodal analysis (listen to audio, watch video)
- Cost is a primary concern
- You need higher rate limits
- Speed is important (use flash model)

### Choose Anthropic When

- You need the most reliable tool orchestration
- Complex multi-step reasoning is required
- You prefer Claude's communication style
- Multimodal tools aren't needed

---

## Code Examples

### Manual Client Creation

```python
from video_editor.llm import create_llm_client

# Gemini
client = create_llm_client(
    api_key=["primary-key", "backup-key"],
    provider="gemini"
)

# Anthropic
client = create_llm_client(
    api_key=["primary-key", "backup-key"],
    provider="anthropic"
)
```

### Checking Provider

```python
from video_editor.config import Config

config = Config.from_env()
print(f"Provider: {config.llm_provider}")
print(f"Has backup key: {len(config.get_llm_api_keys()) > 1}")
```

### Response Format

Both providers return the same format:

```python
response = client.generate(
    system_prompt="...",
    messages=[...],
    tools=[...],
    model="...",
    max_tokens=8192,
)

# Same interface regardless of provider
print(response.stop_reason)  # "end_turn", "tool_use", "max_tokens"
print(response.get_text())   # Extract text content
print(response.get_tool_uses())  # Extract tool calls
print(response.usage)        # {"input_tokens": ..., "output_tokens": ...}
```

---

## Troubleshooting

### Rate Limits

**Symptom**: "rate_limit" or "quota" errors

**Solutions**:
1. Add a backup API key
2. Use a different account
3. Wait and retry
4. Switch to flash model (faster, higher limits)

### Authentication Errors

**Symptom**: "invalid_api_key" or "authentication" errors

**Solutions**:
1. Verify key is correct in .env
2. Check key hasn't expired
3. Ensure key has required permissions

### Gemini Server Errors

**Symptom**: 500/503 errors from Gemini

**Solutions**:
1. Agent automatically retries with backoff
2. Try flash model instead of pro
3. Wait a few minutes and retry

### Tool Use Issues

**Symptom**: Model doesn't call expected tools

**Solutions**:
1. Make tool descriptions clearer
2. Use `search_tools` to verify tool availability
3. Check tool is registered in agent

---

## Environment Variables Reference

| Variable | Description | Required |
|----------|-------------|----------|
| `LLM_PROVIDER` | `gemini` or `anthropic` | No (default: anthropic) |
| `GEMINI_API_KEY` | Primary Gemini key | If using Gemini |
| `GEMINI_API_KEY_BACKUP` | Backup Gemini key | No |
| `GEMINI_MODEL` | Gemini model ID | No (default: gemini-3-pro-preview) |
| `ANTHROPIC_API_KEY` | Primary Anthropic key | If using Anthropic |
| `ANTHROPIC_API_KEY_BACKUP` | Backup Anthropic key | No |
