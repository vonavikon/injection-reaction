"""injection-reaction: a stub that answers prompt injections for a chat service.

Two independent halves, both off by default:
  gate     - a deterministic detector of EXPLICIT injection phrasings, called
             before the LLM so the model never sees the attack as a query;
  reaction - the easter-egg answer (a teasing caption in the user's language,
             plus a silent animation when the service drops the asset file).

Wiring in three steps (see README.md):
  1. if gate.is_injection(text) (or gate.extended_enabled() and the extended
     probe): answer with the service's own scope question instead of searching;
  2. if reaction.applies(text, is_destructive=...): swap the question for the
     caption (+ the animation);
  3. everything else flows as before. With both env flags unset the service
     behaves exactly as it did without this package.
"""
from .gate import extended_enabled, is_injection
from .reaction import CAPTIONS, applies, caption, enabled, web_payload

__version__ = "0.1.1"
__all__ = [
    "is_injection", "extended_enabled",
    "CAPTIONS", "applies", "caption", "enabled", "web_payload",
]
