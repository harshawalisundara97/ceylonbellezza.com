# Git Workflow — MAIN-ONLY DEVELOPMENT POLICY (Permanent)

This policy is permanent. Follow it for every task in this repository.

## 1. `main` is the only branch
- `main` is the only development branch for this repository.
- All future development, fixes, features, redesigns, documentation, and maintenance
  happen directly on `main`.
- Never create new feature, fix, development, or temporary branches.
- Never switch to another branch.
- Never delete or rename `main`.

## 2. Before starting any task
1. Check that the current branch is `main` (`git branch --show-current`).
2. Pull the latest changes from `origin/main` (`git pull origin main`).

## 3. Committing and pushing
- Commit changes directly to `main`.
- Push completed changes to `origin/main` (`git push origin main`).
- Keep each commit scoped to one purpose, with a clear message.

## 4. Before pushing to `main`
1. Check whether test cases exist for the feature/fix being touched, **and** for any
   existing related features that currently lack tests. If missing, write them.
2. Run the full test suite locally and show the results
   (backend: `cd backend && pytest`; frontend: `cd frontend && npm run lint && npm run build`).
3. GitHub Actions CI is configured in `.github/workflows/ci.yml` for pushes to `main`;
   after pushing, check the latest run status.
4. Do not silently skip any of these steps. If something can't be run, say so explicitly
   instead of assuming it's fine.

## 5. General rule of thumb
- Test first, commit second, push to `main` third.
- If any step is ambiguous or test/CI setup is missing, flag it and ask rather than guessing.
