# Contributing to Voxa

## Work items

Use GitHub Issues as the lightweight ticket system. Assign the next available identifier
in the `VOXA-###` format, such as `VOXA-001`. Put the identifier in the issue title,
branch name, pull request title, and commit messages.

Keep each issue small enough to review independently. A feature should normally have
one issue and one pull request.

## Branches

`main` is the stable branch. Do not commit directly to it.

Use short-lived branches with one of these prefixes:

- `feature/VOXA-###-short-description`
- `fix/VOXA-###-short-description`
- `chore/VOXA-###-short-description`
- `docs/VOXA-###-short-description`

Example:

```text
feature/VOXA-001-add-health-check
```

## Commits

Use a conventional commit type and include the work-item identifier:

```text
VOXA-001 feat: add backend health check
VOXA-002 fix: handle empty transcript
VOXA-003 chore: update frontend dependencies
```

Useful types are `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, and `ci`.

## Pull requests

Open a pull request from the work branch into `main`. Link the issue using
`Closes #<issue-number>` in the pull request description. Keep the pull request
focused and wait for the CI checks to pass before merging.

Before opening a pull request, run:

```powershell
Set-Location frontend
npm run format:check
npm run lint
npm run typecheck
npm run build

Set-Location ..\backend
python -m compileall -q .
```

## Release practice

For now, merge production-ready work into `main`. When the project needs releases,
create version tags such as `v0.1.0` from `main`.
