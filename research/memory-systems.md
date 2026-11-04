# Agent Memory Systems: Landscape Research

**Date**: 2026-06-22
**Source**: Anthropic Memory Tool docs, MemOS papers, public agent memory research (see References)
**Purpose**: Evaluate the agent memory landscape through a Hofstadter lens. cc-memory's endgoal is a system that embodies the ideas in "Surfaces and Essences": analogy as the core cognitive operation, concepts formed by detecting structural similarity across different domains.

## The Hofstadter Frame

Most memory systems solve retrieval: "find me something similar to what I'm looking at." That operates at the **surface** level, matching keywords, embeddings, or explicit tags.

cc-memory's ambition is deeper: detect that "read config before invoking a tool" and "validate OG image before posting to social media" share the same **structural pattern** despite completely different surfaces. In Hofstadter's terms, this is analogy-making, the fundamental act of cognition. Every concept ("verify-before-act", "respect-user-state", "pipeline-discipline") is a category formed by recognizing structural invariants across varied instances.

The landscape research question isn't "which system should we adopt?" It's **"which systems have pieces that could strengthen the analogy-making pipeline?"**

### What cc-memory already does (Hofstadter-aligned)

1. **Memory accumulation**: Episodic and semantic memories written during sessions
2. **Concept formation** (distill Phase 2): Detect structural patterns across 2+ projects with 3+ supporting memories. Classify membership as Core/Related/Peripheral (distance from the pattern's essence).
3. **Concept evolution**: Concepts gain and lose members across distillation runs, tracking how understanding deepens.
4. **Knowledge surfacing**: Concepts injected into project MEMORY.md so relevant patterns are available in working memory.

### What's missing (the remix targets)

1. **Automatic pattern detection**: Currently, distill uses the LLM to identify patterns. No formal analogy mechanism exists. The LLM is the analogy engine, which works but is opaque and non-reproducible.
2. **Activation dynamics**: No notion of memory "temperature" (how recently/frequently accessed). All memories are equally available.
3. **Consolidation depth**: Distill merges duplicates and forms concepts, but doesn't do deeper restructuring (splitting concepts that have grown too broad, detecting hierarchies between concepts).
4. **Contradiction as signal**: Contradictions are flagged for resolution, but in Hofstadter's framework, productive tension between analogies is where new concepts emerge.

## Landscape Systems as Building Blocks

### Tier 1: Systems with pieces cc-memory should learn from

#### MemOS (arxiv 2507.03724)
**What it is**: A "memory operating system" that treats memory as a manageable system resource. Unifies plaintext, activation-based, and parameter-level memories.

**Key concept: MemCube**. An atomic unit that encapsulates both memory content AND metadata (provenance, versioning, type). MemCubes can be composed, migrated, and fused over time, enabling transitions between memory types.

**What to remix for cc-memory**:
- **MemCube metadata model**: cc-memory's frontmatter (name, type, status, last-validated) is a primitive version. MemCube adds provenance chains (which session created this, which distill modified it), version history, and type fluidity (a memory can transition from episodic to semantic as it matures).
- **Memory fusion**: MemCubes can be fused, meaning two memories merge into one with combined provenance. cc-memory's distill merge is a manual version. MemOS formalizes the fusion operation.
- **Scheduling**: MemOS has a scheduler that decides which memories to promote to working memory. cc-memory's Knowledge section is a static version. A dynamic scheduler could prioritize based on current task context.

#### EverMemOS (arxiv 2601.02163)
**What it is**: A self-organizing memory OS with an "engram-inspired lifecycle." Three phases: Episodic Trace Formation, Semantic Consolidation, Reconstructive Recollection.

**Key concept: MemScene**. Groups of related MemCells organized into thematic clusters. The consolidation phase distills stable semantic structures from episodic traces.

**What to remix for cc-memory**:
- **MemScene as concept precursor**: cc-memory's concepts ARE MemScenes, just formed via LLM analogy instead of algorithmic clustering. EverMemOS's consolidation algorithm could inform a more systematic pre-clustering step before the LLM does pattern detection.
- **Foresight signals**: MemCells include time-bounded "Foresight" signals, predictions about what will be relevant soon. cc-memory has nothing equivalent. A "this concept is likely relevant to your next task" signal would improve Knowledge surfacing.
- **User profiling from memory**: EverMemOS builds user profiles from accumulated interactions. cc-memory's `user` type memories are manually written. Could they be auto-derived?

#### MemoryOS (arxiv 2506.06326)
**What it is**: Hierarchical storage (short/mid/long-term) with dynamic updates between tiers. Short-to-mid uses FIFO, mid-to-long uses "segmented page organization."

**What to remix for cc-memory**:
- **Tiered promotion**: Memories that survive multiple sessions and prove useful could be automatically promoted from project-scoped to cross-project concepts. Currently this requires manual distill runs.
- **FIFO pressure**: Short-term memories that aren't referenced within N sessions could be automatically questioned, creating triage pressure. The staleness detector does age-based questioning, but usage-based questioning would be smarter.
- **49% F1 improvement**: Their benchmark numbers suggest structured memory management dramatically outperforms flat storage. cc-memory should benchmark distill's impact similarly.

#### semantic-memory (Grimm Greysson)
**What it is**: Python/MCP retrieval engine using cognitive science models. ACT-R activation, Bayesian confidence, Hebbian co-activation.

**What to remix for cc-memory**:
- **ACT-R activation**: Balances recency and access frequency. Memories the agent actually uses stay "hot," while old noise decays. cc-memory's `last-validated` is a crude proxy. ACT-R would give memories a continuous temperature score.
- **Bayesian confidence**: If a new memory contradicts an old one, the old one's confidence drops. If it confirms, confidence rises. This is exactly what cc-memory's contradiction detection should do, but probabilistically rather than binary (questioned/active).
- **Hebbian co-activation**: "Neurons that fire together wire together." Querying two memories in the same session creates an associative link. cc-memory's concept membership is a manual version. Hebbian links could auto-suggest concept membership candidates.

### Tier 2: Systems with relevant architecture patterns

#### Mem0
**What it is**: Multi-tier memory with user/agent/session scoping. Graph memory via Neo4j.

**What to learn**:
- **Graph memory**: Relationships between memories as first-class entities. cc-memory uses wikilinks ([[name]]) which are flat references. A graph could represent "this concept is a specialization of that concept" or "these two memories are in tension."
- **Scoping model**: user_id, agent_id, app_id, run_id dimensions. cc-memory only has user and project scoping. If cc-memory ever supports multi-agent or team scenarios, Mem0's scoping model is the reference.

**Limitation**: Mem0's retrieval is embedding-based similarity, not structural analogy. It finds surface-similar memories, not structurally analogous ones.

#### Letta/MemGPT
**What it is**: The original "memory as OS" paper. Tiered memory with explicit paging between context window (RAM), recall store (page file), and archival store (disk).

**What to learn**:
- **Agent-managed paging**: The agent itself decides what to page in/out of working memory via function calls. cc-memory's Knowledge section is a static index; Letta lets the agent dynamically manage what's in context.
- **Core memory blocks**: Labeled blocks (persona, human, project) with character limits. The agent actively maintains these. cc-memory's MEMORY.md index serves a similar purpose but isn't agent-maintained at runtime.

#### Zep/Graphiti
**What it is**: Temporal knowledge graphs for agent memory. Strong on relationship tracking and temporal reasoning.

**What to learn**:
- **Temporal edges**: Relationships have timestamps and can expire. cc-memory's concept membership is static until the next distill. Temporal edges would let concepts naturally age out members.
- **Entity extraction**: Automatically extracts entities and relationships from conversations. Could feed concept formation with structured candidates.

#### Engram (DeepSeek)
**What it is**: Research paper on memory consolidation for LLMs.

**What to learn**: Need to read the paper in detail. The name suggests engram-level memory traces, which aligns with Hofstadter's view of memory as distributed patterns rather than discrete records.

### Tier 3: Context for positioning (not building blocks)

#### Cloud-only systems
- **AWS AgentCore**, **Google Memory Bank**, **OpenAI server-side**, **Codex**: Managed memory services. Not viable for disconnected environments. Their API designs inform what customers will expect but their architectures don't transfer.

#### Database-native
- **Oracle AI Agent Memory**: Highest governance maturity. Per-record audit, erasure, scope isolation at the storage layer. If cc-memory ever needs enterprise governance features, Oracle's model is the reference.

#### Anthropic Memory Tool
Client-side file-based API (view/create/str_replace/insert/delete/rename). Validates cc-memory's approach. The tool is the primitive; cc-memory is the management layer. Could potentially serve as the API layer for cc-memory's storage.

#### Genie Ontology (Databricks)
Context management product released at MLflow conference (June 2026). Not open source. Focused on enterprise context, not agent memory per se. Worth tracking for competitive positioning.

## The Remix: cc-memory Evolution Roadmap

### Phase A: Strengthen the analogy engine (current distill)

**Borrow from**: semantic-memory (activation dynamics), EverMemOS (pre-clustering)

1. Add **activation scores** to memories. Track how often each memory is referenced in sessions (via the sync hook's session analysis). Memories with high activation are candidates for concept promotion. Memories with zero activation over N sessions are candidates for questioning.

2. Add **pre-clustering** before concept detection. Before the LLM scans for structural patterns, group memories by semantic similarity (embedding-based) to create candidate clusters. The LLM then evaluates whether clusters share structural patterns (the Hofstadter step) rather than scanning the full corpus.

3. Add **contradiction as creative signal**. When two memories contradict, don't just flag for resolution. Ask: "What higher-level concept would reconcile both?" This is how Hofstadter's analogy-making creates new categories.

### Phase B: Dynamic memory lifecycle

**Borrow from**: MemOS (MemCube metadata), MemoryOS (tiered promotion), Letta (agent-managed paging)

4. Enrich frontmatter with **provenance and activation metadata**: `created-in-session`, `referenced-count`, `last-referenced`, `activation-score`. The staleness detector uses activation score instead of (or alongside) age.

5. Add **automatic promotion**: Memories referenced across 3+ projects in 2+ sessions automatically become concept candidates, surfaced in the next distill run. No manual detection needed.

6. Add **dynamic Knowledge surfacing**: Instead of a static Knowledge section, use task context to select which concepts are relevant. When the current task involves "writing blog content," surface "authentic-voice" but not "pipeline-discipline."

### Phase C: Structured concept relationships

**Borrow from**: Zep/Graphiti (temporal edges), Mem0 (graph memory), Cognee (knowledge graphs)

7. Represent **concept hierarchies**: "search-before-create" is a specialization of "verify-before-act." Currently this is a prose annotation in the concept file. A formal hierarchy enables inheritance (if verify-before-act applies, all specializations apply too).

8. Add **concept tension edges**: Two concepts that apply in the same context but pull in different directions (e.g., "pipeline-discipline" says "don't stop" but "respect-user-state" says "do prompt for destructive actions"). The tension boundary IS the interesting design space. Making this explicit helps the LLM navigate trade-offs.

9. Add **temporal concept evolution**: Track how concepts' membership and strength change over distillation runs. A concept that keeps gaining members is becoming a core principle. One that's losing members may be splitting into more specific sub-concepts.

## CoALA Taxonomy Mapping

| Type | Question | cc-memory Now | cc-memory Future |
|------|----------|--------------|-----------------|
| **Working** | "What am I reasoning about now?" | Context window + MEMORY.md index | Dynamic Knowledge surfacing (Phase B.6) |
| **Episodic** | "What happened in past sessions?" | Feedback/project memories with session origin | + activation scores, provenance (Phase B.4) |
| **Semantic** | "What is durably true?" | User/reference memories, concepts | + concept hierarchies, tension edges (Phase C) |
| **Procedural** | "How should I do things?" | CLAUDE.md, skills, concept patterns | + dynamic procedure selection based on context |

## Governance and Security

### Scope Isolation

| Scope | cc-memory Implementation |
|-------|--------------------------|
| User | All memories per-user (under ~/.claude/) |
| Project | Memories scoped to project directories |
| Cross-project | Concepts and insights in shared Obsidian vault |
| Agent | Not applicable (single-agent harness) |

### Adversarial Threats (OWASP ASI06)

- **MINJA Attack**: >95% injection success via query-only interaction
- **MemoryGraft**: Implants malicious "successful experiences" into long-term memory
- **Memory contamination**: 87% downstream poisoning within 4 hours in multi-agent systems

**cc-memory exposure**: Low. Memories are user-authored via Claude interaction, not ingested from external sources. The main vector is prompt injection causing Claude to write a malicious memory, mitigated by harness safety mechanisms. The file-based approach with human-reviewed lifecycle (triage/distill) is inherently more robust than vector-store approaches where poisoned embeddings are invisible.

## References

### Core Theory
- Hofstadter & Sander, *Surfaces and Essences: Analogy as the Fuel and Fire of Thinking* (2013)
- [CoALA: Cognitive Architectures for Language Agents](https://arxiv.org/abs/2309.02427) (Princeton, 2023)
- [Generative Agents](https://arxiv.org/abs/2304.03442) (Park et al., Stanford)

### Memory OS Papers
- [MemOS: A Memory OS for AI System](https://arxiv.org/abs/2507.03724)
- [Memory OS of AI Agent](https://arxiv.org/abs/2506.06326) + [github.com/BAI-LAB/MemoryOS](https://github.com/BAI-LAB/MemoryOS)
- [EverMemOS: Self-Organizing Memory OS](https://arxiv.org/abs/2601.02163) + [github.com/EverMind-AI/EverMemOS](https://github.com/EverMind-AI/EverMemOS)

### Systems and Tools
- [Anthropic Memory Tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool)
- [Your Harness, Your Memory](https://www.langchain.com/blog/your-harness-your-memory) (LangChain)
- [Memory Hub](https://github.com/redhat-ai-americas/memory-hub)
- [semantic-memory](https://github.com/GreyssonEnterprises/semantic-memory) (ACT-R + Bayesian + Hebbian)
- [Engram](https://github.com/deepseek-ai/Engram) (DeepSeek)
- [Mem0](https://mem0.ai) / [Letta/MemGPT](https://letta.com) / [Zep/Graphiti](https://www.getzep.com) / [Cognee](https://cognee.ai)
- [Genie Ontology](https://www.cio.com/article/4186154/from-rag-to-ontology-databricks-bets-on-context-as-the-key-to-trusted-ai-agents-2.html) (Databricks, context management)
