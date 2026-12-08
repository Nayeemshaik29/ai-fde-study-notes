#!/usr/bin/env bash
# Git practice in a throwaway folder: branch, conflict, resolve, revert, bisect.
# Run: bash code/ch04/git_lab.sh
set -euo pipefail
dir=$(mktemp -d); cd "$dir"
git init -q -b main
git config user.name "Lab User"; git config user.email "lab@example.com"; git config commit.gpgsign false

echo "timeout=30" > app.conf; git add app.conf; git commit -qm "Add config"
git switch -qc feature/faster
echo "timeout=10" > app.conf; git commit -qam "Lower timeout"
git switch -q main
echo "timeout=60" > app.conf; git commit -qam "Raise timeout for slow vendor"

echo "--- merge makes a conflict"
git merge feature/faster >/dev/null 2>&1 || true
cat app.conf
echo "timeout=20" > app.conf; git add app.conf; git commit -qm "Merge feature/faster, agree on 20"

echo "--- history"
git log --oneline --graph | sed 's/[0-9a-f]\{7\}/<sha>/'

echo "--- undo a shared commit safely with revert"
git revert --no-edit -m 1 HEAD >/dev/null; cat app.conf

echo "--- bisect finds the commit that broke a check"
for i in 1 2 3 4 5 6; do
  if [ "$i" -ge 4 ]; then echo "bug" > flag; else echo "ok-$i" > flag; fi
  git add flag; git commit -qm "change $i" --allow-empty
done
git bisect start >/dev/null 2>&1
git bisect bad >/dev/null
git bisect good HEAD~5 >/dev/null
git bisect run sh -c '! grep -q bug flag' 2>/dev/null | grep "is the first bad commit" | sed 's/^[0-9a-f]*/<sha>/'
git show -s --format='first bad: %s' refs/bisect/bad
git bisect reset >/dev/null 2>&1
rm -rf "$dir"
