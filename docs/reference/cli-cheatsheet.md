# CLI Cheatsheet

Quick reference for command line usage.

## Basic Usage

```bash
./run.sh "prompt"                        # Create trailer
./run.sh --preview "prompt"              # Use placeholder clips
./run.sh --duration 60 "prompt"          # Set duration (seconds)
./run.sh --mock "prompt"                 # Test without API calls
```

## Music Options

```bash
--music "sample_name"                    # Use sample from samples/music/
--music ./path/to/file.mp3               # Use local file
--music https://my-site.example.com/track.mp3  # Download from URL
--mood epic                              # Set mood
--genre orchestral                       # Set genre
--music-only                             # Skip video, music only
--list-music                             # List available samples
```

## Output Options

```bash
-o ./my_output                           # Custom output directory
--output-dir ./my_output                 # Same as above
--verbose                                # Show tool calls
--debug                                  # Full LLM output + debug logs
--json                                   # Output result as JSON
```

## Modes

```bash
--preview                                # Use placeholder clips (fast)
--interactive                            # REPL mode for exploration
--mock                                   # No API calls (testing)
```

## Available Moods

```
epic        tense       melancholic    uplifting    mysterious
action      romantic    dark           hopeful      ethereal
```

## Available Genres

```
cinematic   orchestral  electronic     ambient      rock
hip_hop     pop         classical      hybrid
```

## Examples

```bash
# Quick test with placeholders
./run.sh --preview "Action thriller" --duration 15

# Full trailer with specific music
./run.sh --mood tense --genre orchestral "Psychological horror"

# Use existing music
./run.sh --preview --music epic_theme "Fantasy adventure"

# Debug mode to see agent thinking
./run.sh --preview --debug "Sci-fi epic"

# Music editing only (no video)
./run.sh --music-only --duration 45 "Epic orchestral build"

# Interactive exploration
./run.sh --interactive
```

## Output Files

```
output/
├── trailer.mp4              # Final trailer
├── music/
│   ├── generated_track.wav  # Original music
│   ├── spliced.wav          # Edited music (if any)
│   └── mixed_final.wav      # Final audio mix
└── project_*/
    └── clips/               # Placeholder clips (cleaned up after)
```

## Environment Variables

```bash
LLM_PROVIDER=anthropic       # or "gemini"
ANTHROPIC_API_KEY=...        # Claude API key
GEMINI_API_KEY=...           # Gemini API key
FAL_API_KEY=...              # Music generation
CONTENT_AGENT_PATH=...       # For real footage
```

## Troubleshooting

```bash
# Check if setup is correct
./run.sh --mock "test"

# See what's happening
./run.sh --preview --debug "prompt"

# List available music samples
./run.sh --list-music
```
