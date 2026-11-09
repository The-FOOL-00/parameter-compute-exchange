"""ptc — parameter–test-time-compute exchange study package.

Backend-agnostic: identical client code talks to vLLM or llama.cpp
(llama-server), both OpenAI-compatible. Everything is manifest-driven and
resumable at the item level; killing a sweep mid-run is lossless.
"""
__version__ = "0.1.0"
