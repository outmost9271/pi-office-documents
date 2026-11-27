#!/bin/sh
# Use the same local engine as the package. Requires a real prebuilt render image.
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
(cd "$root" && sha256sum -c SHA256SUMS)
[ "$("$root/cli/docx" --version)" = 'docx 0.25.0' ]
for f in docx docx-render soffice; do test -x "$root/cli/$f"; done
# Do not confuse Git metadata with installed files. No runtime archives allowed.
archives=$(find "$root" -path "$root/.git" -prune -o -type f \( -name '*.gz' -o -name '*.zip' -o -name '*.xz' -o -name '*.tgz' -o -name '*.zst' \) -print)
[ -z "$archives" ] || { printf '%s\n' "$archives" >&2; exit 1; }
work=$(mktemp -d); trap 'rm -rf -- "$work"' EXIT
mkdir "$work/in" "$work/out"; cd "$work"; export PATH="$root/cli:$PATH"
sh "$root/extensions/docx-preflight.sh" >/dev/null
docx create './in/合同 草案.docx' --text 'Reference ACCT-731'
docx read './in/合同 草案.docx' | grep -F 'ACCT-731'
hash=$(sha256sum './in/合同 草案.docx')
page=$(docx-render './in/合同 草案.docx' --out './pages' --pages 1)
[ "$page" = "$work/pages/page-001.png" ] && test -s "$page"
[ "$(od -An -N8 -tx1 "$page" | tr -d ' \n')" = '89504e470d0a1a0a' ]
soffice --headless --convert-to pdf --outdir './out' './in/合同 草案.docx'
test -s './out/合同 草案.pdf'
# Parse with LibreOffice's PDF import filter as an independent reopen step, not a magic-byte check.
mkdir reopen
soffice --headless --convert-to odg --outdir ./reopen './out/合同 草案.pdf'
test -s './reopen/合同 草案.odg'
[ "$hash" = "$(sha256sum './in/合同 草案.docx')" ]
if docx-render './missing.docx' --out ./missing; then exit 1; fi
printf '%s\n' '真实引擎验收通过：文档读写、分页图片、PDF 输出并重新解析、缺失输入、原件摘要和无压缩包。'
