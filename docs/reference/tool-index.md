# Tool Index

Alphabetical list of all tools with brief descriptions.

## Quick Reference

| Tool | Category | Purpose |
|------|----------|---------|
| `audio_listen` | Multimodal | AI listens to audio and provides feedback |
| `footage_check_available` | Footage | Check if Content Agent is configured |
| `footage_generate` | Footage | Generate a single video clip |
| `footage_generate_batch` | Footage | Generate multiple video clips |
| `music_analyze` | Analysis | Analyze tempo, beats, structure, energy |
| `music_check_available` | Generation | Check music service availability |
| `music_delay_start` | Editing | Add silence before music (needle drop) |
| `music_detect_accents` | Analysis | Find accented/emphasized beats |
| `music_detect_builds` | Analysis | Find build-ups and drops |
| `music_detect_impacts` | Analysis | Find impact moments in the music |
| `music_detect_onsets` | Analysis | Detect note/sound onsets |
| `music_detect_rhythm_changes` | Analysis | Find tempo/rhythm changes |
| `music_detect_vocals` | Analysis | Detect vocal activity regions |
| `music_duck_at` | Mixing | Lower music volume at specific times |
| `music_extract_section` | Editing | Extract a portion of audio |
| `music_find_similar` | Analysis | Find similar sections in a track |
| `music_generate` | Generation | Create music (ElevenLabs/FAL/ACE-Step) |
| `music_get_beat_times` | Analysis | Get exact beat timestamps |
| `music_get_cut_pattern` | Cut Points | Get beat-pattern-based cut points |
| `music_get_cut_points` | Cut Points | Get simple beat-aligned cut points |
| `music_get_cuts` | Cut Points | Unified cut point tool (recommended) |
| `music_get_dynamic_cuts` | Cut Points | Get energy-adaptive cut points |
| `music_get_dynamics` | Analysis | Get loudness/dynamics curve |
| `music_get_mood` | Analysis | Analyze emotional mood of music |
| `music_get_phrases` | Analysis | Get musical phrase boundaries |
| `music_insert_silence` | Editing | Insert silence at a position |
| `music_layer_tracks` | Mixing | Blend multiple audio tracks |
| `music_list_options` | Generation | List available moods and genres |
| `music_mix_sfx` | Mixing | Combine music with sound effects |
| `music_safe_cuts` | Cut Points | Get cut points avoiding vocals |
| `music_splice_sections` | Editing | Combine multiple audio sections |
| `music_sync_shots` | Cut Points | Map shot descriptions to cut points |
| `music_time_stretch` | Editing | Change tempo without pitch change |
| `placeholder_generate` | Placeholder | Generate a single placeholder clip |
| `placeholder_generate_batch` | Placeholder | Generate multiple placeholder clips |
| `search_tools` | Meta | Search for tools by keyword |
| `trailer_qa_check` | Multimodal | Pass/fail quality check on trailer |
| `trailer_review` | Multimodal | AI watches trailer and gives feedback |
| `validate_plan` | Meta | Validate an editing plan |
| `video_analyze_clip` | Multimodal | AI analyzes a video clip |
| `video_assemble` | Assembly | Assemble clips into final trailer |
| `video_get_duration` | Assembly | Get duration of a video file |
| `video_get_info` | Assembly | Get detailed video file info |
| `video_trim` | Assembly | Trim a video to specific duration |

---

## By Category

### Music Generation (3)

| Tool | Description |
|------|-------------|
| `music_generate` | Generate instrumental music with specified mood, genre, and duration |
| `music_check_available` | Check whether the music generation service is reachable and ready |
| `music_list_options` | List available moods and genres for music generation |

### Music Analysis (12)

| Tool | Description |
|------|-------------|
| `music_analyze` | Full analysis: tempo, beats, downbeats, segments, energy curve |
| `music_get_beat_times` | Get exact timestamps of all beats |
| `music_get_phrases` | Get musical phrase/section boundaries |
| `music_detect_vocals` | Detect regions with vocal activity |
| `music_find_similar` | Find sections similar to a reference section |
| `music_detect_impacts` | Find high-energy impact moments |
| `music_detect_builds` | Find build-ups (increasing energy) and drops |
| `music_get_dynamics` | Get loudness curve over time |
| `music_get_mood` | Analyze emotional characteristics |
| `music_detect_rhythm_changes` | Find tempo or rhythm pattern changes |
| `music_detect_onsets` | Detect individual note/sound onsets |
| `music_detect_accents` | Find accented/emphasized beats |

### Music Editing (5)

| Tool | Description |
|------|-------------|
| `music_extract_section` | Extract a time range from audio |
| `music_splice_sections` | Combine multiple sections into one track |
| `music_insert_silence` | Insert silence at a specific position |
| `music_delay_start` | Add silence before music starts (needle drop) |
| `music_time_stretch` | Change tempo without affecting pitch |

### Cut Point Tools (5)

| Tool | Description |
|------|-------------|
| `music_get_cuts` | **Recommended** - Unified interface with strategy selection |
| `music_get_cut_points` | Simple beat-aligned cut points |
| `music_get_dynamic_cuts` | Cut points adapted to energy level |
| `music_get_cut_pattern` | Cut points based on beat patterns |
| `music_safe_cuts` | Cut points that avoid vocals and sustained notes |
| `music_sync_shots` | Map shot descriptions to optimal cut times |

### Audio Mixing (2)

| Tool | Description |
|------|-------------|
| `music_duck_at` | Reduce music volume at specific times |
| `music_layer_tracks` | Blend multiple audio tracks together |

### Video Assembly (4)

| Tool | Description |
|------|-------------|
| `video_assemble` | Assemble video clips with audio into trailer |
| `video_get_duration` | Get duration of a video file |
| `video_get_info` | Get detailed info (resolution, codec, etc.) |
| `video_trim` | Trim video to specific start/end times |

### Placeholder (2)

| Tool | Description |
|------|-------------|
| `placeholder_generate` | Generate single colored clip with label |
| `placeholder_generate_batch` | Generate multiple placeholder clips at once |

### Footage (3)

| Tool | Description |
|------|-------------|
| `footage_generate` | Generate single video clip via Content Agent |
| `footage_generate_batch` | Generate multiple clips via Content Agent |
| `footage_check_available` | Check if Content Agent is configured |

### Multimodal (4)

| Tool | Description |
|------|-------------|
| `audio_listen` | AI listens to audio and describes it |
| `video_analyze_clip` | AI watches video clip and describes it |
| `trailer_review` | AI watches full trailer and gives feedback |
| `trailer_qa_check` | AI performs pass/fail quality check |

### Meta (2)

| Tool | Description |
|------|-------------|
| `search_tools` | Search for tools by keyword or description |
| `validate_plan` | Validate an editing plan for completeness |

---

## Related

- [Tools Overview](../tools/overview.md) - How the tool system works
- [Cut Point Tools](../tools/cut-point-tools.md) - Detailed cut point documentation
- [Adding Tools](../development/adding-tools.md) - Creating new tools
