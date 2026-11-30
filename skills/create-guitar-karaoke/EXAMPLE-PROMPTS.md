# Guitar karaoke: what to ask for

> Make a practice MP3 from my attached song. I want to remove all guitars for the whole song and keep the vocals. Start with a 25-second preview where the guitar and singer overlap. Keep everything local.

Use these prompts as plain text in Codex or Claude Code. To select the skill explicitly, use `$create-guitar-karaoke` in Codex, `/create-guitar-karaoke` in standalone Claude Code, or `/ai-skills:create-guitar-karaoke` with the repository plugin. Replace example filenames and times with your own. You don't need to know a model name.

## Pick the part and the timing

Attach the **original mix**, not just the guitar track. A *stem* is a separate track containing the part to subtract. The table assumes you also have the appropriate, authorized, aligned stem from the same recording. If you have only the song, see the next section. To make any cell a complete prompt, start with **“Use my attached song and stem; keep the vocals and export an MP3.”**

| Stem you supply | Throughout the song | Only inside these times | Everywhere except these times |
| --- | --- | --- | --- |
| All guitars together | Remove all guitars from start to finish. | Mute all guitars at 1:20–1:45 and 3:10–end. | Mute all guitars except at 1:20–1:45. Leave both lead and rhythm there. |
| Lead or solo guitar | Remove the lead throughout, including fills under the vocals. Keep rhythm guitar. | Remove just the lead solos at 1:20–1:45 and 3:10–end. Keep rhythm even during the solos. | Keep the lead solo at 1:20–1:45; remove the other lead parts. Leave rhythm guitar alone. |
| Rhythm guitar | Remove just the rhythm guitar. Keep the lead, including its fills and solos. | Mute rhythm guitar only at 0:40–1:05 so I can play the verse. | Remove the rhythm part except at 2:10–2:40. Keep the lead throughout. |
| Custom instrument track | Subtract my supplied slide-guitar overdub from the whole song. Keep the other guitars. | Remove my supplied mandolin track only at 0:12–0:35. | Keep my supplied doubled-guitar part in the intro at 0:00–0:18; subtract it everywhere else. |

Times refer to **your copy** of the song. One or several ranges work; use seconds, `MM:SS`, or `HH:MM:SS`, including fractions and an open-ended range such as `04:05.25-end`. Edits have short fades. “Remove” means subtract the selected stem: a model estimate can miss notes or contain some vocals or other instruments.

## When the right stem is missing or comes from another tool

- **Exact role matters:** “I want just the rhythm guitar gone from my attached mix. Keep every lead fill. If you can't find a verified rhythm stem, explain my options before processing; don't mute all guitars instead.”
- **Approximation is fine:** “I only have the mixed song. Use an authorized all-guitar estimate at 1:20–1:45. I understand this also removes rhythm guitar there. Leave the rest alone.” For the inverse, ask: “Remove all guitars *outside* that solo. I understand both guitars remain during it.”
- **Unknown solo times:** “Find the three solos in my local recording, including notes under singing. Show me proposed start/end times and a sample before the full edit. Ask me for timestamps if you can't distinguish them.”
- **Bring another separator's output:** “I already have a full-song guitar estimate from another separator. Check that it matches this master in timing, channels, polarity and level before subtracting it. Don't download another model or send my song to a service.”

## Choose an optional model workflow

These are alternatives, not steps to run in sequence. None supplies permission to download or use restricted weights. A request for a preview does not authorize a full-song run.

| When to use it | Example prompt |
| --- | --- |
| Authorized local all-guitar model | “Use my local BS-Roformer-SW checkpoint, config and reviewed permission record for this practice mix. Check them first. Show me a 20-second sample before processing the full song. Stop if any prerequisite is missing.” |
| Experimental lead/rhythm split | “I have an authorized stereo all-guitar stem, the compatible listra92 checkpoint and reviewed rights evidence. Try the experimental CPU split. I accept possible bleed: let me audition the predicted lead and the remaining rhythm estimate before subtracting either.” |
| SAM Audio readiness only | “Check my local SAM Audio cache and device without downloading weights, running inference or writing audio. Tell me if anything is missing.” For an online access check instead: “Use my configured Hugging Face access to check gated artifacts, but don't download the model.” |
| SAM Audio text target | “On my mono test clip, estimate ‘lead electric guitar’ using the authorized SAM Audio runtime. Give me the target, residual and report to compare; don't treat the residual as the final backing track.” |
| Automatic event detection or reranking | “Use the same text prompt on my clip and let SAM Audio predict where the sound occurs.” Or: “With text only, try two internal candidates if memory allows. Return the selected target, its residual and the report. Don't use manual time anchors for this run.” |
| SAM Audio with examples in time | “Find ‘bent electric guitar notes’. Positive examples: 0:12–0:20 and 0:31–0:36. The sound is absent at 0:02–0:08. Use these as clues, not edit boundaries. Don't use automatic spans or reranking.” |

For a stereo edit after a SAM trial, request a **full-length, channel-compatible target** and verify alignment before mixing. Do not subtract a mono preview from the stereo master. For model access and requirements, see [aggregate separation](references/modes-and-backends.md), [experimental lead/rhythm](references/experimental-lead-rhythm.md), or [SAM Audio](references/sam-audio.md).

## Choose the deliverable

- **Audio only:** “Give me a 32-bit float WAV for editing.” Or: “Export a 320 kbps MP3 titled ‘Guitar practice – vocals kept’. Include the mix report; no video.”
- **Artwork only:** “Use my licensed background image to make a 1920×1080 still. Title: ‘Night Drive’. Subtitle: ‘Guitar Practice’. Use my supplied title font and an amber accent. Don't render a video.”
- **Local video:** “Make an MP3 and a 1080p still-image MP4 from the edited master. Use my cover image for the full song. No upload.” For new artwork, substitute: “Create an original electric-guitar cover, no microphone or album art.”
- **Check a problem spot:** “I still hear the solo at 4:10. Compare the original, the removed track and the backing mix around that point. Check whether the vocal is thinning. Give me a short revised preview before replacing anything.”
- **Upload an approved video:** “Upload my approved `practice.mp4` to my YouTube channel `[channel URL]` as **unlisted**. Credit the original artist, song and album; describe which guitars were reduced and whether vocals remain. Report the video link and any Content ID restrictions. Don't dispute claims.” Specify **private** or **public** instead if that is what you intend. Making an MP4 alone does not authorize an upload. See [verification and upload boundaries](references/quality-video-and-upload.md).

## Fine-tune or resume a job

- **Level and alignment:** “The supplied stem is level-matched. Subtract half its amplitude so I can still hear a guide guitar.” Or: “I measured that stem frame zero belongs 0.120 seconds after the start of the master. Apply that offset, verify transient alignment and check polarity before mixing.” Half subtraction is not a guarantee of half perceived loudness.
- **Boundaries and resources:** “Use 0.2-second edit fades. For local model inference use 60-second tiles with 10 seconds of context. Check disk space and RAM before starting; don't bypass the memory check.” If needed, specify the installed FFmpeg, ffprobe or separator paths, model-input peak, and lossy-delivery peak separately.
- **Prepare, separate, then mix:** “Prepare the work directory and manifest only. Don't run the model or export yet.” Later: “Run just separation from that manifest.” Then: “Verify the saved inputs and estimates; resume only the mix stage and export a WAV and JSON report. Don't repeat inference.”
- **Retry or cleanup:** “Rerun model separation instead of reusing the cached estimate. Save the revised deliverable under a new name.” To replace a deliverable, name the exact file intentionally. To reclaim disk: “After verifying the final files, remove only the unused non-guitar WAVs generated by the six-stem backend. Keep my source and supplied stems.”
