# Preview Mode Guide

Preview mode uses placeholder clips (colored rectangles with text labels) instead of real video footage. This enables rapid iteration and testing without waiting for footage generation.

## What is Preview Mode?

```bash
./run.sh --preview "Your trailer prompt"
```

In preview mode:
- **Music:** Fully generated and processed (real audio)
- **Video clips:** Colored rectangles with shot descriptions (placeholders)
- **Final output:** Playable .mp4 with real audio, placeholder visuals

## Why Use Preview Mode?

### Speed

Real footage generation can be slow. Preview mode lets you:
- Test the full pipeline in minutes
- Iterate on music and pacing quickly
- Verify cut points and timing
- Check audio mixing

### No Content Agent Required

Preview mode works without Content Agent setup:
- No additional dependencies
- No extra API keys
- Works out of the box

### Cost Savings

During development and testing:
- No footage generation costs
- Test music generation workflow
- Validate before committing to full generation

## What Placeholders Look Like

Each placeholder clip is a colored rectangle with:

```
┌─────────────────────────────────────────┐
│                                         │
│     [COLOR BASED ON SHOT TYPE]          │
│                                         │
│     "Wide shot - city skyline"          │
│                                         │
│     Shot 1/12                           │
│                                         │
└─────────────────────────────────────────┘
```

### Color Coding

Colors indicate shot types:
- **Blue** - Establishing/wide shots
- **Green** - Character/medium shots
- **Red** - Action/intense shots
- **Purple** - Emotional/dramatic shots
- **Orange** - Transition shots
- **Gray** - Title cards/text

### Information Displayed

- Shot description (from cut point planning)
- Shot number in sequence
- Duration indicator

## Using Preview Mode Effectively

### Workflow

1. **Create preview trailer:**
   ```bash
   ./run.sh --preview --mood tense "Psychological thriller"
   ```

2. **Review the result:**
   - Watch the video with placeholder visuals
   - Listen to the audio
   - Note timing and pacing

3. **Iterate:**
   - Adjust mood/genre
   - Try different duration
   - Modify prompt for different pacing

4. **When satisfied, create full trailer:**
   ```bash
   ./run.sh --mood tense "Psychological thriller"
   ```

### Preview + Verbose

See the agent's decisions:

```bash
./run.sh --preview --verbose "Your prompt"
```

### Preview + Debug

Full debugging output:

```bash
./run.sh --preview --debug "Your prompt"
```

## Placeholder Clips

### Single Placeholder

```json
{
  "tool": "placeholder_generate",
  "description": "Wide establishing shot of city at night",
  "duration": 3.5,
  "color": "blue"
}
```

### Batch Generation

```json
{
  "tool": "placeholder_generate_batch",
  "descriptions": [
    "Wide shot - city skyline",
    "Medium - protagonist walking",
    "Close-up - worried expression"
  ],
  "durations": [3.0, 2.5, 2.0]
}
```

## Output Files

```
output/
├── trailer.mp4              # Final trailer with placeholders
├── music/
│   ├── generated_track.wav  # Full music track
│   ├── spliced.wav          # Edited music
│   └── mixed_final.wav      # Final audio mix
└── project_*/
    └── clips/               # Placeholder clips (auto-cleaned)
```

### Automatic Cleanup

After successful trailer creation, placeholder clips are automatically deleted to save disk space. The final `trailer.mp4` contains all the embedded video.

## Comparing Preview vs Full

| Aspect | Preview Mode | Full Mode |
|--------|--------------|-----------|
| Music | Real generated | Real generated |
| Video | Colored placeholders | Generated footage |
| Speed | Fast (seconds) | Slow (minutes) |
| Cost | Music generation only | Music + footage |
| Requirements | Basic setup | Content Agent |

## Use Cases

### Testing Music Generation

```bash
# Try different moods quickly
./run.sh --preview --mood epic "Fantasy adventure"
./run.sh --preview --mood tense "Horror film"
./run.sh --preview --mood uplifting "Family comedy"
```

### Validating Timing

```bash
# Check if 45 seconds works
./run.sh --preview --duration 45 "Action movie"
```

### Trying Existing Music

```bash
# Test with your own track
./run.sh --preview --music ./my_song.mp3 "Custom trailer"
```

### Developing the Agent

When working on the codebase:
```bash
./run.sh --preview --debug "Test prompt"
```

## Limitations

### What Placeholders Don't Show

- Actual visual content
- Motion and camera movement
- Scene composition
- Visual transitions

### When to Use Full Mode

- Final production output
- Evaluating visual quality
- Client presentations
- Content verification

## Tips

### Quick Iteration Cycle

```bash
# Fast testing loop
./run.sh --preview -d 15 "Quick test"  # 15 seconds
# Review, adjust, repeat
```

### Compare Multiple Versions

```bash
# Create variations
./run.sh --preview -o output/v1 --mood tense "Thriller"
./run.sh --preview -o output/v2 --mood dark "Thriller"
# Compare the audio tracks
```

### Save Good Configs

When you find settings that work:
```bash
# Document what worked
echo "mood=tense, genre=orchestral, duration=30" > output/config.txt
```

## Related

- [Quickstart](../getting-started/quickstart.md) - Getting started with preview
- [CLI Reference](cli-reference.md) - All command options
- [Placeholder Tools](../tools/placeholder-tools.md) - Tool details
