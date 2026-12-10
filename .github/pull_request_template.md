<!-- Path: .github/pull_request_template.md -->
Closes #

## Summary
<!-- Concise overview of what this PR changes and why. -->

## Changes
- 

## Verification Checklist
- [ ] `ruff format --check src/ tests/` passes (0 diffs)
- [ ] `ruff check src/ tests/` passes (0 errors)
- [ ] `mypy src/ tests/` passes (0 errors)
- [ ] `pytest --cov=gda --cov=system --cov=cli --cov-branch --cov-fail-under=95` passes
- [ ] `radon cc src/gda src/system src/cli src/gen_desk -s -a -n C` reviewed
- [ ] Package READMEs and docs updated (if applicable)