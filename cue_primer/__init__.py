"""cue-primer: Zero-persona, token-budgeted domain cue-priming hook for coding agents."""

from .config import Config, load_config, save_config
from .engine import PrimeResult, prime_prompt

__version__ = "0.1.0"
__all__ = ["Config", "PrimeResult", "__version__", "load_config", "prime_prompt", "save_config"]
