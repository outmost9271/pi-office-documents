#!/bin/sh
# Explicit, read-only preparation for an agent that has already loaded docx-cli.
# No document argument, cache, download or install. Use the actual selected CLI.
set -eu
docx --version
catalog=$(docx --help)
printf '%s\n' "$catalog"
docx info locators
docx info schema
# A delegated script can use a different verb on a fallback branch. Check every
# advertised verb, but don't flood the conversation with every option table.
verbs=$(printf '%s\n' "$catalog" | awk '/^Commands /{inlist=1;next} inlist && /^$/{exit} inlist && /^  [a-z]/{print $1}')
[ -n "$verbs" ] || { echo '无法解析命令目录。请按上游技能逐项运行帮助。' >&2; exit 1; }
for verb in $verbs; do
    manual=$(docx "$verb" --help) || exit $?
    [ -n "$manual" ] || exit 1
    printf '%s\n' "$manual" | head -n 1
done
