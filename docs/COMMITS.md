# Commit conventions

Reviewers read the commit history. The guidelines ask for **a real commit history, with no single bulk upload**.

## Rules
- **Commit small and often:** one logical change per commit, several a day while building
- **Push at least once a day**, so the history shows steady progress across the two weeks
- **Message format** ([Conventional Commits](https://www.conventionalcommits.org/)): `type(scope): what changed`, in the imperative, under about 70 characters
  - `feat`: a new feature · `fix`: a bug fix · `docs`: documents only · `test`: tests · `chore`: setup or tooling · `refactor`: same behaviour, cleaner code · `ci`: CI config · `eval`: eval datasets, scripts, results
  - Examples: `feat(rx): extract medicines from prescription photo` · `eval(intent): add 40 Hinglish reply cases` · `fix(webhook): ignore duplicate WhatsApp deliveries`
- Add a body when the *why* isn't obvious, for example the eval score before and after
- **Before every commit**, check that you're not adding anything private:
  ```powershell
  git status
  ```
  ```powershell
  git diff --cached
  ```
  There should be no `.env`, real prescriptions, screenshots, phone numbers or names.
- Tag milestones that match the gates: `git tag gate-1-discovery`, `gate-2-baseline`, `gate-3-first-slice`, `gate-4-live`, `gate-5-iterated`, `gate-6-handover`
