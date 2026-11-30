# Install create-karaoke-video

This folder is the complete skill source package. Keep `SKILL.md` and all its
subfolders together. No files from another skill or the repository root are
required to use it. Runtime tools, Python/Node packages, model downloads and
authenticated services are separate prerequisites described in [SKILL.md](SKILL.md).

Rendering does not require a separator. For optional vocal separation, install
one selected backend in an isolated Python 3.10+ environment:

```powershell
# Existing Demucs backend
python -m pip install "demucs>=4.1,<5"

# Registered MelBand Roformer adapter (exactly pinned)
python -m pip install -r "scripts/requirements-audio-separator.txt"
```

The second command installs software only. Its first inference can download
model/config files into the external `--model-dir`; neither is in this package.
Review [backend, hash, rights, and download details](references/vocal-separation.md)
before installing or running it.

Keep [LICENSE](LICENSE), [PROVENANCE.md](PROVENANCE.md), and
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) with the folder. The skill's MIT
license does not replace the terms of separately installed tools, models, or fonts.

## Codex or another Agent Skills host

After installation, choose a starter from [Karaoke video prompt examples](EXAMPLE-PROMPTS.md).

Copy this entire `create-karaoke-video` folder into the skills directory used by your host.
Do not install two copies of the same skill. Select `$create-karaoke-video` in Codex, or use
your host's skill selector. `agents/openai.yaml` supplies Codex presentation metadata.

## Claude Code: one standalone skill

Copy this entire folder to `~/.claude/skills/create-karaoke-video/` (or your project's
`.claude/skills/create-karaoke-video/`). Invoke `/create-karaoke-video`. No repository plugin is needed.

The optional specialized agent is included in `agents/karaoke-video-agent.md`. To use it,
copy that file to `~/.claude/agents/` (or your project's `.claude/agents/`) after
installing the skill. It preloads the standalone skill by its unqualified name.
The nested `agents/plugin/` variant is only for the repository-wide `ai-skills`
plugin; do not copy that variant into your standalone agents directory.

## ZIP upload

For a host that accepts skill ZIPs, zip this entire folder so the archive contains
`create-karaoke-video/SKILL.md` and its sibling resources. Do not zip only `SKILL.md`.
Keep generated outputs, environments and account configuration outside the package.
Uploading the package does not configure external tools or grant transaction authority.
