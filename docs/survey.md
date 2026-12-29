# 13 of 40 install scripts compared checksums and none checked signatures

We read the default Linux and macOS install scripts on 23 December 2026. We did not run them.

| What the script does with the program | Count | Projects |
|---|---|---|
| Checks a signature | 0 | |
| Compares a checksum | 13 | Claude Code, Codex, T3 Code, uv, RTK, lazygit, OpenSpec, Oh My OpenAgent, Open Interpreter, Herdr, Ruff, magpie, LocalAI |
| Downloads it and uses neither | 13 | OpenCode, Ollama, llama.cpp, Deno, Bun, Strix, CodeGraph, Hindsight, Starship, Meilisearch, goose, lazydocker, ClickHouse |
| Gives the job to npm, git or uv | 11 | OpenClaw, Hermes Agent, Oh My Zsh, Pi, caveman, claude-mem, Understand Anything, nvm, Ruflo, Unsloth, Free Claude Code |
| Gives part of the job to Docker or Homebrew, and uses neither for the rest | 3 | n8n, Coolify, Multica |

## A signature ties a file to a signing key

A checksum checks whether a file matches an expected digest. In 9 of the 13 scripts, the digest and file come from the same source. Someone who can change one can often change both.

Checking a signature ties the file to the owner's signing key. The owner can keep the private key off the download server.

## The survey covers the default install scripts

- All 40 scripts use HTTPS by default. HTTPS protects the file on its way to you.
- npm, git, uv, Homebrew and Docker have their own checks. We did not test those.
- Some projects publish signatures that their install script does not read. magpie is one.
- The results describe the scripts as they appeared on 23 December 2026.

## How we chose the 40 repositories

1. Go through GitHub repositories by stars, from the top.
2. If the README tells users to pipe a downloaded script into a shell, keep the repository.
3. Keep developer tools that install themselves. Stop at 40, which was repository 531.

The first two steps yielded 60 repositories. We excluded 12 that show another tool’s script. We excluded 8 others by judgment (VoiceStudio, TradingAgents, open-design, worldmonitor, Mole, freellmapi, gpt4free and Pi-hole) without reading their scripts.

Two separate readings gave the same result for the program in all 40 scripts. AI agents did both readings, and a person has not repeated them.

## Sources for the 40 classifications

[survey.csv](survey.csv) has the address of each script, the SHA-256 of the copy that we read, the line numbers and a quote. If a row is wrong or out of date, [open an issue](https://github.com/xmpuspus/paste-quantum/issues) and we will fix it.
