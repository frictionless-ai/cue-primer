"""cue-primer: Dynamic opt-in skill for zero-persona operational methodology & MLP feature priming."""

from .arg_parser import SkillInvocation, parse_skill_args
from .config import Config, load_config, save_config
from .engine import PrimeResult, prime_prompt, prime_skill_invocation

__version__ = "0.6.0"
__all__ = [
    "Config",
    "PrimeResult",
    "SkillInvocation",
    "__version__",
    "load_config",
    "parse_skill_args",
    "prime_prompt",
    "prime_skill_invocation",
    "save_config",
]
