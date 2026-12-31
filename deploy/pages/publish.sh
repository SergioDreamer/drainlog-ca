#!/bin/sh
# Publish one HTML report on GitHub Pages: put it alone on the branch gh-pages and push.
# The branch always holds one commit, so old copies do not add up. The current branch, the
# index and the working tree are not touched.
# Usage: deploy/pages/publish.sh reports/local/report-YYYY-MM-DD.html [remote]
set -eu

BRANCH=gh-pages
file=${1:?"usage: publish.sh reports/local/report-YYYY-MM-DD.html [remote]"}
remote=${2:-origin}

stop() {
    echo "Not published: $1" >&2
    exit 1
}

[ -f "$file" ] || stop "$file does not exist."
name=$(basename "$file" .html)
case $name in
report-[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]) ;;
*) stop "$file is not named report-YYYY-MM-DD.html." ;;
esac
# Every published report carries the attribution block (docs/g1-licence-review.md, section 5).
for text in "<title>Drainlog" "Author: Public Health Agency of Canada" \
    "https://www.canada.ca/en/transparency/terms.html"; do
    grep -qF "$text" "$file" || stop "$file does not contain \"$text\"."
done

# Replace only a branch this script made: exactly these two files.
old=$(git ls-remote "$remote" "refs/heads/$BRANCH") || stop "cannot read $remote."
old=$(echo "$old" | cut -f1)
if [ -n "$old" ]; then
    git fetch -q --depth 1 --no-write-fetch-head "$remote" "$old"
    [ "$(git ls-tree --name-only "$old" | tr '\n' ' ')" = ".nojekyll index.html " ] ||
        stop "$BRANCH on $remote holds other files."
fi

page=$(git hash-object -w --no-filters "$file")
empty=$(git hash-object -w --stdin </dev/null)
tree=$(printf '100644 blob %s\t.nojekyll\n100644 blob %s\tindex.html\n' "$empty" "$page" | git mktree)
if [ -n "$old" ] && [ "$(git rev-parse "$old^{tree}")" = "$tree" ]; then
    echo "Nothing to do: $name is already on $BRANCH."
    exit 0
fi
commit=$(git commit-tree "$tree" -m "docs: publish $name")
# The lease refuses the push if the branch changed after it was read above.
git push --force-with-lease="refs/heads/$BRANCH:$old" "$remote" "$commit:refs/heads/$BRANCH"
echo "Published $name as commit $commit on $BRANCH."
