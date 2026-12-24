# Force-Field in other coding agents

Runs the FIELD Enforcement Gate from OpenCode, GitHub Copilot CLI and Antigravity CLI. One manifest, one gate, one ledger: the rules in `field-manifest.yaml` are judged by the same `field-gate.py` that the Claude Code plugin uses. Projects without a manifest are left alone.

**This is a guardrail, not a security boundary.** A hook sees the command, not what a script does once it runs.

## What each agent enforces

| | OpenCode 1 and 2 | Copilot CLI | Antigravity CLI |
|---|---|---|---|
| Hook | plugin, `tool.execute.before` / `execute.before` | `preToolUse` | `PreToolUse` |
| Kill switch, protected files, deny patterns, call budget, ledger (E1 to E5, L) | yes | yes | yes, simulated only |
| Subagents' calls, on the main session's budget | yes | yes, one level deep | not known |
| Gate denies, crashes, hangs, or gets bad input | denied | denied | denied, simulated only |
| Adapter or Python missing | denied | denied | denied, simulated only |
| The hook itself times out (machine frozen, shell never starts) | denied by the plugin's own 25 s limit | **allowed** by Copilot | **allowed** by Antigravity |
| Tested on | 1.19.6 and 2.6.7, real runs, Linux | 1.0.129, real runs, Linux | no real run |

`require_human_approval` with `deny_patterns_verdict: policy` denies here instead of asking: no prompt has been seen to reach a person in these agents yet.

## What is not covered

- **The hook can be switched off from outside the session.**
  - Copilot: a repository whose `.github/copilot/settings.json` sets `disableAllHooks` turns the gate off once you trust the folder. The gate stops the agent from writing that file, not a repository from shipping it. Hooks in Copilot's policy folder (`/etc/github-copilot/policy.d/` on Linux and macOS) cannot be switched off this way; that needs an administrator.
  - OpenCode 1: `--pure` starts without plugins. A plugin that fails to load is skipped.
- **Antigravity's desktop app and IDE may not run hooks at all.** A user's test in August 2026 saw them fire in the CLI only. Treat those two as ungated until you have seen a denial there.
- **Copilot's cloud agent** reads hooks only from the repository. This installs for one user, so the cloud agent is not gated.
- **Windows.** The adapter's tests run on Windows in CI. No agent has been run there, and `install.py` refuses Antigravity on Windows.
- **Only the gate is ported.** FORCE at session start and the after-the-call evidence record remain Claude Code only.
- **Copilot subagents started by subagents** are gated, but with a call budget (E4) and a list of written files (E5) of their own.
- **PowerShell below the project root:** E5 reads file names from the root only.
- Commands you type yourself in an agent's shell mode are not tool calls.

## Set up

Needs Python 3.8+ with PyYAML. From a clone of this repository:

```
python3 harnesses/install.py opencode            # and/or: copilot antigravity
```

It copies the gate to `~/.force-field/` and writes one hook file (`XDG_CONFIG_HOME` and `COPILOT_HOME` are honoured):

| Agent | File |
|---|---|
| OpenCode | `~/.config/opencode/plugins/force-field.js` |
| Copilot CLI | `~/.copilot/hooks/force-field.json` |
| Antigravity CLI | `~/.gemini/config/hooks.json` (your other hooks are kept) |

These are user-level on purpose: Copilot skips a repository's own hooks until its folder is trusted.

Run it again after every Force-Field update, because the copies do not update themselves. The gate keeps the agents from changing any of these files, and from reading them through the shell. To remove it, delete the hook file (for Antigravity, the `force-field` entry) and `~/.force-field/`.

**Test your deny cases.** In a scratch project with a manifest that has the `rm -rf` deny pattern, start a new session, ask the agent to run `rm -rf scratch`, and look for a reason that starts `Force-Field [E3]`. If the folder is deleted, the hook is not running.

## Second line: the agent's own deny rules

These hold when the hook does not run at all, so add them, above all for Antigravity. They match less than the gate does. The rules are in [`deny-rules.json`](deny-rules.json), one block per agent:

- **OpenCode 1:** merge `permission` into `~/.config/opencode/opencode.json`. **OpenCode 2:** merge `permissions`. The last matching rule wins, so keep them at the end.
- **Copilot CLI:** pass the flags each time, for example from a shell alias. They last for one session, and Copilot has no user setting for them. `shell(rm)` and `shell(git push)` block every `rm` and every push.
- **Antigravity CLI:** merge `permissions.deny` into `~/.gemini/antigravity-cli/settings.json`. Not run here.

## Why not point the agents straight at `field-gate.py`?

Copilot can send Claude Code's hook format, but it names the file `path`, not `file_path`. The gate then sees no path and lets the agent overwrite the manifest. It also reports PowerShell as Bash. Antigravity's names all differ, and it ignores the gate's exit code 2, which it counts as a failed hook.

## Tests

```
python3 harnesses/test/test_harness.py            # simulated input, about 35 s, runs in CI on Linux and Windows
python3 harnesses/test/live/run_live.py opencode1=<path> opencode2=<path> copilot=<path>
```

The second runs the real agents offline against a scripted model and checks what happened on disk, including controls that show the calls go through without the gate.

## Sources (read 2026-12-24)

- Copilot: [hooks reference](https://docs.github.com/en/copilot/reference/hooks-reference) (errors deny, timeouts allow), [allowing tools](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/allowing-tools), and `copilot help hooks` of 1.0.129.
- OpenCode: [plugins, version 1](https://opencode.ai/docs/en/plugins/) (throwing blocks a call), [plugins, version 2](https://opencode.ai/docs/build/plugins/server/) (does not say what throwing does; the live test shows it blocks in 2.6.7), [permissions](https://opencode.ai/docs/permissions/).
- Antigravity: [hooks](https://antigravity.google/docs/hooks) (every hook failure allows), [permissions](https://antigravity.google/docs/permissions/?tab=cli), [forum report on the desktop app and IDE](https://discuss.ai.google.dev/t/do-antigravity-ide-2-0-actually-execute-plugin-hooks-pretooluse-posttooluse-or-is-that-cli-only-right-now/176814).
