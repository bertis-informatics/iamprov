# iamprov

Use the GitHub issue number from `bertis-informatics/iamprov` for branches and
pull requests. These repository rules override the global Jira-based naming and
issue-link requirements. All other global Git conventions still apply.

## Branches

- Fetch `origin/dev` before starting work and create the branch from its latest commit.
- Name the branch `<issue-number>/<english-kebab-case-summary>`, using the number
  without a leading `#`. For example, use `16/initialize-iamprov-package`.
- Fetch again and rebase onto the latest `origin/dev` before opening a pull request.

## Tests

- Focus tests on the behaviors described in the GitHub issue's acceptance criteria.
- Group tests by topic in files named `test_<topic>.py`, such as `test_schema.py`.

## Pull requests

- Target `dev` for implementation work.
- Use `#<issue-number> <English summary>` as the title.
  For example, use `#16 Initialize Python package and development tooling`.
- Summarize the changes in the body. GitHub Actions reports routine verification
  results in Checks, so omit the `Verification` section.
- Put `Closes #<issue-number>` on its own line for each issue the PR completes,
  for example `Closes #16`. Merging into `dev` closes those issues automatically.
