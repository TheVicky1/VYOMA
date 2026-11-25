# Contributing to DevForge (Team Workflow)

We follow a strict `main`-protected workflow so nobody breaks the build during the hackathon.

## 1. Branching Rules
- **Never push directly to `main`.**
- Always create a feature/fix branch from the latest `main`:
  ```bash
  git checkout main
  git pull origin main
  git checkout -b feat/your-feature-name
  ```
- Recommended branch prefixes: `feat/`, `fix/`, `docs/`, `chore/`, `refactor/`, `ci/`.

## 2. Commit & PR Title Format
We use **Conventional Commits** (enforced by CI on PR titles because `main` uses Squash Merge):
- `feat: add user authentication`
- `fix(api): handle empty payload`
- `docs: update architecture diagram`
- `chore: configure linter`
- `ci: add test coverage step`

## 3. Pull Request Checklist
Before requesting a review from a teammate:
1. Keep PRs focused and reasonably sized.
2. Fill out the PR template description (empty PR descriptions will fail CI).
3. Ensure all **GitHub Actions** checks pass:
   - `Quality Gates & Verification`
   - `Dependency Health & Vulnerability Scan`
   - `Docs & Config Validation`
   - `PR Title & Hygiene Check`
4. Resolve all review conversations before merging.

