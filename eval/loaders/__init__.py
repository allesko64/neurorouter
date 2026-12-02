from __future__ import annotations

from eval.loaders.aime import load_aime
from eval.loaders.bbh import load_bbh
from eval.loaders.humaneval import load_humaneval
from eval.loaders.simpleqa import load_simpleqa

__all__ = ["load_bbh", "load_aime", "load_humaneval", "load_simpleqa"]
