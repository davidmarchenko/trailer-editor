# Sample Music Directory

Place your music files here to use them easily with the --music flag.

## Supported formats
- .mp3
- .wav
- .m4a
- .aac
- .flac
- .ogg

## Usage

```bash
# List available samples
./run.sh --list-music

# Use a sample by name (no extension needed)
./run.sh --music epic_trailer "A sci-fi thriller about aliens"

# Still works with full paths
./run.sh --music /path/to/my/track.mp3 "A sci-fi thriller"

# And URLs
./run.sh --music "https://my-site.example.com/music.mp3" "A sci-fi thriller"
```
