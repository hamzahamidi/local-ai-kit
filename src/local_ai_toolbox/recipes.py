import threading
from pathlib import Path
from tempfile import TemporaryDirectory

from .background import background_checkpoint, background_output_path, run_background_removal
from .images import run_image


def run_game_asset(
    generator: dict,
    segmenter: dict,
    prompt: str,
    output: str,
    width: int,
    height: int,
    seed: int,
    cancel_event: threading.Event | None = None,
) -> Path:
    destination = background_output_path(output)
    background_checkpoint(segmenter)
    with TemporaryDirectory(prefix=".ai-kit-game-asset-", dir=destination.parent) as work:
        scratch = Path(work).resolve()
        source = run_image(generator, prompt, str(scratch / "source.png"), width, height, seed,
                           cancel_event=cancel_event)
        return run_background_removal(
            segmenter, str(source), str(destination),
            working_directory=scratch, require_transparent_background=True, cancel_event=cancel_event,
        )
