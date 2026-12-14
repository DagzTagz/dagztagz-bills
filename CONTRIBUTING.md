# Contributing to dagztagz-bills

Thank you for wanting to help. This guide walks you through contributing step by step. You do not need to be an expert.

Unofficial DagzTagz project. Not an xAI, SpaceXAI, or Grok product.

## Before you start

1. If you have never used a terminal, start with the [Getting started guide](docs/GETTING_STARTED.md).
2. Read the [README](README.md) to see what the program does.
3. Look at the open issues. On the repository page on GitHub, click the **Issues** tab. It is in the row of tabs near the top, next to **Code**.
4. Small fixes, such as a typo or an obvious bug, can go straight to a pull request. For a bigger change, open an issue first so nobody spends time on work that does not fit the project.

## Never include real bills

Never commit or upload anyone's real bills, data files, or `.ics` and `.csv` exports. Use only the fictional files in `examples/`. If you attach a log or screenshot to an issue, check it for real amounts, names, and dates first.

## Set up your copy

You need Python 3.10 or newer and git. On Windows, use WSL.

1. **Fork the repository.** Open https://github.com/DagzTagz/dagztagz-bills and click the **Fork** button in the top right corner. Then click **Create fork**. A fork is your own copy of the project on GitHub.
2. **Clone your fork.** Replace `YOUR-USERNAME` with your GitHub user name:

   ```bash
   git clone https://github.com/YOUR-USERNAME/dagztagz-bills.git
   cd dagztagz-bills
   ```

3. **Create and turn on a virtual environment:**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

4. **Install the project and the test tools:**

   ```bash
   pip install -e ".[dev]"
   ```

   Keep the `.` at the end and run it from the project's top folder. See [Getting Started, Step 4](docs/GETTING_STARTED.md#step-4-install-the-tool) for why.

## Run the tests

From the top folder, with the virtual environment turned on:

```bash
python -m pytest -q
```

What good looks like: pytest prints a line that ends in `passed`.

## Make your changes

1. **Create a branch**, named after the change, starting with a short prefix such as `fix/`, `docs/`, or `ci/`:

   ```bash
   git checkout -b fix/short-description
   ```

2. Keep each pull request small and focused on one concern.
3. Add or update tests when you change how the code behaves.
4. Update the docs if your change affects how people use the program.
5. Add a short bullet to [CHANGELOG.md](CHANGELOG.md) under `## Unreleased` for changes that users would notice.
6. Run the tests again before you commit.

## Sign off your commits

Every commit in a pull request must have a sign-off. This is required. An automatic check named `dco` runs on each pull request and fails if any commit in that pull request is missing one. The check looks only at the commits in the pull request, not at older history on `main`.

A sign-off is one line at the end of the commit message:

```text
Signed-off-by: Your Name <your.email@example.com>
```

By adding it, you certify the Developer Certificate of Origin (DCO), a short statement that you wrote the change or otherwise have the right to submit it under this project's license. You can read it at https://developercertificate.org/.

Add it when you commit. The `-s` option (a lowercase s) adds the sign-off:

```bash
git commit -s -m "docs: short description of the change"
```

Git uses the name and email from your git settings for that line. If you have not set them yet, run these once, with your own name and email:

```bash
git config --global user.name "Your Name"
git config --global user.email "your.email@example.com"
```

If a commit is missing the sign-off:

- On your most recent commit, run `git commit --amend -s --no-edit`. This adds the sign-off to that commit without changing its message.
- On older commits in your branch, run `git rebase --signoff main`. This adds the sign-off to each of your commits since `main`.

If you already pushed the branch, push again with `git push --force-with-lease`.

### Cryptographic signatures (preferred, not required)

A cryptographic signature is different from a sign-off. It is made with a GPG or SSH key, and GitHub shows it as a green **Verified** badge next to the commit. Cryptographically signed commits are preferred but not required. The `Signed-off-by` line above is still required either way. To set up signing, see GitHub's guide: [Signing commits](https://docs.github.com/en/authentication/managing-commit-signature-verification/signing-commits).

## Open a pull request

1. Push your branch to your fork:

   ```bash
   git push -u origin fix/short-description
   ```

2. Open your fork on GitHub. GitHub usually shows a banner that says **Compare & pull request**. Click it. If you do not see it, click the **Pull requests** tab near the top of your fork, then click **New pull request**, and choose your branch.
3. Check that the pull request goes to `DagzTagz/dagztagz-bills`, branch `main`.
4. In the description, say what changed, why, and how you tested it.
5. Click **Create pull request**.

The automatic checks run on your pull request. If a check fails, click **Details** next to it to see why, fix the problem, and push again to the same branch.

Maintainers review pull requests when they can. Please be patient, and avoid extra comments that ping them when there is nothing new to say.

## Security issues

Do not open a public issue for a security problem. Report it privately by following [SECURITY.md](SECURITY.md).

## License

By contributing, you agree that your contribution is licensed under the Apache License 2.0, the same license as this repository. See [LICENSE](LICENSE).
