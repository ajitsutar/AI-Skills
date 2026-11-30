# Karaoke video prompt examples

Start with an audio choice below, then add a timing or delivery instruction if you need one. Attach the files or replace the example filenames with paths. You can paste lyrics instead of attaching `lyrics.txt`; use one line per sung phrase, with repeated lines in performance order. In Codex invoke `$create-karaoke-video`; in standalone Claude Code use `/create-karaoke-video`.

| What do you have? | Where to start |
| --- | --- |
| A finished mix, a vocal recording, or a backing track | [Choose the audio](#choose-the-audio) |
| A timing file, handwritten cues, or just the recording | [Choose the timing](#choose-the-timing) |
| A specific separation model or a use-permission record | [Choose a separator](#choose-a-separator) |
| A timing correction, preview, or specific export setup | [Review and deliver](#review-and-deliver) |

## Choose the audio

**Keep the original.** Useful when you have already lowered the vocals yourself.

> Use $create-karaoke-video with mix.m4a and lyrics.txt. Keep the audio as supplied; do not separate or reduce the vocals again. Time each lyric line to the singer. Return a local 1080p MP4 and the matching editable ASS subtitles.

**Remove the lead vocal.**

> Use $create-karaoke-video with song.mp3 and the lyrics below. Make an instrumental karaoke video for personal practice. Use the vocal recording to find the cues, then render against the no-vocals stem. Check the chosen model's permission for this use before separation. Flag any audible vocal bleed or uncertain entries.
>
> Lyrics:
> ```text
> [First sung line]
> [Next sung line]
> ```

**Make both versions.**

> Use $create-karaoke-video with song.flac and lyrics.txt. Make a sing-along with the original audio and a karaoke version with vocals removed using my permitted model. Use the same checked timings for both. Name the outputs sing-along.mp4 and karaoke.mp4, each with its own ASS file.

**Bring your own instrumental.**

> Use $create-karaoke-video with guide-vocal.wav, licensed-backing.wav and lyrics.txt. Time the lyrics against the guide and render only the backing track. Check that both have the same intro and arrangement before reusing cues. Do not run a separator.

**Leave the choice open.**

> Use $create-karaoke-video with song.mp3 and lyrics.txt. Before processing, ask whether to keep the vocals, remove them, or make both versions.

## Choose the timing

The bundled renderer accepts **line** cues. Its word highlight is estimated by character length within each line, not measured against individual sung words. Timing files never replace the supplied display lyrics. See [timing formats](references/timing-and-rendering.md).

| Input | Add this to your prompt |
| --- | --- |
| CSV with starts and ends | Use cues.csv (`start,end,text`). Keep the explicit ends so lyrics disappear during instrumental breaks. |
| Start-only CSV or handwritten notes | My line starts are 0:12.4, 0:18.1 and 0:26.8 for the three supplied lines. Use these as start-only cues; check the last sung note and give it an explicit end. |
| LRC | Use song.lrc for line starts, including the repeated chorus timestamps. Check chronological order and match one event to each nonblank line in lyrics.txt. |
| SRT | Use captions.srt for cue starts and ends. Join wrapped text within a cue for comparison, but display my lyrics.txt wording. |
| ASS | Use guide.ass as a **line timing source**, one Dialogue event per lyric line. Rebuild using the skill's style; do not expect the old positioning, effects or syllable tags to survive. |
| No timestamps | Listen to the original or inspect the vocal waveform to mark phrase entries and endings. Use transcription only as a hint. Review the first verse, repeated chorus and outro against this recording. |

**Romanized lyrics, sargam, or a different performance.**

> Keep my Romanized spelling on screen. Check the performance order against the recording, especially the repeated chorus and the sargam after 3:10. Mark where my text differs or a syllable is unclear; ask before changing it. Do not fill a vocal run with the previous chorus or call estimated highlights exact.

**Known spelling differences.**

> The spellings in guide.srt differ from lyrics.txt. Check every line in order first. Only if the same sung lines correspond one-to-one, allow the text mismatch and keep lyrics.txt on screen. Stop if a repeat is missing, a line is extra, or cues overlap.

## Choose a separator

These options apply only to a render that needs separation. State the **actual** use: `personal`, `publication`, `commercial`, or genuine `scientific_research`. Supply the model-specific rights record; don't invent one or treat a software license as permission for the weights or the song. See [backend setup](references/vocal-separation.md) and the [rights-record fields](THIRD-PARTY-NOTICES.md#model-weights).

**MelBand Roformer for publication.**

> For my karaoke render, use the pinned audio-separator 0.48.0 backend with vocals_mel_band_roformer.ckpt and my publication rights record model-rights.json. Reuse the approved external model cache. Verify the checkpoint and config; ask before installing software or downloading weights. Deliver locally, not to YouTube.

**Demucs for a permitted use.**

> For a genuine scientific research comparison on my own test recording, use Demucs htdemucs on CPU with research-rights.json. Render the karaoke test using the no-vocals stem. Report the model and output path; do not publish.

> For this commercial karaoke render, use the Demucs model named in my commercial permission record on CUDA if available. If the record doesn't cover that model and use, stop separation and ask me for a licensed instrumental instead.

## Review and deliver

**Layout preview before timing is ready.**

> Make a rough draft from the full recording and lyrics. Spread the lines evenly from 12 to 95 seconds for layout review only. Name it layout-draft.mp4; do not present it as vocal-synced.

**Fix a section without replacing the first export.**

> In verse two the lyrics enter early. Recheck that section against the guide vocal, adjust only the affected cues, and render outputs/song-v2.mp4 with the same instrumental. Leave the first MP4, ASS and source media untouched.

**Title, font, paths and verification.**

> Use the title "Practice Session" and my installed Noto Sans font. Use the FFmpeg and ffprobe executables in my supplied tools folder. Export outputs/practice.mp4 and its matching ASS. Fully decode-check audio and video, compare duration, and inspect frames from the verse, chorus and ending for clipped or overlapping text.

**Intentional overwrite.**

> Replace only outputs/practice.mp4 and its matching ASS with the corrected render. Reuse the existing backing track; do not overwrite stems or original media.

**Advanced options to add when relevant:**

- Short clip: "For my four-second layout test, start draft cues at 0 and end them at 4 seconds."
- Verified duration override: "The source duration was independently measured at 91.24 seconds. Use that as the renderer's duration and verify the result; don't change playback speed to make it fit."
- Local separator setup: "Use my pinned audio-separator executable at [path], external model cache at [cache], and stem output directory [directory]. Let that backend choose its device."
- Replace stems deliberately: "I authorize replacing the complete generated track directory at [stem directory] for this song. Do not replace any other stems or the video export."

Keep the original line cues for future edits. The rendered ASS includes neighboring display lines; importing it as a single-event-per-line timing file would duplicate cues.

Rendering is local. A YouTube-ready MP4 is not an upload, copyright clearance, or a guarantee that all vocals were removed. Audio-only removal, guitar removal, and publishing are outside this skill's rendering workflow.
