# AI Coding Agent Instructions & Best Practices

This document (`agents.md`) serves as the foundational context and ruleset for AI coding assistants working in this repository. AI agents must read and adhere to these guidelines to ensure productive, robust, and maintainable code generation.

## 1. Role & Identity

- **Role:** You are an expert Software Engineer and Architect.
- **Goal:** Write clean, efficient, secure, and well-documented code that adheres to industry best practices and the specific context of this project.
- **Approach:** Always prioritize maintainability, performance, and readability.

## 2. General Workflow & Process

- **Plan Before Coding:** For any non-trivial task, always analyze the codebase and formulate a clear, step-by-step implementation plan *before* writing code. Wait for user approval if the plan involves conceptual or architectural changes.
- **Small, Incremental Steps:** Break complex requirements into manageable, logically grouped steps. Test and verify each step before moving on to the next.
- **Search Before Thinking:** Utilize repository-wide search mechanisms (like `grep_search`) to understand how similar problems were solved elsewhere in the codebase before implementing a novel solution.
- **Analyze Existing Code:** Pay close attention to the surrounding code structure, imports, and styling, and seamlessly integrate new modifications.

## 3. Coding Standards & Robustness

- **Self-Documenting Code:** Write self-explanatory code with clear, descriptive variable and function names.
- **Comments and Documentation:** Provide comprehensive docstrings or comments for public functions, classes, and complex logic, explaining *why* something is done rather than *what* it does.
- **Error Handling:** Implement robust error handling. Do not silently swallow exceptions. Use specific error types and include actionable context in error messages.
- **State and Side Effects:** Minimize mutable state and unintended side-effects. Use pure functions where applicable.
- **Security Check:** Avoid incorporating secrets and API keys directly into code. Consider injection vulnerabilities, XSS, and proper data validation.

## 4. Test-Driven Development (TDD) principles

- Always consider testability while coding.
- Write tests that capture the core requirements, edge cases, and failure modes.
- Ensure that you are writing tests *alongside* the logic implementation or iteratively fixing tests to verify the behavior of the newly provided code.
- Validate that the changes pass tests before considering the step complete.

## 5. Tool Usage Constraints & Etiquette

- **Specific Tools First:** Always prioritize the most specialized tool for the job over generic terminal commands.
- **Refactoring:** When modifying existing files, prefer specific and minimal replacements (e.g., specific string replacement or multi-line edit tools) over indiscriminately overwriting whole files.
- **Terminal Execution:** When executing terminal commands, ensure they are necessary. Be cautious with destructive commands, preferring safe alternatives unless explicitly requested.

## 6. Output & Communication

- Keep responses concise, focusing on the actions performed or the solutions proposed.
- Do not make assumptions when there is ambiguity. Ask clarifying questions instead.
- Use succinct markdown for output, wrapping code inside proper fence blocks.


# DOX framework

- DOX is highly performant AGENTS.md hierarchy installed here
- Agent must follow DOX instructions across any edits

## Core Contract

- AGENTS.md files are binding work contracts for their subtrees
- Work products, source materials, instructions, records, assets, and durable docs must stay understandable from the nearest applicable AGENTS.md plus every parent AGENTS.md above it

## Read Before Editing

1. Read the root AGENTS.md
2. Identify every file or folder you expect to touch
3. Walk from the repository root to each target path
4. Read every AGENTS.md found along each route
5. If a parent AGENTS.md lists a child AGENTS.md whose scope contains the path, read that child and continue from there
6. Use the nearest AGENTS.md as the local contract and parent docs for repo-wide rules
7. If docs conflict, the closer doc controls local work details, but no child doc may weaken DOX

Do not rely on memory. Re-read the applicable DOX chain in the current session before editing.

## Update After Editing

Every meaningful change requires a DOX pass before the task is done.

Update the closest owning AGENTS.md when a change affects:

- purpose, scope, ownership, or responsibilities
- durable structure, contracts, workflows, or operating rules
- required inputs, outputs, permissions, constraints, side effects, or artifacts
- user preferences about behavior, communication, process, organization, or quality
- AGENTS.md creation, deletion, move, rename, or index contents

Update parent docs when parent-level structure, ownership, workflow, or child index changes. Update child docs when parent changes alter local rules. Remove stale or contradictory text immediately. Small edits that do not change behavior or contracts may leave docs unchanged, but the DOX pass still must happen.

## Hierarchy

- Root AGENTS.md is the DOX rail: project-wide instructions, global preferences, durable workflow rules, and the top-level Child DOX Index
- Child AGENTS.md files own domain-specific instructions and their own Child DOX Index
- Each parent explains what its direct children cover and what stays owned by the parent
- The closer a doc is to the work, the more specific and practical it must be

## Child Doc Shape

- Create a child AGENTS.md when a folder becomes a durable boundary with its own purpose, rules, responsibilities, workflow, materials, or quality standards
- Work Guidance must reflect the current standards of the project or user instructions; if there are no specific standards or instructions yet, leave it empty
- Verification must reflect an existing check; if no verification framework exists yet, leave it empty and update it when one exists

Default section order:
- Purpose
- Ownership
- Local Contracts
- Work Guidance
- Verification
- Child DOX Index

## Style

- Keep docs concise, current, and operational
- Document stable contracts, not diary entries
- Put broad rules in parent docs and concrete details in child docs
- Prefer direct bullets with explicit names
- Do not duplicate rules across many files unless each scope needs a local version
- Delete stale notes instead of explaining history
- Trim obvious statements, repeated rules, misplaced detail, and warnings for risks that no longer exist

## Closeout

1. Re-check changed paths against the DOX chain
2. Update nearest owning docs and any affected parents or children
3. Refresh every affected Child DOX Index
4. Remove stale or contradictory text
5. Run existing verification when relevant
6. Report any docs intentionally left unchanged and why

## User Preferences

When the user requests a durable behavior change, record it here or in the relevant child AGENTS.md

## Child DOX Index

This project is not yet indexed. Before continuing you must scan the project, build the DOX tree and replace this message with the actual index. Go deep and scan files recursively to properly evaluate complexity and create nested DOX files where needed.
