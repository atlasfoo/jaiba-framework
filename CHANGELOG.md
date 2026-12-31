# CHANGELOG

## v4.2.0 (2026-12-31)

### Feat

- **memory**: jaiba-memory-surface 2.0.0 with native Markdown and Split-Horizon

### Fix

- **memory**: close adversarial review findings
- **ask,fast**: read local work without a catalogue and flag handed-off copies
- **ask,fast**: locate executive artifacts by executive.storage
- **ask**: look up the active PRD in the Split-Horizon work-dir

## v4.1.1 (2026-12-13)

### Fix

- **configure**: drop --refs from ls-remote so the annotated-tag peel resolves the commit SHA
- **configure**: enforce pinned skill provenance and pin schema URLs via commitizen
- **memory**: quarantine external docs in create-memory and harden JAIBA4 codec
- **doctor**: neutralize fixture payloads and tighten section 4.5 boundaries
- **orca-orchestrator**: harden secret redaction, teardown checks, and mailbox quarantine

### Refactor

- **tests**: extract skill test suites and fixtures from skills/ to tests/

## v4.1.0 (2026-12-09)

### Feat

- **conduct,configure**: wire opt-in Orca offer, probe flow, and docs
- **orca**: add first-party jaiba-orca-orchestrator adapter
- **configure**: add scoped caveats, schemas, and probe-agents

### Fix

- **conduct**: refresh v4.0.0 hashes in reviewed-source-drift manifest

## v4.0.0 (2026-12-02)

### BREAKING CHANGE

- jaiba-configure no longer writes standalone per-agent silos (adds python3 requirement and removes static assets/agents/opencode/ fork); existing setups migrate losslessly via harvest-legacy.

### Feat

- migrate jaiba-configure to global ~/.jaiba/ SSOT and multi-agent orchestration

### Fix

- **ssot**: isolate disabled agents host, enforce symlink containment, and complete PR #23 doc notes
- fixed PR observations and workage with orchestrators on conduct

## v3.6.0 (2026-11-23)

### Feat

- **memory**: enforce 3-level migration notices, onboarding guards, and daily version check

### Fix

- **memory**: resolve PR #22 adversarial review findings

## v3.5.0 (2026-11-16)

### Feat

- **memory**: allow unbound filesystem source in migrate-surface after closed lookup

### Fix

- **memory**: block unbound migrate when the registry was not read
- **configure**: use ~/.gemini/config/agents and restrict model options on Antigravity

## v3.4.0 (2026-11-13)

### Feat

- **conduct**: consume native plans and route executive lanes

### Fix

- **configure**: align researcher frontmatter, doctor probe and scope docs

## v3.3.2 (2026-11-12)

### Fix

- **doctor**: clarify local sibling brain read and skill-relative references
- **doctor**: interview constitutive gaps instead of manual edits

## v3.3.1 (2026-11-09)

### Fix

- **memory-surfaces**: address PR #18 review findings and comments

## v3.3.0 (2026-11-02)

### Feat

- **memory**: pluggable memory surfaces architecture and verified adapter protocols

### Fix

- **memory**: address PR review findings on surface guards and engram orphan reconciliation

## v3.2.0 (2026-10-16)

### Feat

- **jaiba-configure**: validate discovered models

### Fix

- **release**: reject existing draft releases

## v3.1.0 (2026-10-06)

### Feat

- **configure**: add OpenCode agents and targeted updates (#14)

## v3.0.2 (2026-10-05)

### Fix

- **contract**: clarify authorized first-party JAIBA agent execution in §4.5

## v3.0.1 (2026-09-19)

### Fix

- **release**: create annotated tags so bump.yml can push them

## v3.0.0 (2026-09-19)

### BREAKING CHANGE

- jaiba-configure no longer installs third-party
skills (e.g. the former caveman entry) or accepts owner/repo sources;
skillset.txt drops that format. Communication-style extensions are
now the developer's own install, outside the framework's distribution.

### Feat

- **configure**: first-party pinned skillset, content-is-data boundary, commitizen versioning

### Fix

- **doctor**: resolve PR #11 review findings on requires: parsing and CI guards

## v2.1.0 (2026-09-17)

### Feat

- **brain**: adopt OKF concept-bundle pattern for JAIBA memory
- **doctor,skills**: full ATL indexing, global/repo-local split, model-agnostic subagents
- **conduct**: added conduct skill, centralized orchestrator behavior from a single workflow
- **global-mode**: added support for workflow skills to work installed as global
- **meta-skills**: created scaffold and doctor skills
- **meta-skills**: create-knowledge meta skill for plugin system
- **token-economy**: token economy measures and quality gate sectioning
- **update-brain**: created update brain skill
- **specification**: add spec-driven workflow (brainstorm/define/archive) + planning integration
- added ask workflow
- added fast workflow and updated AGENTS.jaiba.md language rules
- added planning workflow and short term brain artifacts

### Fix

- **brain**: resolve PR #10 review findings on OKF migration and links
- address Gemini Code Assist review on PR #8
- update documentation to reflect toolchain probe moved to jaiba-doctor
- **skills**: shortened description of skills under 1024 chars to comply with standard
- **doctor**: fix general behavior of doctor skill
- fixed scaffold script to adapt npx skills command usage
- fixed frontmatter errors that caused fails of npx skills
- updated skills folder structure to handle compatibility with npx skills
- removed spanish from skills and evals
