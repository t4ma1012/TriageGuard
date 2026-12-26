#!/bin/sh
# The paper and its supplement read each other's labels, so both are built twice.
cd "$(dirname "$0")" || exit 1
for i in 1 2; do for f in supplement main; do latexmk -g -pdf -interaction=nonstopmode "$f.tex" >/dev/null; done; done
for f in main supplement; do
  echo "$f: $(pdfinfo $f.pdf | awk '/^Pages/{print $2}') pages"
  grep -nE '^!|undefined|multiply defined|Overfull' "$f.log"
  grep -niE 'warning|error' "$f.blg"
done
exit 0
