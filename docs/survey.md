# None of 40 well-known install scripts checks a signature, and 13 compare a checksum

Read on 23 December 2026, for the default install on Linux and macOS. Nobody ran the scripts.

| What the script does with the program | Count | Projects |
|---|---|---|
| Checks a signature | 0 | |
| Compares a checksum | 13 | Claude Code, Codex, T3 Code, uv, RTK, lazygit, OpenSpec, Oh My OpenAgent, Open Interpreter, Herdr, Ruff, magpie, LocalAI |
| Downloads it and uses neither | 13 | OpenCode, Ollama, llama.cpp, Deno, Bun, Strix, CodeGraph, Hindsight, Starship, Meilisearch, goose, lazydocker, ClickHouse |
| Gives the job to npm, git or uv | 11 | OpenClaw, Hermes Agent, Oh My Zsh, Pi, caveman, claude-mem, Understand Anything, nvm, Ruflo, Unsloth, Free Claude Code |
| Gives part of the job to Docker or Homebrew, and uses neither for the rest | 3 | n8n, Coolify, Multica |

## A checksum and a signature answer different questions

A checksum says that the file arrived whole. It does not say who made it. In 9 of the 13 scripts, the checksum comes from the same place as the file, so a person who can swap one can often swap both.

A signature says that the owner of a key made this file. A thief needs that key, and it does not have to be on any server.

## This count does not say that a project is unsafe

- All 40 scripts use HTTPS by default. HTTPS protects the file on its way to you.
- npm, git, uv, Homebrew and Docker have their own checks. We did not test those.
- Some projects publish signatures that their install script does not read. magpie is one.
- Scripts change. This is one day.

## How the 40 were picked

1. Go through GitHub repositories by stars, from the top.
2. Keep a repository when its README tells you to pipe a downloaded script into a shell.
3. Keep developer tools that install themselves. Stop at 40, which was repository 531.

The first two steps gave 60 repositories. We left out 12 that only show another tool's script. We left out 8 more by judgement: VoiceStudio, TradingAgents, open-design, worldmonitor, Mole, freellmapi, gpt4free and Pi-hole. We did not read those 8.

Two separate readings gave the same result for the program in all 40 scripts. AI agents did both readings, and a person has not repeated them.

## Every row has its proof

[survey.csv](survey.csv) has the address of each script, the SHA-256 of the copy that we read, the line numbers and a quote. If a row is wrong or out of date, [open an issue](https://github.com/xmpuspus/paste-quantum/issues) and we will fix it.
