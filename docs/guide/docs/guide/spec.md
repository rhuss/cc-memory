# Guide spec: The cc-memory guide

Format antora, rigor standard, in the repository `rhuss/cc-memory` under `docs/guide/`. The README is not changed. There is no internal part and there are no registered inputs. All facts come from the pinned sources in `baseline.yaml` (`cc-memory`, `marketplace`) and from the public documentation of Claude Code, Obsidian, and uv (`url:` entries).

## Why

**Problem.** Claude Code writes down what it learns about you and your work, one folder of notes per project. The notes pile up without maintenance and contradict each other over time, and what Claude learned in one project stays locked in that project. (`cc-memory:README.md:5`, `cc-memory:README.md:43-57`)

**Outcome.** Your notes stay current, because old and unused ones come up for review instead of staying forever. A rule that you taught Claude in several projects becomes one concept that Claude sees at the start of a session in each of them. You can read, search, and correct all of it as plain files in one folder. (`cc-memory:README.md:43-57`, `cc-memory:README.md:85-93`)

**Use cases.**
- You correct Claude for the same habit in your API project, your web project, and your scripts. Distillation finds the shared pattern and turns it into a concept for all three. (`cc-memory:memory/skills/distill/SKILL.md`)
- You have months of notes and no idea which ones still hold. The sync flags old and unused ones, and triage takes you through them one at a time. (`cc-memory:memory/scripts/sync-memory-to-obsidian.py`, `cc-memory:memory/skills/triage/SKILL.md`)
- You want to see everything Claude has noted about your work. The vault collects it in one folder with an index. (`cc-memory:memory/scripts/sync-memory-to-obsidian.py`)

**Components.**
- Claude Code auto memory: notes that Claude writes for itself from your corrections and preferences, kept per project as Markdown files with an index, `MEMORY.md`, that is loaded at session start. (`url:https://code.claude.com/docs/en/memory`)
- cc-memory: a Claude Code plugin that collects these notes from all projects, tracks their age and use, and helps you to clean them up and combine them. (`cc-memory:README.md:1-5`, `cc-memory:memory/.claude-plugin/plugin.json`)
- Memory vault: an ordinary folder of Markdown files into which cc-memory copies the notes and writes the concepts and the index. (`cc-memory:README.md:341-363`)
- Obsidian (optional): a Markdown editor and knowledge base app that opens such a folder, follows its links, and shows them as a graph. (`url:https://obsidian.md/help/obsidian`)

**Fit.** Claude Code writes the notes during a session. When the session ends, it calls a hook that starts the cc-memory sync script, which works without Claude: it updates the usage data, flags old notes, copies changed ones to the vault, and writes a Knowledge section into the `MEMORY.md` of the projects that contributed to a concept or insight. The five commands run inside a session, with Claude doing the reading and judging. (`cc-memory:README.md:167-200`, `cc-memory:memory/scripts/sync-memory-to-obsidian.py`)

**Why this combination.** The built-in memory needs no setup and is enough for a single project with about a dozen notes. cc-memory costs an installation, a hook, and commands that you run now and then. It pays off when you work in several projects and collect notes faster than you can review them. Everything stays on your machine as Markdown, so the notes remain readable when you stop using the plugin. (`cc-memory:README.md:27-41`, `cc-memory:README.md:59`)

**Status and limits.** cc-memory has the version number that `plugin.json` states and an MIT license. The vault is the folder `~/claude-vault` unless you choose another one, and it has to exist before the first sync. Distillation and lint read the notes with Claude, so a very large collection has to be handled topic by topic. (`cc-memory:memory/.claude-plugin/plugin.json`, `cc-memory:LICENSE`, `cc-memory:memory/scripts/sync-memory-to-obsidian.py`, `cc-memory:memory/skills/distill/SKILL.md`)

## Purpose

A developer who uses Claude Code in several projects can decide whether cc-memory is worth the effort, set it up without risk to their settings, and work with it from the first sync to the first concepts. An experienced user can put the vault where they want it, tune what Claude sees, and measure whether the notes change Claude's behavior.

## Readers and their paths

- **Developer** (`use`): start page, "When it pays off", install, first weeks, then the command pages as needed, troubleshooting.
- **Experienced user** (`adapt`): start page, "How it works", section overview, configuration, vault, knowledge surfacing, evaluation, reference.

## Decisions for the whole guide

1. **Code before README.** Where the README and the code disagree, the page describes what the code does. The README stays as it is; each contradiction is collected as an upstream finding.
2. **The normal installation.** `/memory:sync` and `make install` register the hook through one script, `memory/scripts/register-hook.sh`, which keeps the other settings, leaves a backup, and sets a timeout. The installation page uses this way and adds no block of its own.
3. **One vault for all parts.** Every part takes the folder from the sync script (`--output-dir`). The main path creates `~/claude-vault`; a link or `OBSIDIAN_VAULT` leads to another folder.
4. **Invented examples only.** User `dev`, projects `shop-api`, `shop-web`, and `infra-scripts` under `~/code/`, vault `~/claude-vault` (an own folder: `~/notes`), concept `look-before-you-change`. Output comes from a container without access to a real home folder. The names of the README's own example concepts are not used as if they were the reader's.
5. **Long dashes in output.** The scripts print a long dash in Knowledge entries. The guide prints a hyphen there and says so once, on the reference page for files.

## Pages

Overview (voice `reasoning`)
1. `index` Start page, after the start page shape of the overview contract: the reader's situation, "Start here" for both readers, use cases, the parts, how they fit (diagram `01-knowledge-cycle`), ways to use it, status and limits, where to go next.
2. `overview/when-it-pays-off` What the built-in memory does well, what it does not do, signs that you need more, what cc-memory costs, how to stop using it.
3. `overview/how-it-works` The three connections to Claude Code (hook, commands, `MEMORY.md`), the phases of the sync, which work Claude does and which the script does (diagram `01-knowledge-cycle`).
4. `overview/memory-lifecycle` States of a memory, usage data and what it really counts, the rules that flag a memory, ways back to active, deletion and the copy in the vault (diagram `02-memory-lifecycle`).

Use cc-memory (voice `tutorial`)
5. `use/index` Section overview: what the reader achieves, the first action, the weekly rhythm.
6. `use/install` Requirements, plugin, vault folder, hook, optional instructions for `~/.claude/CLAUDE.md`, checks, updates, removal.
7. `use/first-weeks` From the first sync to the first concepts: first day, first week, first triage, first distillation, what Claude sees afterwards.
8. `use/sync` Manual sync, what it does, full sync, reading the log.
9. `use/triage` Automatic and interactive pass, the four choices, what is final.
10. `use/lint` Contradictions, orphans, gaps, what to do with the report, difference from triage and distill.
11. `use/distill` When, consolidation, contradictions, concepts, topic runs, what it changes without asking, what to back up.
12. `use/insight` What an insight is, the three tests, the file, how it surfaces.
13. `use/troubleshooting` By symptom: hook, vault not found, settings file missing or not valid JSON, notes not loaded, missing Knowledge section, two vault folders, misleading warnings, evaluation without differences.

Adapt cc-memory (voice `technical`)
14. `adapt/index` Section overview: what can be adapted and where each setting takes effect.
15. `adapt/configuration` Which part reads which setting, variables in the `env` block of `settings.json`, staleness thresholds, values in `config.yaml` that have an effect.
16. `adapt/vault` Structure, use without Obsidian (files, `rg`, git), use with Obsidian (properties, graph, a self-made base for review), wikilinks and their limits, moving the vault.
17. `adapt/knowledge-surfacing` Concept files, membership and projects, context tags, triggers, relationships between concepts, how to change an entry.
18. `adapt/evaluation` What the evaluation measures, corpus analytics, synthetic probes, layers, comparison, what a run does to memory folders and what it costs.

Reference (voice `reference`)
19. `reference/commands` The five commands, make targets, sync script, evaluation script with all options and probes.
20. `reference/configuration` Every variable and every key of `config.yaml`: default, who reads it, effect.
21. `reference/files` Front matter of memories, vault copies, concepts, and insights; folders and files; format of a Knowledge entry; log messages.

## Diagrams

- `01-knowledge-cycle`: session, memory files per project, SessionEnd hook with sync script, vault (copies, concepts, insights, index), the commands run by Claude, the Knowledge section in `MEMORY.md`, the next session. Used by `index` and `overview/how-it-works`.
- `02-memory-lifecycle`: active, questioned with its reasons, back to active, deleted, and the copy that stays in the vault. Used by `overview/memory-lifecycle`.

## Captured visuals

None. The sync prints almost nothing, the five commands need a signed-in Claude Code session, and Obsidian is a desktop app that cannot be started in a throwaway container. The pages show real output as text from a container with invented notes.

## Experimental content

None. The repository has no open change requests.

## Publishing

GitHub Pages at `https://rhuss.github.io/cc-memory/` through `.github/workflows/guide-pages.yml`, added at the end of the run. No scheduled drift check.

## Open questions

None. The author approved the Why card, the pages, and decision 1 on 2026-12-24. Decisions 2 and 3 were replaced after the author fixed the plugin, and the diagrams move to the end of the run.
