# Will my new host keep my ads.txt records?

Moving an AI-built web tool, game or data site? A working homepage can hide a missing seller file. This Agent Skill compares two local snapshots before a move. The Python script needs no third-party packages, network connection or ad account. You can run it without an agent.

> **Installing from a directory?** Skip any generated command that clones this whole repository into `~/.claude/commands/`. Follow [Use with Claude Code](#use-with-claude-code) below. The skill needs its bundled script at `.claude/skills/ads-txt-preflight/scripts/compare.py` in your project. If you already cloned the repository, review that folder for your own files or changes before removing anything. Never run a suggested cleanup command after a failed clone.

## Try a change that drops a seller

Save this example as `before.txt`. These are fictional records. Never publish them.

```text
OWNERDOMAIN=tool.example
exchange.example, A7, DIRECT
market.example, B8, RESELLER
```

Save the next example as `after.txt`.

```text
OWNERDOMAIN=tool.example
exchange.example, A7, DIRECT
```

From the repository root, use Python 3.8 or newer.

```sh
python3 -I -B skills/ads-txt-preflight/scripts/compare.py before.txt after.txt
```

The comparison reports line 3 of `before.txt` as missing and exits with 1. Restore that line in the example and rerun. Exit 0 means the expected records are present. Exit 2 means the inputs could not be compared. To run the tests, use `python3 -B -m unittest discover -s tests -v`.

## Use with Claude Code

Review [the skill](skills/ads-txt-preflight/SKILL.md) and [its script](skills/ads-txt-preflight/scripts/compare.py). Copy the complete `skills/ads-txt-preflight` directory into your project's `.claude/skills/` without overwriting any existing skill. In Claude Code, try this prompt with paths you approve.

> /ads-txt-preflight Compare before.txt with after.txt locally. Show which lines I need to review before moving the site. Leave both files untouched.

The script runs locally. Your agent may send context to its model provider. For private paths or files, run the script yourself.

## What to review

Use the full approved file as your baseline. Comparing only one provider's list can miss lost sellers from other providers. The check ignores comments and blank lines. It compares account IDs exactly, so `A7` and `a7` differ. It ignores the case of the exchange domain and relationship. Keep comments and review every added record separately. A file can contain all expected lines and still authorize an unwanted seller.

This is a subset check. It does not validate the full [IAB Tech Lab specification](https://iabtechlab.com/ads-txt/), authorize sellers, or test redirects. Confirm the public root file after the move. A local match proves nothing about ad delivery or earnings.

For sites using Rocket Sloth, the [setup guide](https://rocketsloth.ai/skill.md) describes where to get the managed seller list and how to preserve existing entries. This check works with any provider.

## Use

You may copy and run this skill and its comparison script for your own projects, including commercial sites. Skill directories may index and distribute these files with this notice. This permission applies only to the files in this repository. The check comes without a warranty.

We submitted this skill to [Claude Code Marketplaces](https://www.claudemarketplace.net/skills/ads-txt-preflight) in exchange for this link. The page may be unavailable during review.
