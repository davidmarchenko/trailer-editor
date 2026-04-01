# Beat-Sync Editing

Beat-sync editing is the practice of aligning visual cuts with musical beats. This creates a polished, professional feel that makes the trailer feel intentional rather than arbitrary.

## Why Beat-Sync Matters

### Psychological Impact

When cuts land on beats:
- The brain perceives connection between audio and visual
- The trailer feels cohesive and intentional
- Rhythm creates anticipation and satisfaction

When cuts are off-beat:
- The brain notices the mismatch
- The edit feels amateurish or unfinished
- Rhythm is disrupted, losing momentum

### Example

**On beat:** A cut lands exactly as the drum hits. The viewer unconsciously connects the visual change with the audio impact.

**Off beat:** A cut lands 0.2 seconds after the drum. The viewer feels something is "off" even if they can't articulate why.

## Types of Beats to Cut On

### Downbeats (Primary)

The first beat of each measure. The strongest rhythmic point.

**Use for:**
- Major scene changes
- Character introductions
- Title card reveals
- Key dramatic moments

**Typical frequency:** Every 2-4 seconds (depending on tempo)

### Regular Beats (Secondary)

The other beats in the measure (2, 3, 4 in 4/4 time).

**Use for:**
- Fast montage sequences
- Action scenes
- Building momentum

**Typical frequency:** Every 0.5-1 second

### Offbeats (Accent)

The "and" between beats (1-AND-2-AND-3-AND-4-AND).

**Use for:**
- Quick inserts
- Syncopated energy
- Emphasizing rhythm

**Use sparingly** - too many offbeat cuts feel chaotic.

## Matching Cuts to Music Structure

### Quiet Sections → Longer Shots

During quiet, sparse sections:
- Use fewer cuts
- Let shots breathe
- Match the music's calm energy

**Typical:** 3-5 second shots

### Build Sections → Accelerating Cuts

As music builds:
- Increase cut frequency gradually
- Match the rising energy
- Create anticipation

**Typical:** 2s → 1.5s → 1s → 0.7s

### Climax → Fast Cuts Then Hold

At the climax:
- Very fast cuts during peak energy
- Then hold on the payoff shot (title card, hero shot)
- Let the impact land

**Typical:** 0.5s cuts, then 2-3s hold

### Impacts → Sync with Hits

When the music has obvious hits or impacts:
- Major visual cut on the hit
- Often title card or key moment
- Don't fight against the music's natural punctuation

## Technical Implementation

### Finding Beat Times

Use `music_analyze` to get beat information:

```json
{
  "tempo": 120,
  "beats": [0.0, 0.5, 1.0, 1.5, ...],
  "downbeats": [0.0, 2.0, 4.0, 6.0, ...]
}
```

### Choosing Cut Points

Use `music_get_cuts` with the right strategy:

- **Narrative strategy:** Professional trailer feel, varies by section
- **Pattern strategy:** Consistent rhythm, good for montages
- **Dynamic strategy:** Adapts to music complexity

### Aligning Clips

When assembling, ensure clips start exactly at cut points:

```json
{
  "clips": [
    {"path": "shot1.mp4", "start": 0.0, "end": 2.0},
    {"path": "shot2.mp4", "start": 2.0, "end": 3.5},
    {"path": "shot3.mp4", "start": 3.5, "end": 4.5}
  ]
}
```

The `end` of one clip should exactly match the `start` of the next.

## Common Mistakes

### 1. Cutting on Every Beat

**Problem:** Too many cuts is disorienting and exhausting.

**Solution:** Cut on selected beats, not all beats. Use downbeats for major cuts, skip some beats during slower sections.

### 2. Ignoring Phrase Boundaries

**Problem:** Cuts that break musical phrases feel wrong.

**Solution:** Use `music_get_phrases` to find natural musical boundaries. Major scene changes should align with phrase endings.

### 3. Fighting the Music

**Problem:** Cutting against the music's rhythm or energy.

**Solution:** Trust the music. If it's building, accelerate cuts. If it's quiet, slow down. If it has a hit, use it for a major visual moment.

### 4. Mechanical Timing

**Problem:** Cuts are mathematically on beat but feel robotic.

**Solution:** Allow slight human feel. The "narrative" cut strategy builds in this variation. Not every cut needs to be exactly on the beat—just the important ones.

## Practical Tips

### Preview Often

Watch your edit with sound frequently. Your ears will tell you when something is off.

### Trust the Downbeat

When in doubt, cut on the downbeat. It's the safest, most impactful choice.

### Match Visual Energy

Don't just sync timing—sync energy. A fast cut needs fast visual content. A slow cut needs contemplative content.

### Use the Buildup

If the music is building, your cuts should accelerate. Count down to the climax with progressively shorter shots.

### Let Hits Breathe

After a big musical hit, hold the shot. Let the impact resonate instead of immediately cutting again.

## Example: 30-Second Trailer

Music: 120 BPM, 3-part structure

| Time | Music Event | Cut Type | Content |
|------|-------------|----------|---------|
| 0.0s | Intro start | Scene | Establishing wide |
| 2.0s | Downbeat | Scene | Character intro |
| 4.0s | Downbeat | Scene | Premise hint |
| 8.0s | Build start | Faster | Conflict |
| 9.0s | Beat | Quick | Action |
| 10.0s | Downbeat | Quick | Escalation |
| 12.0s | Beat | Quick | Tension |
| 13.0s | Beat | Very quick | Montage |
| 14.0s | Beat | Very quick | Montage |
| 15.0s | Climax | IMPACT | Title Card |
| 17.0s | - | Hold | Title holds |
| 20.0s | Outro | End | Release date |

## Tools Reference

| Tool | Use For |
|------|---------|
| `music_analyze` | Get tempo and beat info |
| `music_get_beat_times` | Exact beat timestamps |
| `music_get_cuts` | Optimized cut points |
| `music_get_phrases` | Phrase boundaries |
| `music_detect_builds` | Build sections |

## Related

- [Music-First Philosophy](music-first-philosophy.md) - Why music leads
- [Trailer Structure](trailer-structure.md) - Overall trailer organization
- [Cut Point Tools](../tools/cut-point-tools.md) - Technical cut point tools
