# Offline workstation restore check

The M5 Pro reference Mac exported a lock for six cached model snapshots totaling 31,444,420,511 bytes and four runtime families. Export recomputed model file SHA-256 digests and checked the installed runtime versions. The lock contains the recorded pins and relative model file names.

A disposable checkout started with none of the four environments present. It reused the existing model and Python package caches and the pinned whisper.cpp source archive. With process networking denied, restore created the MLX, MFLUX, and rembg environments and built the Whisper executable from the recorded source commit. All six snapshots passed verification. No replacement weights were needed.

The restored checkout produced the Qwen text marker, a transparent FLUX.2 and BiRefNet icon, and a VoxCPM2 WAV that Whisper transcribed to its intended words. The saved lock also passed the rollback command. This rollback check used the same verified lock because the reference machine has one complete pin set.

The update check found no changes for the same lock. A separate dry run changed one revision in a simulated prior lock. The upgrade planner reported exactly that revision change, and restore refused to use the edited lock in the current checkout. Offline restore with an empty model cache failed before installation.

This check covers a fresh checkout with cached artifacts and the reference machine's existing system dependencies. Separate checks cover [empty caches](fresh-install-apple-silicon.md) and [rollback between different upstream runtime pins](cross-release-rollback-apple-silicon.md) on the reference Mac. An install on another Mac and rollback between published LocalAIKit releases remain unverified. [Maintenance instructions](../docs/maintenance.md)
