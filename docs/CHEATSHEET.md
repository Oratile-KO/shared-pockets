# Cheatsheet

## Git

### See what's going on
- `git status` — what's changed, what's staged, what's untracked
- `git log --oneline -10` — last 10 commits, one line each
- `git diff` — unstaged changes, line by line

### Stage & commit
- `git add <file>` — stage one file
- `git add .` — stage everything (careful: check `git status` first)
- `git commit -m "message"` — commit staged changes
- `git commit -am "message"` — stage tracked files + commit (doesn't add *new* files)

### Undo (the scary ones)
- `git restore <file>` — discard unstaged changes to a file
- `git restore --staged <file>` — unstage a file (keeps changes)
- `git reset --soft HEAD~1` — undo last commit, keep changes staged

### Branches
- `git switch -c <name>` — create + switch to new branch
- `git switch <name>` — switch to existing branch
- `git branch` — list branches
- `git branch -d <name>` — delete your feature branch

## Terminal (Windows / PowerShell)
- `py -m pytest -v` — run tests with detailed output.
- `py -m shared_pockets` — run shared_pockets as a program
- `Get-ChildItem -Recurse -Depth 3 -File | Select-Object FullName` - get folder structure
- `.\.venv\Scripts\Activate.ps1` - Activate powershell virtual environment
- `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` - Allow scripts for the current session only
- `git tag --sort=-version:refname` - List tags with newest versions first
- `git tag -n` - Shows tag names and their annotation messages.

## VS Code
- `Alt+Shift+Up/Down` — duplicate code
- `Alt+Caps+Up/Down` — move code
- `Ctrl+Shift+k` — delete line
- `Ctrl+` ` — toggle terminal
- `Ctrl+Shift+V` — markdown preview