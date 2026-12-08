# Claude Code after opening a PR: what can you hand off to the agent?

[Leia em português](README.pt-BR.md) · [Knowvore lesson and Short in Brazilian Portuguese](https://knowvore.com/pt-br/025/)

You opened a pull request. A CI check fails while you work on something else. In his guide for Claude.dev, Addy Osmani explains how Claude Code can handle some of the follow-up work. [Original guide](https://claude.dev/blog/the-work-after-you-open-a-pr/)

| Situation | Command | What to expect |
| --- | --- | --- |
| Review your changes before asking for feedback | `/code-review` | Investigates potential bugs and reports the findings. |
| Review the change and start the PR workflow | `/ship` | Can prepare a commit, push it, open the PR, and watch checks. Check your working tree first. |
| Watch a PR you have already opened | `/steward` | Starts watching your PR from its branch without a new initial review. |

To try it on your own GitHub PR, check out that PR’s branch and read `/steward terms`. Start the watch with `/steward`. It can push fixes. Use `/steward stop` to end the watch. Before merging, inspect the diff and test evidence, and follow the repository’s approval requirements. [Official command documentation](https://code.claude.com/docs/en/ship-command)

## Reproduce the failed check

From this tutorial’s directory, run the same [Python exercise](check_fila.py) used in the Portuguese lesson. It uses the standard library.

```bash
python3 check_fila.py antes   # before the fix
python3 check_fila.py depois  # after the fix
```

| Run | Exit status | Expected tickets | Actual tickets |
| --- | --- | --- | --- |
| `antes` | `1` | `[41, 42]` | `[41]` |
| `depois` | `0` | `[41, 42]` | `[41, 42]` |

Ticket 42 is waiting for a reply and still belongs in the active queue. The original filter accepts only new tickets. The fix includes tickets waiting for a reply and still excludes closed tickets. In a review, look for the filter change and an assertion that requires ticket 42 in the result.

The local exercise reproduces the regression and the fix. The video illustrates the Claude Code workflow with a simulated PR.
