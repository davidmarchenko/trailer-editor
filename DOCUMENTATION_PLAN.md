# Trailer Editor Agent - Documentation Plan

## Overview

This plan outlines a comprehensive documentation overhaul for the Video Editor Agent repository. The goal is to make the project accessible to new users, provide clear reference materials for daily use, and document the architecture for contributors.

**Current State:**
- 45+ tools across 8 categories
- 10 services with mock implementations
- 2 LLM providers (Anthropic, Gemini)
- Existing docs are scattered and incomplete
- No unified documentation structure

**Target State:**
- Single source of truth in `/docs/`
- Beginner-friendly getting started guide
- Complete tool and service reference
- Architecture documentation for contributors
- Workflow examples and tutorials

---

## Documentation Structure

```
docs/
├── index.md                          # Landing page / overview
├── getting-started/
│   ├── installation.md               # Install, setup, first run
│   ├── quickstart.md                 # 5-minute first trailer
│   ├── configuration.md              # All env vars explained
│   └── troubleshooting.md            # Common issues & fixes
│
├── guides/
│   ├── cli-reference.md              # Complete CLI documentation
│   ├── choosing-llm-provider.md      # Anthropic vs Gemini comparison
│   ├── music-workflow.md             # Music-first approach explained
│   ├── preview-mode.md               # Using placeholder clips
│   └── using-existing-music.md       # --music flag workflow
│
├── tools/
│   ├── overview.md                   # Tool system architecture
│   ├── music-generation.md           # music_generate, music_list_moods
│   ├── music-analysis.md             # music_analyze, beat detection, etc.
│   ├── music-editing.md              # splice, extract, stretch, silence
│   ├── cut-point-tools.md            # music_get_cuts and strategies
│   ├── sound-effects.md              # sfx_add_hit, whoosh, suckback, etc.
│   ├── audio-mixing.md               # music_mix_sfx, duck, layer
│   ├── video-assembly.md             # video_assemble, trim, info
│   ├── placeholder-clips.md          # placeholder_generate
│   ├── footage-generation.md         # footage_generate (Content Agent)
│   ├── multimodal-tools.md           # audio_listen, trailer_review, etc.
│   └── meta-tools.md                 # search_tools, validate_plan, get_genre_guide
│
├── services/
│   ├── overview.md                   # Service layer architecture
│   ├── music-generation-service.md   # FalMusicGenerationService
│   ├── music-analysis-service.md     # Essentia/Librosa backends
│   ├── music-editor-service.md       # MusicEditor
│   ├── audio-mixer-service.md        # AudioMixer
│   ├── assembly-service.md           # FFmpeg integration
│   ├── color-clip-generator.md       # Placeholder generation
│   ├── content-agent-manager.md      # Content Agent integration
│   └── multimodal-service.md         # Gemini media analysis
│
├── tutorials/
│   ├── trailer-from-scratch.md       # Complete 60s trailer walkthrough
│   ├── music-editing-deep-dive.md    # Advanced music editing
│   ├── sync-to-existing-track.md     # Using --music flag
│   ├── adding-sound-effects.md       # SFX layering tutorial
│   └── review-and-iterate.md         # Using multimodal review loop
│
├── concepts/
│   ├── glossary.md                   # Music/video terminology
│   ├── music-first-philosophy.md     # Why music drives the edit
│   ├── trailer-structure.md          # Acts, pacing, energy arcs
│   ├── beat-sync-editing.md          # Cutting on beats/downbeats
│   └── genre-conventions.md          # Action vs horror vs comedy
│
├── architecture/
│   ├── overview.md                   # High-level architecture
│   ├── agent-core.md                 # VideoEditorAgent internals
│   ├── tool-system.md                # BaseTool, ToolRegistry
│   ├── llm-clients.md                # Provider abstraction
│   ├── service-layer.md              # Service patterns
│   └── data-flow.md                  # Request → Response flow
│
├── reference/
│   ├── cli-cheatsheet.md             # One-page quick reference
│   ├── tool-index.md                 # Alphabetical tool list
│   ├── environment-variables.md      # Complete env var reference
│   ├── error-codes.md                # Error messages explained
│   └── api-reference.md              # Python API for programmatic use
│
├── development/
│   ├── contributing.md               # How to contribute
│   ├── testing.md                    # Running and writing tests
│   ├── adding-tools.md               # How to create new tools
│   ├── adding-services.md            # How to create new services
│   └── code-style.md                 # Code conventions
│
└── appendix/
    ├── faq.md                        # Frequently asked questions
    ├── changelog.md                  # Version history
    ├── roadmap.md                    # Future plans
    └── acknowledgments.md            # Credits and thanks
```

---

## Phase 1: Foundation (Priority: Critical)

### 1.1 Landing Page (`docs/index.md`)

**Purpose:** First impression, navigation hub

**Content:**
- One-paragraph project description
- Key features (bullet points)
- Quick install command
- Link to quickstart
- Navigation to major sections
- Badge row (Python version, license, etc.)

**Example structure:**
```markdown
# Video Editor Agent

AI-powered trailer creation that generates professional movie trailers autonomously.

## Features
- Music-first editing workflow
- 45+ specialized tools
- Supports Claude and Gemini
- Preview mode for rapid iteration

## Quick Start
[link to quickstart]

## Documentation
- Getting Started
- Tools Reference
- Tutorials
- Architecture
```

---

### 1.2 Installation Guide (`docs/getting-started/installation.md`)

**Purpose:** Get users from zero to running

**Sections:**

1. **Prerequisites**
   - Python 3.11+ (why this version)
   - FFmpeg installation (macOS, Linux, Windows)
   - Git (for cloning)

2. **Installation Methods**
   - Clone + run.sh (recommended)
   - pip install (if published)
   - Development setup

3. **API Key Setup**
   - Which keys are required vs optional
   - Where to get each key (with links)
   - How to add to .env

4. **Verification**
   - Command to verify installation
   - Expected output
   - Common issues

5. **Optional Dependencies**
   - Essentia for better beat detection
   - Content Agent for real footage

**Code examples:**
```bash
# Clone
git clone https://github.com/user/video-editor.git
cd video-editor

# Setup (creates venv, installs deps)
./run.sh --help

# Verify
./run.sh --mock "Test trailer"
```

---

### 1.3 Quickstart Guide (`docs/getting-started/quickstart.md`)

**Purpose:** First successful trailer in 5 minutes

**Sections:**

1. **Your First Trailer (30 seconds)**
   ```bash
   ./run.sh --preview --duration 30 "A mysterious thriller"
   ```

2. **Understanding the Output**
   - Where files are saved
   - What each file is
   - How to view the result

3. **Adding Music**
   ```bash
   ./run.sh --preview --music "epic_track" "Action movie"
   ```

4. **Customizing**
   - Duration flag
   - Mood and genre
   - Verbose mode

5. **Next Steps**
   - Link to full CLI reference
   - Link to tutorials

---

### 1.4 Configuration Reference (`docs/getting-started/configuration.md`)

**Purpose:** Complete environment variable documentation

**Format for each variable:**
```markdown
### ANTHROPIC_API_KEY

**Required:** Yes (if using Anthropic provider)
**Default:** None
**Example:** `sk-ant-api03-...`

The primary API key for Claude. Get one at https://console.anthropic.com

**Related:**
- ANTHROPIC_API_KEY_BACKUP - Automatic failover key
- LLM_PROVIDER - Must be "anthropic" to use this key
```

**Variables to document:**
- LLM_PROVIDER
- ANTHROPIC_API_KEY, ANTHROPIC_API_KEY_BACKUP
- GEMINI_API_KEY, GEMINI_API_KEY_BACKUP, GEMINI_MODEL
- FAL_API_KEY
- ELEVENLABS_API_KEY, ELEVENLABS_MUSIC_API_KEY
- MUSIC_OUTPUT_DIR
- MUSIC_GENERATION_TIMEOUT
- CONTENT_AGENT_PATH

---

### 1.5 Troubleshooting Guide (`docs/getting-started/troubleshooting.md`)

**Purpose:** Self-service problem solving

**Sections:**

1. **Installation Issues**
   - Python version mismatch
   - FFmpeg not found
   - Permission errors

2. **API Errors**
   - Invalid API key
   - Rate limiting
   - 500 Internal errors (Gemini)

3. **Music Analysis Errors**
   - No backend available
   - File format not supported
   - Empty analysis results

4. **Assembly Errors**
   - FFmpeg failures
   - Codec issues
   - Duration mismatches

5. **Common Mistakes**
   - Forgot --preview flag
   - Music path not found
   - Output directory doesn't exist

**Format:**
```markdown
### Error: "No music analysis backend available"

**Cause:** Neither Essentia nor Librosa is installed.

**Solution:**
```bash
pip install librosa
# or for better accuracy:
pip install essentia
```

**Prevention:** The run.sh script attempts to install these automatically.
```

---

## Phase 2: Tool Documentation (Priority: High)

### 2.1 Tool Overview (`docs/tools/overview.md`)

**Purpose:** Understand the tool system

**Sections:**

1. **What Are Tools?**
   - LLM-callable functions
   - Input schemas
   - Return formats

2. **Tool Categories**
   - Music Generation (1 tool)
   - Music Analysis (10+ tools)
   - Music Editing (5 tools)
   - Cut Point Tools (4 tools)
   - Sound Effects (5 tools)
   - Audio Mixing (5 tools)
   - Video Assembly (4 tools)
   - Placeholder (2 tools)
   - Footage (3 tools)
   - Multimodal (4 tools)
   - Meta (3 tools)

3. **Finding the Right Tool**
   - Decision tree diagram
   - Use `search_tools` to discover

4. **Tool Naming Convention**
   - `music_*` - Music operations
   - `sfx_*` - Sound effects
   - `video_*` - Video operations
   - `footage_*` - Content generation
   - `placeholder_*` - Preview clips

---

### 2.2 Tool Reference Pages

**One page per tool category. Each tool entry includes:**

```markdown
### music_analyze

**Category:** Music Analysis
**Tags:** analyze, beats, tempo, structure

**Description:**
Analyzes an audio file to extract tempo, beats, downbeats, segments, and energy curve.

**Input Schema:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| audio_path | string | Yes | Path to audio file |

**Returns:**
```json
{
  "success": true,
  "tempo": 120.5,
  "beat_count": 240,
  "downbeat_count": 60,
  "segments": [...],
  "energy_curve": [...]
}
```

**Example:**
```python
result = await tools.execute("music_analyze", {
    "audio_path": "output/music/track.wav"
})
```

**Tips:**
- Run this before any cut point tools
- Use downbeats for major cuts, beats for fast sections

**Related Tools:**
- music_get_beat_times - Get exact timestamps
- music_detect_builds - Find energy changes
```

---

### 2.3 Cut Point Tools Deep Dive (`docs/tools/cut-point-tools.md`)

**Purpose:** Explain the unified `music_get_cuts` tool and when to use each strategy

**Sections:**

1. **The Problem**
   - Too many cut point tools
   - Users don't know which to use

2. **The Solution: music_get_cuts**
   - Unified interface
   - Strategy parameter

3. **Strategies Explained**

   **strategy="narrative" (default, recommended for trailers)**
   - Fast cuts during BUILD
   - Slow cuts during CLIMAX
   - Professional "human" feel

   **strategy="pattern"**
   - Consistent beat-based cuts
   - Good for steady electronic music

   **strategy="dynamic"**
   - Adapts to rhythmic density
   - Good for complex/orchestral

   **strategy="safe"**
   - Avoids vocals and sustained notes
   - Best quality cut points

4. **Decision Guide**
   | Situation | Strategy |
   |-----------|----------|
   | Movie trailer | narrative |
   | Music video | pattern |
   | Orchestral score | dynamic |
   | Vocal track | safe |

---

## Phase 3: Tutorials (Priority: High)

### 3.1 Complete Trailer Tutorial (`docs/tutorials/trailer-from-scratch.md`)

**Purpose:** End-to-end walkthrough creating a 60-second trailer

**Outline:**

1. **Planning** (5 min read)
   - Define the concept
   - Choose mood/genre
   - Target duration

2. **Music Phase** (10 min read)
   - Generate or select music
   - Analyze the track
   - Listen with audio_listen (Gemini)
   - Choose sections

3. **Edit Phase** (10 min read)
   - Splice sections
   - Add silence for interstitials
   - Re-analyze spliced audio

4. **SFX Phase** (5 min read)
   - Generate sound effects
   - Mix onto music
   - Adjust ducking

5. **Visual Phase** (10 min read)
   - Get cut points
   - Plan shots
   - Generate placeholders

6. **Assembly Phase** (5 min read)
   - Assemble trailer
   - Review with trailer_review
   - Fix issues
   - QA check

7. **Final Result**
   - View the trailer
   - Iterate if needed

**Include:**
- Complete command examples
- Expected outputs at each step
- Common mistakes

---

### 3.2 Music Editing Tutorial (`docs/tutorials/music-editing-deep-dive.md`)

**Focus:** Advanced music editing techniques

**Topics:**
- Extracting the perfect section
- Splicing without artifacts
- When to use crossfades vs hard cuts
- Adding dramatic silence
- The "needle drop" technique
- Avoiding mid-vocal cuts

---

### 3.3 Sound Effects Tutorial (`docs/tutorials/adding-sound-effects.md`)

**Focus:** Professional SFX layering

**Topics:**
- When to use each SFX type
- The suckback → hit combo
- Ducking for clarity
- Building SFX beds
- Timing SFX to visuals

---

## Phase 4: Concepts (Priority: Medium)

### 4.1 Glossary (`docs/concepts/glossary.md`)

**Purpose:** Define music and video terminology

**Terms to define:**
- Beat vs Downbeat
- BPM / Tempo
- Phrase
- Build / Drop
- Energy curve
- Onset
- Accent
- Crossfade
- Hard cut
- Needle drop
- Suckback
- Riser
- Drone
- Ducking
- SFX bed

**Format:**
```markdown
### Downbeat

The emphasized beat in a musical measure, typically the first beat. In 4/4 time, every 4th beat is a downbeat. Major visual cuts should align with downbeats for maximum impact.

**Related:** Beat, Phrase, Measure
```

---

### 4.2 Music-First Philosophy (`docs/concepts/music-first-philosophy.md`)

**Purpose:** Explain why music drives the edit

**Topics:**
- Why not visuals-first?
- How professionals edit trailers
- Music structure = trailer structure
- Energy matching

---

### 4.3 Trailer Structure (`docs/concepts/trailer-structure.md`)

**Purpose:** Teach trailer construction theory

**Topics:**
- The 3-act structure
- Energy arcs
- Anchor points (title, "coming soon")
- Pacing by genre
- The climax placement rule

---

## Phase 5: Architecture (Priority: Medium)

### 5.1 Architecture Overview (`docs/architecture/overview.md`)

**Include:**
- Component diagram
- Data flow diagram
- Request lifecycle

### 5.2 Agent Core (`docs/architecture/agent-core.md`)

**Topics:**
- VideoEditorAgent class
- Tool execution loop
- LLM conversation management
- Success detection

### 5.3 Tool System (`docs/architecture/tool-system.md`)

**Topics:**
- BaseTool interface
- ToolRegistry
- Schema validation
- Adding custom tools

---

## Phase 6: Reference (Priority: Medium)

### 6.1 CLI Cheatsheet (`docs/reference/cli-cheatsheet.md`)

**One-page quick reference:**

```markdown
# Video Editor CLI Cheatsheet

## Basic Usage
./run.sh "prompt"                    # Create trailer
./run.sh --preview "prompt"          # Use placeholders
./run.sh --duration 60 "prompt"      # Set duration

## Music Options
--music "sample_name"                # Use sample
--music ./path/to/file.mp3           # Use local file
--mood epic                          # Set mood
--genre orchestral                   # Set genre
--music-only                         # Skip video

## Output Options
--output-dir ./my_output             # Custom output
--verbose                            # Show thinking
--debug                              # Full debug
--json                               # JSON output

## Modes
--preview                            # Placeholder clips
--interactive                        # REPL mode
--mock                               # No API calls

## Available Moods
epic, tense, melancholic, uplifting, mysterious,
action, romantic, dark, hopeful, ethereal

## Available Genres
cinematic, orchestral, electronic, ambient,
rock, hip_hop, pop, classical, hybrid
```

---

### 6.2 Tool Index (`docs/reference/tool-index.md`)

**Alphabetical list of all 45+ tools with one-line descriptions**

---

## Phase 7: Development (Priority: Low)

### 7.1 Contributing Guide (`docs/development/contributing.md`)

**Topics:**
- Code of conduct
- Issue reporting
- Pull request process
- Code review expectations

### 7.2 Adding Tools (`docs/development/adding-tools.md`)

**Step-by-step guide to creating new tools**

### 7.3 Adding Services (`docs/development/adding-services.md`)

**Step-by-step guide to creating new services**

---

## Implementation Order

### Week 1: Foundation
1. [x] Create `docs/` directory structure
2. [x] Write `docs/index.md`
3. [x] Write `docs/getting-started/installation.md`
4. [x] Write `docs/getting-started/quickstart.md`
5. [x] Write `docs/getting-started/configuration.md`
6. [x] Write `docs/getting-started/troubleshooting.md`

### Week 2: Tools
7. [x] Write `docs/tools/overview.md`
8. [x] Write `docs/tools/music-analysis.md`
9. [x] Write `docs/tools/music-editing.md`
10. [x] Write `docs/tools/cut-point-tools.md`
11. [x] Write `docs/tools/sound-effects.md`
12. [x] Write `docs/tools/audio-mixing.md`

### Week 3: More Tools + Tutorials
13. [x] Write `docs/tools/video-assembly.md`
14. [x] Write `docs/tools/multimodal-tools.md`
15. [x] Write `docs/tools/meta-tools.md`
16. [x] Write `docs/tutorials/trailer-from-scratch.md`
17. [x] Write `docs/tutorials/adding-sound-effects.md`

### Week 4: Concepts + Reference
18. [x] Write `docs/concepts/glossary.md`
19. [x] Write `docs/concepts/trailer-structure.md`
20. [x] Write `docs/reference/cli-cheatsheet.md`
21. [x] Write `docs/reference/tool-index.md`
22. [x] Write `docs/guides/cli-reference.md`

### Week 4.5: Additional Content (ADDED)
23. [x] Write `docs/concepts/music-first-philosophy.md`
24. [x] Write `docs/concepts/beat-sync-editing.md`
25. [x] Write `docs/guides/choosing-llm-provider.md`
26. [x] Write `docs/guides/preview-mode.md`
27. [x] Write `docs/guides/using-existing-music.md`
28. [x] Write `docs/tools/placeholder-tools.md`
29. [x] Write `docs/tools/music-generation.md`

### Week 5: Architecture + Development
30. [x] Write `docs/architecture/overview.md`
31. [x] Write `docs/architecture/tool-system.md`
32. [x] Write `docs/development/adding-tools.md`
33. [x] Write `docs/development/adding-services.md`

### Remaining (Optional Polish)
34. [ ] Create architecture diagrams (Mermaid/ASCII)
35. [ ] Review and cross-link all pages
36. [ ] Add navigation/sidebar (if using docs framework)

---

## Style Guide for Documentation

### Voice
- Second person ("you")
- Active voice
- Present tense
- Conversational but professional

### Formatting
- Use headers liberally (##, ###)
- Code blocks with language hints
- Tables for parameters and options
- Bullet points for lists
- Bold for emphasis, not italics

### Code Examples
- Always show complete, runnable examples
- Include expected output
- Show common variations

### Page Structure
1. Title (# heading)
2. One-paragraph overview
3. Table of contents (for long pages)
4. Main content with headers
5. Related links at bottom

### Cross-linking
- Link related concepts
- Link to glossary for terms
- Link to tutorials from reference

---

## Success Metrics

Documentation is successful when:

1. **New users** can create their first trailer in < 15 minutes
2. **Regular users** can find any tool/option in < 30 seconds
3. **Contributors** can add a new tool in < 1 hour
4. **Support questions** decrease by 50%

---

## Maintenance

### Ongoing Tasks
- Update docs when tools change
- Add examples from user feedback
- Review and update troubleshooting
- Keep CLI reference in sync

### Review Schedule
- Monthly: Check for outdated content
- Per release: Update changelog, review breaking changes
- Quarterly: User feedback review

---

## Notes

### What to Migrate
- Move content from `.docs/` to new `docs/` structure
- Update AGENTS.md to point to new docs
- Keep README.md as brief landing page

### What to Deprecate
- Old `.docs/` folder (after migration)
- Duplicate content in AGENTS.md

### Dependencies
- Consider MkDocs or Docusaurus for site generation
- Could host on GitHub Pages
