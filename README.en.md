# Talking-Head Video Pipeline

[简体中文](README.md) · **English** · [Project details](https://a279679426.github.io/en/talking-head-video-pipeline.html)

## How can I resume a talking-head edit from a saved project state?

Start with raw footage, a rough cut or an existing caption track. Keep assets, style decisions and review results in a project state file so work can resume.

```mermaid
flowchart LR
  A["Inventory"] --> B["Edit and captions"] --> C["Keyframes"] --> D["Preview"] --> E["Delivery check"]
```

## Quick start

Check the environment with Bash and Python 3. To install for Codex, run `bash install.sh --codex` from the repository root and start a fresh session.

```sh
bash scripts/doctor.sh
```

From your media directory ask “I have a rough cut and captions. Check their timing and make a short preview with callouts. Wait for approval before the full edit.” Inspect the state and QA templates.

## Usage notes

Rough cuts, transcription and rendering depend on the selected tools and local setup. Preserve originals and review a preview first. Remove the Codex installation with `bash uninstall.sh --codex`. MIT covers the project code. GSAP and optional components such as Remotion have their own terms.

## Files and resources

[SKILL.md](SKILL.md) · [templates/state.template.json](templates/state.template.json) · [templates/QA_REPORT.template.md](templates/QA_REPORT.template.md) · [references/quality-gates.md](references/quality-gates.md) · [License](LICENSE) · [Detailed guide (Chinese)](GUIDE.zh-CN.md)
