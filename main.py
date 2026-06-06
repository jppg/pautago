import html as html_lib
import json
import re
from pathlib import Path
from html.parser import HTMLParser


# Sentinel markers wrapped around chord glyphs in the raw text stream.
# They have zero rendered width, so the monospace alignment of the original
# source is preserved; the generator swaps them for green <span> tags.
CHORD_OPEN = "\x00CHORD_OPEN\x00"
CHORD_CLOSE = "\x00CHORD_CLOSE\x00"


class MusicHTMLParser(HTMLParser):
    """Parse music HTML files, preserving each block's monospace layout.

    Each <div> inside the <article><pre> is one block: the first physical line
    is the chords line (chords are <b> tags positioned with literal spaces) and
    the following lines are the lyrics. We keep the inner text verbatim, only
    wrapping chord glyphs in sentinel markers, so alignment is never lost.
    """

    def __init__(self):
        super().__init__()
        self.title = None
        self.artist = None
        self.blocks = []  # List of raw text blocks (one per content <div>)
        self.unique_chords = set()
        self.current_block = []
        self.in_article = False
        self.ad_depth = 0  # >0 while inside an ad subtree (skip everything)

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)

        # Extract title and artist from header
        if tag == "h1" and "data-title" in attrs_dict:
            self.title = attrs_dict["data-title"]
        elif tag == "div" and "data-artist" in attrs_dict:
            self.artist = attrs_dict["data-artist"]

        # Detect article container
        if tag == "article":
            self.in_article = True

        # Enter (or stay inside) an ad subtree — skip all of it.
        if tag == "div" and "an jqi0w Pf5K" in attrs_dict.get("class", ""):
            self.ad_depth += 1
            return
        if self.ad_depth > 0:
            if tag == "div":
                self.ad_depth += 1
            return

        # Chord <b> tag: record the name and open a chord marker in the stream.
        if tag == "b" and "data-chord-name" in attrs_dict and self.in_article:
            self.unique_chords.add(attrs_dict["data-chord-name"])
            self.current_block.append(CHORD_OPEN)

    def handle_endtag(self, tag):
        # End of article
        if tag == "article":
            self.in_article = False

        # Closing tags inside an ad subtree just unwind the depth counter.
        if self.ad_depth > 0:
            if tag == "div":
                self.ad_depth -= 1
            return

        # Close a chord marker.
        if tag == "b" and self.in_article:
            self.current_block.append(CHORD_CLOSE)

        # End of a content block (<div> inside the article).
        if tag == "div" and self.in_article:
            block = "".join(self.current_block).rstrip("\n")
            if block.strip():  # keep leading spaces (they indent the chord row)
                self.blocks.append(block)
            self.current_block = []

    def handle_data(self, data):
        if self.in_article and self.ad_depth == 0:
            self.current_block.append(data)


def parse_music_file(html_file_path: str) -> dict | None:
    """Parse a single music HTML file."""
    try:
        with open(html_file_path, 'r', encoding='utf-8') as f:
            html_content = f.read()

        parser = MusicHTMLParser()
        parser.feed(html_content)

        if not parser.title:
            print(f"  ⚠️  No title found in {html_file_path}")
            return None

        return {
            "title": parser.title,
            "artist": parser.artist or "Unknown",
            "blocks": parser.blocks,
            "unique_chords": sorted(parser.unique_chords),
        }
    except Exception as e:
        print(f"  ❌ Error parsing {html_file_path}: {e}")
        return None


def normalize_filename(title: str) -> str:
    """Normalize title to valid filename."""
    normalized = re.sub(r'[^a-z0-9]+', '-', title.lower())
    normalized = normalized.strip('-')
    return normalized


def render_block(block: str) -> str:
    """Turn one raw text block into HTML, escaping text and coloring chords.

    The block already contains the original monospace spacing; chord glyphs are
    delimited by CHORD_OPEN/CHORD_CLOSE sentinels, which become zero-width green
    <span> tags so alignment is preserved.
    """
    escaped = html_lib.escape(block)
    escaped = escaped.replace(CHORD_OPEN, '<span class="chord-inline">')
    escaped = escaped.replace(CHORD_CLOSE, '</span>')
    return escaped


def generate_music_html(music_data: dict, filename: str) -> str:
    """Generate clean HTML for a single music."""
    chords_html = ""
    if music_data["unique_chords"]:
        chords_html = "\n".join([
            f'      <span class="chord">{html_lib.escape(chord)}</span>'
            for chord in music_data["unique_chords"]
        ])

    # One monospace block per source block, separated by a blank line.
    # No template indentation here — it would be visible inside the pre block.
    song_body = "\n\n".join(render_block(b) for b in music_data["blocks"])

    html = f"""<!DOCTYPE html>
<html lang="pt">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html_lib.escape(music_data['title'])} - {html_lib.escape(music_data['artist'])}</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <div class="music-container">
    <h1>{html_lib.escape(music_data['title'])}</h1>
    <p class="artist">{html_lib.escape(music_data['artist'])}</p>

    <div class="unique-chords">
{chords_html}
    </div>

    <div class="song-content" data-music-file="{filename}">{song_body}</div>
  </div>
</body>
</html>
"""
    return html


MUSIC_STYLESHEET = """:root {
  --bg: #0f172a;
  --panel: #1e293b;
  --panel2: #334155;
  --accent: #22c55e;
  --text: #f8fafc;
  --muted: #94a3b8;
  --border: #475569;
}

* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
  font-family: "Inter", "Segoe UI", "Arial", sans-serif;
}

html, body {
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
}

.music-container {
  max-width: 900px;
  margin: 0 auto;
  padding: 40px 20px;
}

.music-container h1 {
  font-size: 32px;
  margin-bottom: 8px;
  color: var(--text);
}

.music-container .artist {
  font-size: 16px;
  color: var(--muted);
  margin-bottom: 32px;
}

.unique-chords {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding: 20px;
  background: var(--panel);
  border-radius: 8px;
  margin-bottom: 32px;
  border: 1px solid var(--border);
}

.chord {
  display: inline-block;
  background: var(--accent);
  color: black;
  font-weight: 600;
  padding: 8px 14px;
  border-radius: 6px;
  font-size: 14px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.3);
}

.song-content {
  white-space: pre;
  font-family: "Consolas", "Menlo", "Courier New", monospace;
  line-height: 1.8;
  font-size: 18px;
  overflow-x: auto;
}

.chord-inline {
  color: var(--accent);
  font-weight: 700;
}
"""


def generate_static_files():
    """Main function to parse all music files and generate output."""
    music_raw_dir = Path("music_raw")
    musics_dir = Path("musics")
    
    # Create output directory
    musics_dir.mkdir(exist_ok=True)
    
    # Write stylesheet
    stylesheet_path = musics_dir / "style.css"
    with open(stylesheet_path, 'w', encoding='utf-8') as f:
        f.write(MUSIC_STYLESHEET)
    print(f"📄 Generated: style.css")
    
    # Process all HTML files
    music_files = sorted(music_raw_dir.glob("*.html"))
    
    if not music_files:
        print("❌ No HTML files found in music_raw/")
        return
    
    songs_index = []
    
    print(f"🎸 Processing {len(music_files)} music file(s)...\n")
    
    for html_file in music_files:
        if html_file.name.endswith("-simples.html"):
            print(f"📄 Parsing: {html_file.name}")
            
            # Parse music file
            music_data = parse_music_file(str(html_file))
            if not music_data:
                continue
            
            # Generate normalized filename
            normalized_name = normalize_filename(music_data["title"])
            output_filename = f"{normalized_name}.html"
            
            # Generate and save HTML file
            music_html = generate_music_html(music_data, output_filename)
            output_path = musics_dir / output_filename
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(music_html)
            
            print(f"  ✅ Generated: {output_filename}")
            print(f"     Chords: {len(music_data['unique_chords'])} unique")
            print(f"     Blocks: {len(music_data['blocks'])}")
            
            # Add to index
            songs_index.append({
                "title": music_data["title"],
                "artist": music_data["artist"],
                "file": output_filename
            })
    
    # Save index
    index_path = musics_dir / "songs-index.json"
    with open(index_path, 'w', encoding='utf-8') as f:
        json.dump(songs_index, f, indent=2, ensure_ascii=False)
    
    print(f"\n✅ Generated songs-index.json with {len(songs_index)} song(s)")
    print(f"📁 All files saved to musics/")


if __name__ == "__main__":
    generate_static_files()
