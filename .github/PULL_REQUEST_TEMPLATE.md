## Summary
Describe what this PR changes and why.

## Checklist
- [ ] Backend tests pass (`docker-compose exec backend python -m pytest -v`)
- [ ] Backend lint passes (`ruff check backend/apps backend/config`)
- [ ] Frontend checks pass (`npm run typecheck`, `npm run lint`, `npm test`, `npm run build`)
- [ ] No plaintext secrets or raw email body persistence added
