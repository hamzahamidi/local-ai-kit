# Workstation maintenance

## Install from a release

Install Python 3.11, uv, FFmpeg, and the Xcode command line tools. The full profile builds Whisper from a pinned source archive, fetched through an authenticated GitHub CLI. Choose a tag from [GitHub Releases](https://github.com/hamzahamidi/local-ai-kit/releases) and use the workstation lock attached to that release.

```sh
tag=v0.2.0
git clone --branch "$tag" --single-branch git@github.com:hamzahamidi/local-ai-kit.git
cd local-ai-kit
mkdir -p .local
gh release download "$tag" --pattern workstation.lock.json --dir .local
./scripts/ai-kit restore --input .local/workstation.lock.json --yes
./scripts/verify-offline
```

## Back up verified pins

```sh
mkdir -p .local/backup
./scripts/ai-kit export --output .local/backup/workstation.lock.json
git rev-parse HEAD > .local/backup/checkout.txt
```

The export checks installed runtime versions and hashes each selected model file. Save the lock and checkout revision together. The lock includes model repositories, revisions, file digests, and runtime pins. It contains no prompts, generated assets, credentials, or absolute paths. Back up private assets separately if you need them.

## Restore or roll back

Use a checkout that matches the saved pins. The 48 GiB Apple Silicon profile requires Python 3.11 and uv. Install system prerequisites for the selected workflows, including FFmpeg for transcription and Xcode command line tools for PDF review and Whisper builds.

```sh
./scripts/ai-kit restore --input .local/backup/workstation.lock.json
./scripts/ai-kit restore --input .local/backup/workstation.lock.json --yes
./scripts/ai-kit verify
```

The first command prints a plan. Applying it checks cached weights, installs missing runtimes in the checkout, and downloads only missing pinned files. A different existing environment stops the restore. Use a separate checkout for a different release. `--offline` requires cached model files and cached Python wheels for runtimes that need installation. Rebuilding Whisper offline also requires the pinned source archive in `.local/whisper/whisper-v1.9.5.tar.gz`; see [transcription setup](transcription.md).

A [fresh install on the reference Mac](../benchmarks/fresh-install-apple-silicon.md) rebuilt all four runtimes and fetched all six snapshots from empty caches. Its offline checks covered both Qwen models and all four production recipes.

To roll back, reopen the previous checkout or create another checkout at the saved Git revision. Run `./scripts/ai-kit rollback --input /absolute/path/workstation.lock.json --offline --yes` there, then rerun the checks you need. The newer checkout remains available.

The [cross-release rollback check](../benchmarks/cross-release-rollback-apple-silicon.md) exercises an upgrade and rollback across two rembg pins with the same six model revisions.

## Review an upgrade

In a separate checkout at the reviewed revision, run:

```sh
mkdir -p .local
./scripts/ai-kit update --check --input /absolute/path/workstation.lock.json
./scripts/ai-kit upgrade --plan --input /absolute/path/workstation.lock.json \
  --output .local/proposed.lock.json
./scripts/ai-kit restore --input .local/proposed.lock.json
```

The comparison uses pins in the candidate checkout. If the plan looks right, apply it with `restore --yes`, rerun the affected smoke tests, and use the candidate checkout. During upgrades, retain the previous checkout and saved lock so the rollback remains reproducible.

## Inspect or remove an installation

Use `./scripts/ai-kit doctor` and `./scripts/ai-kit models` to see the runtimes and snapshots the checkout finds. Run `./scripts/verify-offline` for cached text and vision acceptance. Models live in the shared Hugging Face cache; removing the checkout's environments does not remove those files. Review any shared cache cleanup before deleting data. [Hugging Face cache documentation](https://huggingface.co/docs/huggingface_hub/en/guides/manage-cache)

To remove the toolbox, first save any required files from `.local/`, remove optional client registrations using the [integration guide](integrations.md), and remove the checkout. If you used a Git worktree, remove it through Git after saving those files. [Git worktree documentation](https://git-scm.com/docs/git-worktree)
