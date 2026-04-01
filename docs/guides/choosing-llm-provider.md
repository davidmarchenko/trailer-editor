# Choosing an LLM Provider

The Trailer Editor Agent supports two LLM providers: Anthropic (Claude) and Google (Gemini). This guide helps you choose the right one.

## Quick Comparison

| Feature | Anthropic (Claude) | Gemini |
|---------|-------------------|--------|
| **Reasoning quality** | Excellent | Excellent |
| **Tool use** | Native support | Native support |
| **Multimodal review** | No | Yes (audio + video) |
| **Cost** | Higher | Lower |
| **Rate limits** | Moderate | Generous |
| **Setup complexity** | Simple | Simple |

## Anthropic (Claude)

### Strengths

- **Strong reasoning:** Excellent at planning complex multi-step workflows
- **Reliable tool use:** Consistent parameter formatting and tool selection
- **Well-tested:** The agent was primarily developed with Claude

### Limitations

- **No multimodal:** Cannot use `audio_listen`, `trailer_review`, or `trailer_qa_check` tools
- **Higher cost:** More expensive per token than Gemini
- **Smaller context:** May need more careful prompt management for long sessions

### Best For

- Production use where reliability is critical
- Users who don't need multimodal review features
- Existing Anthropic API users

### Configuration

```bash
# .env
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-api03-...
ANTHROPIC_API_KEY_BACKUP=sk-ant-api03-...  # Optional but recommended
```

## Gemini

### Strengths

- **Multimodal:** Can watch video and listen to audio for review
- **Lower cost:** More affordable per token
- **Generous limits:** Higher rate limits and quotas
- **AI listening:** `audio_listen` tool lets AI describe music quality

### Limitations

- **Occasional instability:** 500 errors more common (auto-retry handles this)
- **File upload delays:** Videos need to process before analysis (2-10 seconds)

### Best For

- Users who want AI-powered trailer review
- Cost-sensitive use cases
- Experimentation and development

### Configuration

```bash
# .env
LLM_PROVIDER=gemini
GEMINI_API_KEY=AIzaSy...
GEMINI_API_KEY_BACKUP=AIzaSy...  # Optional
GEMINI_MODEL=gemini-3-pro-preview  # or gemini-3-flash-preview
```

### Model Options

| Model | Speed | Quality | Multimodal |
|-------|-------|---------|------------|
| `gemini-3-pro-preview` | Slower | Higher | Full |
| `gemini-3-flash-preview` | Faster | Good | Full |

Use `gemini-3-flash-preview` for faster iteration during development.

## Feature Availability by Provider

### Always Available (Both Providers)

- Music generation (`music_generate`)
- Music analysis (`music_analyze`, etc.)
- Music editing (`music_splice_sections`, etc.)
- Video assembly (`video_assemble`, etc.)
- Placeholder generation
- Meta tools (`search_tools`, etc.)

### Gemini Only

- `audio_listen` - AI listens to audio and provides feedback
- `video_analyze_clip` - AI watches a video clip
- `trailer_review` - AI reviews the complete trailer
- `trailer_qa_check` - AI performs quality check

With Anthropic, these tools are not available. The agent will skip review steps.

## Workflow Differences

### With Anthropic

```
1. Generate music
2. Analyze music
3. Edit music
4. Get cut points
5. Generate clips
6. Assemble trailer
7. Done (no AI review)
```

### With Gemini

```
1. Generate music
2. Analyze music
3. audio_listen → AI describes the music
4. Edit music
5. Get cut points
6. Generate clips
7. Assemble trailer
8. trailer_review → AI watches and gives feedback
9. trailer_qa_check → AI verifies quality
10. Done
```

## Cost Considerations

### Anthropic Pricing (approximate)

- Input: ~$3/million tokens
- Output: ~$15/million tokens
- Typical 30s trailer: ~$0.10-0.30

### Gemini Pricing (approximate)

- Input: ~$0.35/million tokens (Flash)
- Output: ~$1.05/million tokens (Flash)
- Typical 30s trailer: ~$0.02-0.10
- Note: Multimodal (audio/video) may cost more

**Gemini is roughly 3-5x cheaper** for typical usage.

## Reliability

### Anthropic

- Very stable API
- Rare errors
- Consistent response format

### Gemini

- Occasional 500 errors (handled by auto-retry)
- File upload requires polling for ACTIVE state
- Generally reliable once connected

The agent includes retry logic for both providers, so occasional errors are handled automatically.

## Making the Choice

### Choose Anthropic if:

- You prioritize reliability over features
- You don't need AI-powered trailer review
- You're already using Anthropic for other projects
- You need consistent, predictable behavior

### Choose Gemini if:

- You want AI to watch and review your trailers
- Cost is a significant factor
- You want the full feature set
- You're comfortable with occasional retry delays

## Switching Providers

You can switch anytime by changing `.env`:

```bash
# Switch to Gemini
LLM_PROVIDER=gemini

# Switch to Anthropic
LLM_PROVIDER=anthropic
```

No other changes needed. The agent adapts automatically.

## Using Both

For development, you might:
- Use Gemini (cheaper) for iteration
- Switch to Anthropic for final production runs

Or:
- Use Anthropic for reliable trailer creation
- Manually use Gemini for one-off reviews

## Related

- [Configuration](../getting-started/configuration.md) - All settings
- [Multimodal Tools](../tools/multimodal-tools.md) - Gemini-only tools
- [Troubleshooting](../getting-started/troubleshooting.md) - Provider-specific issues
