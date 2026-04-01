# Trailer Editor Agent

AI-powered trailer creation that generates professional movie trailers autonomously using a music-first editing workflow.

## What It Does

The Video Editor Agent creates trailers by:

1. **Generating or analyzing music** - Creates a custom soundtrack or uses your existing track
2. **Detecting beats and structure** - Finds optimal cut points aligned to the music
3. **Planning visual content** - Decides what shots to include and when
4. **Assembling the trailer** - Combines music and visuals into a polished result

The agent uses Claude or Gemini to reason about creative decisions, making professional editing choices automatically.

## Key Features

- **Music-first workflow** - Edits are driven by the music's beats, structure, and energy
- **45+ specialized tools** - Music generation, analysis, editing, and video assembly
- **Two LLM providers** - Supports both Anthropic Claude and Google Gemini
- **Preview mode** - Rapid iteration with placeholder clips before generating real footage
- **Multimodal review** - AI watches and listens to the result to suggest improvements

## Quick Start

```bash
# Clone the repository
git clone https://github.com/user/trailer-editor.git
cd trailer-editor

# Run with preview mode (uses placeholder clips)
./run.sh --preview "A tense psychological thriller"
```

See the [Quickstart Guide](getting-started/quickstart.md) for a complete walkthrough.

## Documentation

### Getting Started

- [Installation](getting-started/installation.md) - Set up the environment and API keys
- [Quickstart](getting-started/quickstart.md) - Create your first trailer in 5 minutes
- [Configuration](getting-started/configuration.md) - All environment variables explained
- [Troubleshooting](getting-started/troubleshooting.md) - Common issues and solutions

### Guides

- [CLI Reference](guides/cli-reference.md) - Complete command line documentation
- [Choosing an LLM Provider](guides/choosing-llm-provider.md) - Anthropic vs Gemini comparison
- [Music Workflow](guides/music-workflow.md) - Understanding the music-first approach
- [Preview Mode](guides/preview-mode.md) - Rapid prototyping with placeholder clips
- [Using Existing Music](guides/using-existing-music.md) - The `--music` flag workflow

### Tools Reference

- [Tools Overview](tools/overview.md) - Understanding the tool system
- [Music Generation](tools/music-generation.md) - Creating soundtracks
- [Music Analysis](tools/music-analysis.md) - Beat detection and structure
- [Music Editing](tools/music-editing.md) - Splicing, extracting, stretching
- [Cut Point Tools](tools/cut-point-tools.md) - Finding optimal edit points
- [Audio Mixing](tools/audio-mixing.md) - Audio assembly and mixing
- [Video Assembly](tools/video-assembly.md) - Building the final trailer
- [Multimodal Tools](tools/multimodal-tools.md) - AI-powered review and QA

### Tutorials

- [Creating a Trailer from Scratch](tutorials/trailer-from-scratch.md) - Complete 60s trailer walkthrough
- [Music Editing Deep Dive](tutorials/music-editing-deep-dive.md) - Advanced audio techniques
- [Review and Iterate](tutorials/review-and-iterate.md) - Using multimodal feedback

### Concepts

- [Glossary](concepts/glossary.md) - Music and video terminology
- [Music-First Philosophy](concepts/music-first-philosophy.md) - Why music drives the edit
- [Trailer Structure](concepts/trailer-structure.md) - Acts, pacing, energy arcs
- [Beat-Sync Editing](concepts/beat-sync-editing.md) - Cutting on beats and downbeats

### Architecture

- [Architecture Overview](architecture/overview.md) - System design
- [Agent Core](architecture/agent-core.md) - How the agent works
- [Tool System](architecture/tool-system.md) - BaseTool and ToolRegistry
- [LLM Clients](architecture/llm-clients.md) - Provider abstraction

### Reference

- [CLI Cheatsheet](reference/cli-cheatsheet.md) - Quick reference card
- [Tool Index](reference/tool-index.md) - Alphabetical tool list
- [Environment Variables](reference/environment-variables.md) - Complete env var reference

### Development

- [Contributing](development/contributing.md) - How to contribute
- [Adding Tools](development/adding-tools.md) - Creating new tools
- [Adding Services](development/adding-services.md) - Creating new services

## Requirements

- Python 3.11+ (3.12 recommended)
- FFmpeg
- API keys for your chosen LLM provider and music generation service

## License

MIT License - see [LICENSE](../LICENSE) for details.
