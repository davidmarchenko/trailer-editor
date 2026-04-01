# Using Existing Music

Instead of generating music, you can use your own tracks with the `--music` flag.

## Basic Usage

```bash
./run.sh --music "track_name" "Your trailer prompt"
```

The `--music` flag accepts:
- Sample names (from `samples/music/`)
- File paths
- URLs

## Using Sample Music

### Add Music to Samples

```bash
# Create the samples directory
mkdir -p samples/music

# Add your music files
cp ~/Downloads/epic_theme.mp3 samples/music/
cp ~/Downloads/dark_ambient.wav samples/music/
```

### List Available Samples

```bash
./run.sh --list-music
```

Output:
```
📁 Sample Music Directory:
   /path/to/trailer-editor/samples/music

🎵 Available samples:
   - dark_ambient
   - epic_theme

Usage: ./run.sh --music epic_theme "Your trailer prompt"
```

### Use a Sample

```bash
# Just the name, no extension needed
./run.sh --preview --music epic_theme "Action trailer"
```

The agent will find `epic_theme.mp3` or `epic_theme.wav` in the samples folder.

## Using File Paths

```bash
# Absolute path
./run.sh --preview --music /Users/me/Music/soundtrack.mp3 "Drama trailer"

# Relative path
./run.sh --preview --music ./my_music/track.wav "Thriller"
```

### Supported Formats

- MP3 (`.mp3`)
- WAV (`.wav`)
- M4A (`.m4a`)
- AAC (`.aac`)
- FLAC (`.flac`)
- OGG (`.ogg`)

## Using URLs

```bash
# Direct link to audio file
./run.sh --preview --music "https://my-site.example.com/music/track.mp3" "Trailer"
```

The file will be downloaded to the output directory before processing.

## What Happens With Existing Music

When you provide existing music:

1. **Generation skipped:** The `music_generate` step is bypassed
2. **Analysis runs:** The track is analyzed for tempo, beats, structure
3. **Editing available:** You can still splice, add silence, etc.
4. **Assembly:** Visuals are cut to your music's beats

## Workflow Example

### Step 1: Add Your Music

```bash
cp ~/Downloads/my_epic_track.wav samples/music/
```

### Step 2: Create Preview

```bash
./run.sh --preview --music my_epic_track "Fantasy adventure trailer"
```

### Step 3: Review

The agent will:
- Analyze your track's tempo and structure
- Find optimal cut points
- Create a placeholder trailer

### Step 4: Full Generation

```bash
./run.sh --music my_epic_track "Fantasy adventure trailer"
```

## Editing Existing Music

Even with your own music, the agent can edit it:

### Automatic Editing

If your track is longer than the target duration, the agent may:
- Extract the best section
- Splice intro + climax together
- Trim to fit

### Manual Control

Use music-only mode to see what the agent does:

```bash
./run.sh --music-only --music my_track "30 second trailer"
```

This shows the music editing process without generating video.

## Combining with Mood/Genre

The mood and genre flags affect pacing choices even when using existing music:

```bash
# Your music with horror pacing
./run.sh --preview --music my_ambient_track --mood dark "Horror trailer"

# Same music with action pacing
./run.sh --preview --music my_ambient_track --mood action "Action trailer"
```

## Tips

### Match Duration

For best results, use music close to your target duration:
- 30s trailer → 25-35s track works well
- 60s trailer → 50-70s track works well

The agent can trim/splice, but starting close is easier.

### Quality Matters

- Use high-quality audio (320kbps MP3 or WAV)
- Avoid tracks with vocals unless intentional
- Instrumental works best for trailers

### Clear Structure

Tracks with clear structure work best:
- Defined intro, build, climax
- Obvious energy changes
- Strong beats for cutting

### Test First

Always test with preview mode:

```bash
./run.sh --preview --music my_track "Test" --duration 30
```

## Common Issues

### "Music not found"

```
Error: Music not found: my_track
```

**Solutions:**
1. Check the file exists
2. Use full path: `--music /full/path/to/track.mp3`
3. Check file extension matches
4. Run `--list-music` to see available samples

### Track Too Long

The agent will attempt to:
1. Extract the best section
2. Splice if needed
3. Trim to duration

If results are poor, try providing a pre-edited track.

### Track Too Short

If your track is shorter than target duration:
- The agent may loop or extend
- Consider providing a longer track
- Reduce target duration with `--duration`

### Beat Detection Issues

If cuts feel wrong:
- The track may have unusual timing
- Try a track with clearer beats
- Consider electronic/orchestral which analyze better

## Example Commands

```bash
# Sample music
./run.sh --preview --music epic_theme "Action movie"

# Local file
./run.sh --preview --music ./tracks/tense.mp3 "Thriller"

# With specific duration
./run.sh --preview --music my_track --duration 45 "Drama"

# Music editing only
./run.sh --music-only --music long_track --duration 30 "Create 30s edit"

# Full production
./run.sh --music my_final_track "Release trailer"
```

## Related

- [CLI Reference](cli-reference.md) - All flags
- [Music Editing Tools](../tools/music-editing.md) - How editing works
- [Quickstart](../getting-started/quickstart.md) - Getting started
