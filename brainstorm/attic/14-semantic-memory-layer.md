# Brainstorm: Semantic Memory Layer

**Date:** 2026-06-17
**Status:** parked

## Problem Framing

Brainstorm #13 (distillation and concepts) establishes a file-based concept system with text-approximated relationships and qualitative fuzzy membership. This works for small corpora but has inherent limitations:

- **Concept relationships** are wikilinks with context annotations, not similarity scores. Relevance in a given context is left to Claude's judgement at recall time rather than computed.
- **Fuzzy membership** uses qualitative labels (core/related/peripheral) rather than continuous distance from a concept center.
- **Recall** relies on Claude reading files and reasoning about relevance, not querying by similarity to the current working context.
- **Scalability**: As the corpus grows, loading everything into Claude's context window becomes impractical.

The blog post ["From Context to Dreams"](https://next.redhat.com/2026/06/01/from-context-to-dreams-architecting-memory-for-ai-agents/) describes long-term semantic memory as embeddings in vector databases with graph metadata. This brainstorm explores adding that layer to cc-memory.

## Scope

This brainstorm covers the infrastructure needed to move from file-based approximations to real similarity-based operations:

- **Embedding storage**: Local vector store for memory and concept embeddings
- **Similarity search**: Query memories and concepts by semantic similarity to a working context
- **Context-dependent recall**: Concept relationships weighted by the current task's embedding
- **Continuous membership**: Replace qualitative distance with embedding-based distance from concept center
- **MCP server**: Approach C from brainstorm #13, providing memory tools that Claude can call

## Approaches to Explore

### MCP Server with Local Embeddings

A lightweight local MCP server that:
- Indexes all memory files and concept files on startup
- Generates embeddings via a local model (e.g., nomic-embed, all-MiniLM)
- Stores embeddings in SQLite with vector extensions (sqlite-vec) or a local vector DB
- Provides tools: `memory_search`, `memory_similar`, `concept_recall`, `concept_neighbors`
- Markdown files remain the source of truth; the embedding index is a derived cache

### Integration with Existing Projects

Projects to evaluate:
- **Mem0**: Memory layer with extraction and recall, mentioned in the blog post
- **Graphiti/Zep**: Graph-based memory with temporal awareness
- **LLM-Wiki** (Karpathy): Wiki-style knowledge compilation
- **MemoryHub**: Red Hat's own memory hub project

### Hybrid: File-Based + Embedding Index

Keep the file-based concept format from brainstorm #13 as the human-readable layer. Add an embedding index alongside it that powers similarity queries. The MCP server reads files but queries the index.

## Parked Reason

Building the file-based concept system first (brainstorm #13) provides the data format and usage patterns needed to design the semantic layer well. Premature infrastructure would be designed without understanding how concepts are actually used.

## Prerequisites Before Unparking

- Brainstorm #13 implemented: `/memory:distill` working, concepts being generated
- Real usage data: How many concepts form? How are they recalled? What queries are common?
- Corpus size assessment: Is the file-based approach actually hitting limits?

## References

- Brainstorm #12: [cc-memory plugin](12-cc-memory-plugin.md) (packaging, completed)
- Brainstorm #13: [Distillation and concepts](13-distillation-and-concepts.md) (file-based concept system)
- Blog post: [From Context to Dreams: Architecting Memory for AI Agents](https://next.redhat.com/2026/06/01/from-context-to-dreams-architecting-memory-for-ai-agents/)
