# Architecture Overview

This document describes the high-level architecture of the Trailer Editor Agent.

## System Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLI (main.py)                           │
│  Parses arguments, loads config, initializes agent              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    VideoEditorAgent (core.py)                   │
│  Orchestrates trailer creation, manages conversation            │
│                                                                 │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐ │
│  │ LLM Client  │  │ Tool        │  │ Progress Display        │ │
│  │ (reasoning) │  │ Registry    │  │ (user feedback)         │ │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
         │                  │
         │                  ▼
         │    ┌─────────────────────────────────────────────────┐
         │    │         Tool Layer (specialized tools)          │
         │    │                                                 │
         │    │  Music Tools    │  Assembly Tools  │  Meta Tools│
         │    │  Footage        │  Multimodal      │  Placeholder│
         │    └─────────────────────────────────────────────────┘
         │                  │
         ▼                  ▼
┌─────────────────┐  ┌─────────────────────────────────────────────┐
│   LLM Provider  │  │              Service Layer                  │
│                 │  │                                             │
│  ┌───────────┐  │  │  MusicGenerationService  │  MusicEditor    │
│  │ Anthropic │  │  │  (ElevenLabs/FAL/        │                 │
│  │  (Claude) │  │  │   ACE-Step)              │                 │
│  └───────────┘  │  │  MusicAnalysisService    │  AudioMixer     │
│                 │  │  AssemblyService         │  ColorClipGen   │
│  ┌───────────┐  │  │  MultimodalService       │  ContentAgent   │
│  │  Gemini   │  │  │                                             │
│  │           │  │  └─────────────────────────────────────────────┘
│  └───────────┘  │                  │
└─────────────────┘                  ▼
                    ┌─────────────────────────────────────────────┐
                    │           External Services                 │
                    │                                             │
                    │  FAL/ElevenLabs/ │  FFmpeg  │  Gemini Files │
                    │  ACE-Step        │          │               │
                    │  Content Agent   │  Essentia/Librosa        │
                    └─────────────────────────────────────────────┘
```

## Components

### CLI Layer

**File:** `video_editor/main.py`

The entry point for the application. Responsibilities:
- Parse command line arguments
- Load configuration from environment
- Initialize the agent
- Handle output formatting (JSON, human-readable)

### Agent Core

**File:** `video_editor/agent/core.py`

The central orchestrator. Responsibilities:
- Manage LLM conversation
- Execute tool calls
- Track progress
- Detect success/failure

Key class: `VideoEditorAgent`

### LLM Clients

**File:** `video_editor/llm/clients.py`

Provider-agnostic interface to language models. Responsibilities:
- Abstract Anthropic and Gemini APIs
- Handle API key rotation
- Implement retry logic
- Format tool calls/results

Key classes: `AnthropicClient`, `GeminiClient`

### Tool Layer

**Files:** `video_editor/tools/*.py`

Specialized tools organized by category. Each tool:
- Inherits from `BaseTool`
- Defines name, description, input schema
- Implements async `execute()` method
- Returns structured results

Key class: `BaseTool`, `ToolRegistry`

### Service Layer

**Files:** `video_editor/services/*.py`

Backend implementations for tool functionality:
- `MusicGenerationService` - Music generation (ElevenLabs/FAL/ACE-Step)
- `MusicAnalysisService` - Essentia/Librosa analysis
- `MusicEditor` - Audio editing operations
- `AudioMixer` - Mixing and layering
- `AssemblyService` - FFmpeg video assembly
- `MultimodalService` - Gemini media analysis
- `ColorClipGenerator` - Placeholder clip creation
- `ContentAgentManager` - Content Agent integration

### External Services

Third-party dependencies:
- **FAL/ElevenLabs/ACE-Step** - Music generation backends
- **FFmpeg** - Video/audio processing
- **Essentia/Librosa** - Music analysis libraries
- **Gemini Files API** - Media upload and analysis
- **Content Agent** - Video footage generation

## Data Flow

### Request Flow

```
User Input (CLI)
      │
      ▼
Config.from_env() ──► Environment Variables
      │
      ▼
VideoEditorAgent.create_trailer(brief)
      │
      ▼
LLM generates plan + tool calls
      │
      ▼
┌─────────────────────────────┐
│     Tool Execution Loop     │◄────────────┐
│                             │             │
│  1. Parse tool call         │             │
│  2. Validate parameters     │             │
│  3. Execute tool            │             │
│  4. Return result to LLM    │             │
│                             │             │
└─────────────────────────────┘             │
      │                                     │
      │ (LLM decides next action)           │
      └─────────────────────────────────────┘
      │
      ▼
Success detection (trailer file exists)
      │
      ▼
Return TrailerResult
```

### Tool Execution Flow

```
Tool Call from LLM
      │
      ▼
ToolRegistry.execute(name, params)
      │
      ▼
Tool.execute(**params)
      │
      ▼
Service method (e.g., MusicEditor.splice())
      │
      ▼
External operation (FFmpeg, API call, etc.)
      │
      ▼
Result dict {success: bool, ...data}
      │
      ▼
JSON serialization back to LLM
```

## Key Design Decisions

### 1. LLM-Driven Orchestration

The LLM decides which tools to call and in what order. This allows:
- Flexible workflows
- Creative decision-making
- Error recovery and adaptation

The agent doesn't hard-code tool sequences - it reasons about what to do next.

### 2. Tool Abstraction

All capabilities are exposed as tools with:
- Consistent interface (`BaseTool`)
- Self-describing schemas
- Structured input/output

This allows the LLM to discover and use tools without hard-coded knowledge.

### 3. Service Separation

Tools are thin wrappers around services:
- Tools handle LLM interface (schema, error formatting)
- Services handle implementation (API calls, file operations)

This separation allows:
- Testing services independently
- Swapping implementations (e.g., mock services)
- Reusing services across tools

### 4. Provider Abstraction

LLM clients share a common interface:
- `generate()` method with tools support
- `LLMResponse` result type
- Automatic retry and failover

This allows switching between Anthropic and Gemini without changing agent code.

### 5. Async Throughout

All I/O operations are async:
- Tool execution
- Service calls
- LLM requests

This enables:
- Non-blocking operations
- Potential parallelization
- Responsive UI

## Configuration

Configuration flows through:

```
.env file
    │
    ▼
Environment variables
    │
    ▼
Config.from_env()
    │
    ▼
Config dataclass
    │
    ▼
Service initialization
```

Key configuration:
- `LLM_PROVIDER` - Which LLM to use
- `*_API_KEY` - API keys for services
- `CONTENT_AGENT_PATH` - Optional footage generation

## Error Handling

Errors are handled at multiple levels:

1. **Tool level:** Return `{success: false, error: "...", hint: "..."}`
2. **Service level:** Raise typed exceptions (e.g., `MusicAnalysisError`)
3. **Agent level:** Catch exceptions, format for LLM
4. **LLM level:** Reason about errors, retry or adapt

The LLM sees error messages and can decide how to proceed (retry, skip, try alternative).

## File Structure

```
video_editor/
├── __init__.py
├── __main__.py          # Entry point
├── main.py              # CLI and argument parsing
├── config.py            # Configuration dataclass
│
├── agent/
│   ├── core.py          # VideoEditorAgent
│   ├── prompts.py       # System prompts
│   └── progress.py      # Progress display
│
├── llm/
│   ├── __init__.py
│   └── clients.py       # LLM client implementations
│
├── models/
│   ├── music.py         # Music data models
│   └── video.py         # Video data models
│
├── services/
│   ├── __init__.py
│   ├── music_generation_service.py
│   ├── music_analysis_service.py
│   ├── music_editor.py
│   ├── audio_mixer.py
│   ├── assembly_service.py
│   ├── multimodal_service.py
│   ├── color_clip_generator.py
│   └── content_agent_manager.py
│
└── tools/
    ├── __init__.py
    ├── base.py          # BaseTool, ToolRegistry
    ├── music_tools.py   # 34 music/sfx tools
    ├── assembly_tools.py
    ├── placeholder_tools.py
    ├── content_agent_tools.py
    ├── multimodal_tools.py
    └── meta_tools.py
```

## Related

- [Tool System](tool-system.md) - How tools work
- [LLM Clients](llm-clients.md) - Provider implementations
- [Adding Tools](../development/adding-tools.md) - Creating new tools
