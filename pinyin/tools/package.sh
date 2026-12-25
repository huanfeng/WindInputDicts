#!/usr/bin/env bash
# package.sh <词库目录> <版本> <存放目录>：把生成的词库打成 Release 附件。内容相同，产物就逐字节相同。
set -euo pipefail
usage='用法: package.sh <词库目录> <版本> <存放目录>'
dict="$(cd "${1:?$usage}" && pwd)"
version="${2:?$usage}"
dest="$(mkdir -p "${3:?$usage}" && cd "$3" && pwd)"
root="$(cd "$(dirname "$0")/.." && pwd)"
libs=(char common pair extended phrase place person)

stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
for l in "${libs[@]}"; do
    [[ -s "$dict/$l.dict.yaml" ]] || { echo "缺少 $dict/$l.dict.yaml" >&2; exit 1; }
    sed "s/^version: .*/version: \"$version\"/" "$dict/$l.dict.yaml" > "$stage/$l.dict.yaml"
done
cp "$root/LICENSE-release.md" "$stage/LICENSE.md"
out="$dest/pinyin-dict-$version.tar.gz"
tar -C "$stage" --sort=name --mtime='UTC 2020-01-01' --owner=0 --group=0 --numeric-owner --mode=u=rw,go=r \
    -cf - $(cd "$stage" && ls) | gzip -9n > "$out"
sha256sum "$out"
