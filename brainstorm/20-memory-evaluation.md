# Brainstorm: Memory System Evaluation

**Date:** 2026-07-02
**Status:** active

## Problem Framing

cc-memory has a working pipeline: memories accumulate, distill forms concepts, knowledge surfaces in sessions, activation tracks usage, context hints filter relevance. Six specs are implemented. But there is no evidence that any of this makes the agent meaningfully better at its job.

The evaluation challenge is fundamental: in Claude Code, "memory" is not memory in the human sense. It is **persistent context injection**. The LLM gets additional text in its prompt. There is no recall, no associative retrieval, no forgetting curve. The file Claude reads is just more context. So the evaluation question is: **does curated, cross-project, lifecycle-managed context produce better agent behavior than raw accumulated context (or no context at all)?**

Three layers to evaluate:

1. **Personal validation**: Does cc-memory make the user's sessions measurably better?
2. **Generalizable evidence**: Could someone else look at the data and be convinced?
3. **System health metrics**: Is the memory pipeline itself working well?

### What "better" could mean

- Claude avoids repeating a mistake it has a feedback memory about (em-dashes, staccato writing)
- Claude applies a pattern learned in project A when working in project B (cross-project transfer)
- Claude starts sessions faster by already knowing preferences and context
- Claude skips irrelevant knowledge and focuses on what matters for the current task
- The memory corpus stays clean over time instead of degrading

### Constraints

- The user wants narrative-first presentation with supporting evidence
- Concrete before/after examples are the strongest evidence format
- Quantitative data is a bonus if achievable
- The evaluation should cover both existing features and future ones (like global selective memory)

## Approaches Considered

*Approaches not yet fully explored. This brainstorm reached decision on framing but needs a follow-up session to propose and compare evaluation approaches.*

### Candidates identified so far

**Before/after comparison (replay attacks)**: Take a real task, run it with and without memory, compare outputs. Semi-controlled, produces concrete examples. Challenge: isolating the memory effect from other context (CLAUDE.md, project files).

**Living instrumentation**: Add lightweight scoring to the sync hook. After each session, record whether memories were referenced, whether feedback memories prevented errors, whether concepts surfaced and were used. Data accumulates over time. Challenge: what to measure and how to detect "memory prevented an error" automatically.

**Corpus analytics**: Measure the health of the memory system itself. Concept coverage (what percentage of memories contribute to concepts), activation distribution (are memories actually being used or just accumulating), staleness rate, contradiction frequency. Not directly about agent behavior but about system quality.

**Synthetic benchmarks**: Design tasks with known correct behavior (e.g., "write a paragraph without em-dashes") and run them with/without the relevant memory. Controlled but artificial. Could work well for specific feedback memories.

## Decision

Not yet reached. The framing is clear (persistent context injection, three evaluation layers), but the approaches need a dedicated exploration session.

## Key Requirements

- Evaluation must cover all three layers (personal, generalizable, system health)
- Before/after examples are the primary evidence format
- Must be practical to run (not a research project requiring months of setup)
- Should produce results that work for a blog post or README
- Should evaluate both existing features and future global memory

## Open Questions

- Can we automatically detect "memory prevented an error"? Or does this require human judgment?
- How to isolate the memory effect from CLAUDE.md and project-level CLAUDE.md?
- Is it possible to run Claude Code sessions programmatically for A/B testing, or does evaluation have to be observational?
- What metrics would be convincing to someone who has never used the system?
- Should the evaluation be a one-time study or an ongoing instrumented system?
- How does the evaluation approach change when global selective memory (brainstorm #19) is implemented?

## Relationship to Prior Work

| Prior Brainstorm/Spec | Relationship |
|---|---|
| #19 Global Selective Memory | The evaluation should cover global memory once implemented |
| 004 Activation Provenance | Activation data is a proxy metric for memory usefulness |
| 006 Context-Aware Surfacing | Context hints are testable: does Claude filter correctly? |
