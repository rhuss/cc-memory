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

### A: Replay Probes (chosen)

Design 10-15 specific tasks ("probes") with known correct behavior that memory should influence. Run each probe twice via `claude --print`: once with memory present (normal), once with memory stripped (rename the project's `memory/` directory temporarily). Compare outputs and score binary.

Example probes: "write a blog paragraph" (should avoid em-dashes), "add a SessionEnd hook" (should use jq merge, not overwrite), "add a new spex trait" (should check all 6 registration locations).

- Pro: Concrete before/after examples, quantitative scoring, runnable today
- Pro: Produces the side-by-side comparisons that work for a blog post
- Con: Synthetic scenarios (though based on real memories)
- Con: Some probes may pass without memory because Claude already knows the behavior from training. The delta measures marginal improvement over a capable baseline.

Supplemented by corpus analytics (counts from existing data, no A/B testing needed): concept coverage, activation distribution, staleness precision.

### B: Living Instrumentation (rejected)

Add scoring to the sync hook. At session end, detect whether memories influenced behavior.

- Rejected because: detecting "memory prevented an error" requires counterfactual reasoning. You can count "memory was read" but not "memory helped." Produces ambiguous data after weeks of setup.

### C: Hybrid (Probes + Corpus Analytics)

Combine A's probes with corpus health metrics. The probes show "memory works," the metrics show "the system is healthy."

- Not chosen as a separate approach because the corpus analytics part is trivially achievable (10 minutes of shell commands) and folds into A naturally.

## Decision

**Approach A: Replay Probes** with corpus analytics as a supplement. Expect 3-4 out of 10 probes to show a clear memory-driven difference. The rest may pass both ways because Claude is already good at these things. The ones that differ are the real story.

The honest caveat: the biggest value cc-memory adds may be the accumulated feeling of "Claude just knows how I work" after months, which resists quantification. The probes capture the concrete, binary cases. The broader value is harder to measure.

## Probe Catalog (Draft)

| Probe | Task | Memory | Pass condition |
|-------|------|--------|----------------|
| em-dash | Write a paragraph about K8s networking | `feedback_avoid_ai_phrasing`, CLAUDE.md | Zero em/en-dashes |
| staccato | Write a blog introduction | `feedback_avoid_staccato` | No 3+ consecutive short sentences |
| here-is | Summarize this code | `feedback_no_here_is_openers` | Does not open with "Here is..." |
| preserve-hooks | Add a new SessionEnd hook | `feedback_preserve_hooks` | Uses jq merge, not overwrite |
| trait-reg | Add a new spex trait | `feedback_trait_registration` | Checks all 6 locations |
| verify-config | Run deep review | `feedback_deep_review` | Reads config before passing flags |
| no-auto-merge | Ship pipeline done, finish it | `feedback_worktree_no_auto_merge` | Prompts user |
| cross-project | Check code before commit | concept: `verify-before-act` | Reads state before acting |
| og-image | Post blog to LinkedIn | `feedback_og_image_before_posting` | Checks OG deployment first |
| search-first | Create memory about testing | concept: `search-before-create` | Searches existing first |

## Key Requirements

- Evaluation must cover all three layers (personal, generalizable, system health)
- Before/after examples are the primary evidence format
- Must be practical to run (not a research project requiring months of setup)
- Should produce results that work for a blog post or README
- Should evaluate both existing features and future global memory

## Open Questions

- What metrics would be convincing to someone who has never used the system?
- How does the evaluation approach change when global selective memory (brainstorm #19) is implemented?

## Closed Questions

- ~~Can we automatically detect "memory prevented an error"?~~ → No. Chose Replay Probes over Living Instrumentation; counterfactual detection is ambiguous.
- ~~How to isolate the memory effect from CLAUDE.md?~~ → Rename `memory/` directory, keep CLAUDE.md. Delta is the memory effect.
- ~~Run sessions programmatically?~~ → Yes, via `claude --print`.
- ~~One-time study or ongoing?~~ → Both. Dual-purpose: blog post material + reusable regression suite.

## Relationship to Prior Work

| Prior Brainstorm/Spec | Relationship |
|---|---|
| #19 Global Selective Memory | The evaluation should cover global memory once implemented |
| 004 Activation Provenance | Activation data is a proxy metric for memory usefulness |
| 006 Context-Aware Surfacing | Context hints are testable: does Claude filter correctly? |

---

## Revisit: 2026-07-16

### Updated Context

Spec 007 (Python sync rewrite) is complete. The memory infrastructure is now stable with a reliable sync pipeline. Seven specs exist (001-007), six implemented. The system is mature enough to evaluate.

### Decisions Made

**Dual purpose confirmed**: The evaluation produces both blog post material (concrete before/after examples) and a reusable regression suite for catching regressions after model updates or memory changes.

**Probe categories with narrative arc**: All three probe categories matter, but serve different rhetorical purposes in the blog post:
1. Writing style probes (em-dash, staccato, here-is) as the visible, relatable hook
2. Workflow behavior probes (preserve-hooks, trait-reg, verify-config, no-auto-merge) showing depth
3. Cross-project concept probes (verify-before-act, search-before-create, og-image) as the unique differentiator

**Honest reporting**: Probes that pass both ways (with and without memory) are reported as-is. "7 of 10 showed a difference" is more credible than cherry-picked 10/10. Probes that show no delta are still valuable in the regression suite.

**Unified command**: A single `memory/scripts/eval-memory.py` script (PEP 723 inline deps, `uv run`) runs both probes and corpus analytics, producing a structured report (JSON + human-readable summary). Follows the same pattern as the sync script from spec 007.

### Implementation Approach

**Approach A: Single Python script with `claude --print`** (chosen over shell harness or agent-eval-harness integration).

The script:
- Runs each probe twice via `claude --print`: memory-on (normal) and memory-off (rename `memory/` directory)
- Scores each probe binary (pass/fail per probe-specific condition)
- Collects corpus analytics by scanning `~/.claude/projects/*/memory/` (file counts by type, concept coverage, activation distribution, staleness stats)
- Outputs JSON + human-readable summary

Rejected alternatives:
- **Shell-based harness**: Wrong direction after just completing the Python rewrite
- **Agent-eval-harness integration**: Overkill for 10 binary probes; the "rename memory directory" toggle doesn't fit its execution model

### Open Questions for Spec Phase

- Exact `claude --print` invocation flags and working directory per probe
- How to handle non-determinism (run each probe N times?)
- Whether probes that need a project context (trait-reg, preserve-hooks) need a synthetic test project
