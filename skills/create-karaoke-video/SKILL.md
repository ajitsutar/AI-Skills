---
name: create-karaoke-video
description: Create YouTube-ready karaoke or synchronized lyric videos from audio plus user-provided lyrics, with optional vocal removal, vocal-based timing, ASS subtitle generation, and MP4 rendering. Use when the user invokes this skill or asks for a karaoke, sing-along, lyric, or synced-lyrics video; do not trigger for an audio-only vocal-removal request with no video or lyrics goal.
---

# Create Karaoke Video

For packaging or attribution questions, see [PROVENANCE.md](PROVENANCE.md) and
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md), including external model/font terms.

## New Session Use

This skill is designed for reuse from any new agent session. If the user explicitly invokes it, follow this workflow without requiring them to repeat setup instructions.

Resolve bundled resources relative to the directory containing this `SKILL.md`, never relative to the current working directory.

Minimum useful inputs:

- Audio file path or uploaded audio file.
- Lyrics pasted in chat or provided as a text file.
- Vocal-removal preference: remove vocals, keep original audio, or make both.

For copyable prompts by audio mode, timing source, separator, preview, or export, see [Karaoke video prompt examples](EXAMPLE-PROMPTS.md).

Quick start:

```text
Use the create-karaoke-video skill to create a YouTube-ready karaoke video from this audio file:
<audio path or attachment>

Remove vocals: yes

Lyrics:
<paste lyrics here>

Please cross-check obvious lyric issues, sync the words/lines to the vocals, render a 1080p MP4, and include the ASS subtitle/timing file.
```

## Workflow

Use this skill to create a finished karaoke video from an audio file and lyrics.

1. Resolve inputs: audio path, lyrics text/file, desired output name, video style, and vocal-removal preference.
2. Decide audio mode:
   - If the user explicitly asks to remove vocals, use a model permitted for the intended use or obtain a licensed instrumental/no-vocals stem. Apply the model-use check below before separation.
   - If the user explicitly asks to keep the original audio, render with the original audio.
   - If ambiguous, ask one concise question: "Should I remove vocals, keep the original audio, or make both versions?"
3. Create or obtain timing:
   - Prefer user-provided timestamps, LRC, SRT, ASS, or line timing notes.
   - If only lyrics are provided, derive line timings from the original/vocal stem using speech or singing transcription, waveform inspection, and manual adjustment.
   - Do not invent exact timings without checking the audio. A rough evenly spaced render is only acceptable as a draft and must be labeled as such.
   - The plain lyrics file is authoritative. Timing-file text is validation metadata only and must never replace it.
   - Require one timing event per non-blank lyric line. Resolve a mismatch instead of guessing; use `--allow-timing-text-mismatch` only when line-order mapping has been deliberately verified.
4. Render the video with `scripts/render_karaoke_video.py`.
5. Verify: the renderer must decode the finished MP4, confirm audio and video streams, and compare duration. Also inspect readable captions at several timestamps and confirm no lyric overlap.

## Vocal Removal

Use `scripts/separate_vocals.py` with either Demucs (the backward-compatible
default) or the opt-in `audio-separator` 0.48.0 MelBand Roformer adapter, only
after documenting permission for the exact selected model and intended use.
Software licenses do not grant rights to model weights. Demucs's maintainer
describes its pretrained weights as scientific-purpose only; registry inclusion
alone does not establish rights to the MelBand checkpoint. The exact registered
MelBand checkpoint matches an original-author model card now declaring MIT; cite
that primary evidence in the rights record. See
[model terms and the rights-record format](THIRD-PARTY-NOTICES.md#model-weights).
For ordinary karaoke or YouTube publication, use separately permitted weights or
a licensed instrumental supplied by the user. Do not label that activity as
scientific research to pass the check.

Command after verifying a model-use record (a publication record requires
separate permission covering that use):

```powershell
python "<skill-dir>/scripts/separate_vocals.py" "song.mp3" --outdir "work/separated" --model "htdemucs" --rights-record "work/model-rights.json" --use-category "publication"
```

The wrapper validates the record before checking or executing Demucs, which may
download weights. The same fail-closed order applies to audio-separator. This
validates an operator's record, not the legal truth of its
claims; do not manufacture a permission record. The separator publishes the
complete track directory under a cross-process lock and refuses an existing track
by default. For an intentional rerun, add `--overwrite`; never delete or replace
the source audio.

Current Demucs releases require Python 3.10 or newer. If Demucs is unavailable, create or use an isolated environment and install it only with the user's approval when the task requires vocal removal:

```powershell
python -m pip install "demucs>=4.1,<5"
```

For the registered `vocals_mel_band_roformer.ckpt` backend, use the exact pinned
dependency. The first inference can download a large checkpoint and config into
the external `--model-dir`; obtain approval for installation/network use:

```powershell
python -m pip install -r "<skill-dir>/scripts/requirements-audio-separator.txt"
python "<skill-dir>/scripts/separate_vocals.py" "song.mp3" --backend audio-separator --model vocals_mel_band_roformer.ckpt --model-dir "work/models/audio-separator" --outdir "work/separated" --rights-record "work/model-rights.json" --use-category publication
```

The wrapper requires audio-separator 0.48.0 and verifies the registered checkpoint
and config against their upstream SHA-256 values before publishing. No model files
are bundled. Read [vocal separation backends](references/vocal-separation.md) for
the pinned hashes, output path, device behavior, and full commands.

Use the separated `no_vocals` or instrumental stem for the final video. Keep the original audio available for transcription and timing because vocals are easier to align before removal.

## Timing Lyrics

Use the user's supplied lyric text as authoritative. Do not substitute full copyrighted lyrics from the web unless the user provided them or the use is otherwise clearly permitted. It is okay to use external timing metadata as a timing reference, but avoid reprinting large copyrighted lyric blocks in chat.

For timing details and file formats, read `references/timing-and-rendering.md` when needed.

Recommended timing file for the renderer is CSV:

```csv
start,end,text
00:10.00,00:13.40,First lyric line
00:13.40,00:18.25,Second lyric line
```

If only `start,text` is available, the renderer uses the next line start as the previous line end.

## Rendering

Use `scripts/render_karaoke_video.py` after audio and timings are ready.

Preflight Python 3.10+, Pillow, FFmpeg with the `ass` filter, and ffprobe before rendering. `imageio-ffmpeg` is a fallback for FFmpeg, but a build without libass cannot burn captions. Install missing dependencies in an isolated environment and only with the user's approval. Demucs or the pinned audio-separator environment is required only when its corresponding vocal-separation backend is selected.

Example:

```powershell
python "<skill-dir>/scripts/render_karaoke_video.py" `
  --audio "work/separated/htdemucs/song/no_vocals.wav" `
  --lyrics "work/lyrics.txt" `
  --timings "work/timings.csv" `
  --title "Song Karaoke" `
  --output "outputs/song-karaoke.mp4"
```

The renderer accepts CSV, LRC, SRT, or ASS timing input and creates a 1920x1080 MP4 with burned-in karaoke captions and a matching `.ass` subtitle file next to the output. It refuses existing outputs unless `--overwrite` is explicitly supplied, renders through temporary files, publishes the subtitle first and the verified MP4 last under a cross-process lock, and performs decode/stream/duration verification before publication.

## Quality Rules

- Preserve user-provided lyrics exactly unless the user asks for cleanup.
- Keep vocal removal configurable; never assume the user wants it if they said otherwise.
- Use original audio for timing even when rendering the no-vocals stem.
- Check at least three representative frames after rendering.
- Save user-facing deliverables under the current task's `outputs` folder when available.
- Mention any uncertainty in lyric timing or vocal-separation quality.
- Rendering does not authorize uploading or publishing the video; perform any external upload only when the user explicitly asks for it.
