# Workflow: Trailer from Idea

End-to-end process for creating a trailer from a concept.

## Overview

```
Idea → Music (long) → Analysis → Edit Music → Plan Visuals → Generate Clips → Mix Audio → Assemble
```

This is one effective approach. You have creative freedom to adapt it.

---

## Step 1: Understand the Idea

Before touching any tools, understand what you're making:

**Questions to answer:**
- What's the mood/tone? (epic, horror, romantic, etc.)
- What's the emotional arc? (mystery → revelation, tension → release, etc.)
- What's the target audience feeling at the end?
- What story beats need to hit?

**Example idea**: "A sci-fi thriller about an AI that becomes self-aware"

**Analysis:**
- Mood: Tense, mysterious, slightly ominous
- Arc: Curiosity → unease → revelation → dread
- Audience feeling: Intrigued but unsettled
- Story beats: AI awakens, humans notice, confrontation teased

---

## Step 2: Generate Long Music

Generate 90-120 seconds of music—much longer than you need.

```python
from video_editor.services import FalMusicGenerationService
from video_editor.models.music import MusicGenerationRequest, MusicMood, MusicGenre

service = FalMusicGenerationService(api_key=fal_key, output_dir="./output/music")
await service.connect()

track = await service.generate(
    MusicGenerationRequest(
        prompt="electronic cinematic, mysterious tension building, digital textures, ominous undertones, dramatic climax",
        duration_ms=120000,  # 2 minutes
        mood=MusicMood.TENSE,
        genre=MusicGenre.ELECTRONIC,
    )
)

print(f"Generated: {track.file_path}")
await service.close()
```

**Why long?** You want options. The intro might be weak but the climax perfect, or vice versa.

---

## Step 3: Analyze the Full Track

Understand what you have to work with.

```python
from video_editor.services import MusicAnalysisService

analyzer = MusicAnalysisService()
await analyzer.connect()

analysis = await analyzer.analyze(track.file_path)

print(f"Duration: {analysis.duration:.1f}s")
print(f"Tempo: {analysis.tempo:.1f} BPM")
print(f"\nSegments:")
for seg in analysis.segments:
    print(f"  {seg.name}: {seg.start_time:.1f}-{seg.end_time:.1f}s (energy: {seg.avg_energy:.2f})")

print(f"\nEnergy peaks:")
for t in range(0, int(analysis.duration), 10):
    e = analysis.get_energy_at(t)
    bar = "█" * int(e * 20)
    print(f"  {t:3d}s: {bar} {e:.2f}")

await analyzer.close()
```

**What to look for:**
- Where does the energy build?
- Where's the climax?
- Are there interesting transitions?
- Which sections would work for intro/outro?

---

## Step 4: Plan Your Edit

Based on analysis, decide which sections to use.

**Example analysis output:**
```
Segments:
  intro: 0-20s (energy: 0.25)
  build: 20-60s (energy: 0.50)
  climax: 60-100s (energy: 0.85)
  outro: 100-120s (energy: 0.30)

Energy peaks:
  0s:  ████ 0.20
  10s: █████ 0.28
  20s: ████████ 0.42
  30s: ██████████ 0.55
  ...
  70s: █████████████████ 0.88
  80s: ████████████████████ 0.95 ← Best climax moment
  90s: ███████████████ 0.78
```

**Creative decision:**
- Use 0-8s for mysterious intro (good atmosphere)
- Skip to 25-38s for tension build (energy rising nicely)
- Jump to 75-88s for climax (energy peak at 80s)
- End with 115-120s for resolution

---

## Step 5: Edit the Music

Splice your chosen sections together.

```python
from video_editor.services import MusicEditor, AudioSection, SpliceSpec

editor = MusicEditor(output_dir="./output/edited")
await editor.connect()

spec = SpliceSpec(
    sections=[
        AudioSection(track.file_path, 0, 8, "intro"),
        AudioSection(track.file_path, 25, 38, "build"),
        AudioSection(track.file_path, 75, 88, "climax"),
        AudioSection(track.file_path, 115, 120, "outro"),
    ],
    crossfade_duration=0.5,
)

edited_path = await editor.splice(spec, output_path="./output/edited_trailer.wav")
# Result: ~31s edit (36s raw - 2.5s crossfades)

await editor.close()
```

---

## Step 6: Analyze the Edited Version

Now get precise timing for your cuts.

```python
edited_analysis = await analyzer.analyze(edited_path)

print(f"Edited duration: {edited_analysis.duration:.1f}s")
print(f"Beats: {len(edited_analysis.beats)}")
print(f"Downbeats: {len(edited_analysis.downbeats)}")
```

---

## Step 7: Plan Visual Cuts

Decide where cuts happen based on music AND story intent.

```python
# Strategy: Vary pacing by section
cuts = [0.0]  # Start

for segment in edited_analysis.segments:
    energy = segment.avg_energy
    beats_in_segment = edited_analysis.get_beats_in_range(
        segment.start_time, segment.end_time
    )

    if energy < 0.4:
        # Low energy: fewer cuts, longer shots
        # Use only downbeats (every 4 beats roughly)
        downbeats = [b.timestamp for b in beats_in_segment if b.is_downbeat]
        cuts.extend(downbeats[::2])  # Every other downbeat
    elif energy < 0.7:
        # Medium energy: moderate pacing
        cuts.extend([b.timestamp for b in beats_in_segment[::2]])  # Every other beat
    else:
        # High energy: rapid cuts
        cuts.extend([b.timestamp for b in beats_in_segment])  # Every beat

cuts.append(edited_analysis.duration)  # End
cuts = sorted(set(cuts))  # Remove duplicates

print(f"Planned {len(cuts) - 1} cuts")
```

**Creative adjustment:** You might manually move a cut to hit a specific moment, or hold a shot longer for dramatic effect. These tools give you control—use your judgment.

---

## Step 8: Generate Visual Clips

Create placeholder visuals for each cut segment.

```python
from video_editor.services import ColorClipGenerator, ColorClip, get_palette_for_mood

generator = ColorClipGenerator(output_dir="./output/clips")
await generator.connect()

palette = get_palette_for_mood("sci_fi")  # Cyan, electric blue

clips = []
for i in range(len(cuts) - 1):
    start, end = cuts[i], cuts[i + 1]
    duration = end - start

    # Color based on energy
    energy = edited_analysis.get_energy_at(start)
    color_idx = int(energy * (len(palette) - 1))

    # Get segment for label
    segment = edited_analysis.get_segment_at(start)
    label = segment.name.upper() if segment else ""

    clips.append(ColorClip(
        color=palette[color_idx],
        duration=duration,
        label=label,
    ))

clip_paths = await generator.generate_batch(clips)
await generator.close()
```

---

## Step 9: Mix Audio

Apply volume automation and effects.

```python
from video_editor.services import AudioMixer, AudioTrack, MixSpec

mixer = AudioMixer()
await mixer.connect()

# Create envelope from energy
envelope = mixer.create_trailer_envelope(
    duration=edited_analysis.duration,
    segments=[
        {"name": s.name, "start_time": s.start_time, "end_time": s.end_time, "avg_energy": s.avg_energy}
        for s in edited_analysis.segments
    ]
)

spec = MixSpec(
    music_track=AudioTrack(
        source_path=edited_path,
        name="music",
        volume_envelope=envelope,
        fade_in=0.5,
        fade_out=1.5,
    ),
    master_effects=mixer.create_trailer_master_chain(),
    duration=edited_analysis.duration,
)

mixed_audio = await mixer.mix(spec, output_path="./output/mixed_audio.wav")
await mixer.close()
```

---

## Step 10: Assemble Final Video

Combine everything into the final output.

```python
from video_editor.services import AssemblyService
from video_editor.models.assembly import AssemblySpec, ClipSpec, AudioSpec, TransitionType

assembler = AssemblyService()
await assembler.connect()

clip_specs = [ClipSpec(path=p) for p in clip_paths]

spec = AssemblySpec(
    clips=clip_specs,
    audio=AudioSpec(path=mixed_audio),
    transition=TransitionType.CUT,  # Hard cuts on beats
    fade_in=0.5,
    fade_out=1.0,
)

final_path = await assembler.assemble(spec, output_path="./output/trailer_final.mp4")
print(f"Created: {final_path}")

await assembler.close()
```

---

## Summary

| Step | Tool | Output |
|------|------|--------|
| 1 | (Your brain) | Creative direction |
| 2 | `FalMusicGenerationService` | Long music track |
| 3 | `MusicAnalysisService` | Analysis of full track |
| 4 | (Your judgment) | Section selection |
| 5 | `MusicEditor` | Edited trailer music |
| 6 | `MusicAnalysisService` | Analysis of edited version |
| 7 | (Your judgment) | Cut point planning |
| 8 | `ColorClipGenerator` | Visual clips |
| 9 | `AudioMixer` | Mixed audio |
| 10 | `AssemblyService` | Final trailer |

---

## Variations

### Quick prototype
Skip steps 4-5 (music editing). Generate 30s directly. Less optimal but faster.

### Maximum control
Add risers, silence, or additional SFX in step 5. Layer multiple music sections.

### Real footage
Replace step 8 with actual footage from ContentAgentManager or external sources.

---

## Key Principles

1. **Music drives the edit** — Start with music, then fit visuals
2. **Longer source = more options** — Generate long, edit down
3. **Energy guides intensity** — Match visual pacing to audio energy
4. **Intent over automation** — You decide where cuts go, not just beats
5. **Iterate** — First draft is rarely final; adjust and refine
