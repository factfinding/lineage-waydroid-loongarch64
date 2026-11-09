#!/bin/bash
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
android_root="${1:?Usage: apply-seamless-patches.sh ANDROID_ROOT}"
projects=(frameworks/base frameworks/native frameworks/waydroid hardware/waydroid lineage-sdk device/waydroid/waydroid)
pending=()
for project in "${projects[@]}"; do
    patch="$repo/features/seamless-a16/patches/${project//\//__}.patch"
    if git -C "$android_root/$project" apply --reverse --check "$patch" 2>/dev/null; then
        echo "Already applied: $project"
    else
        git -C "$android_root/$project" apply --check "$patch"
        pending+=("$project")
    fi
done
# Check every project before changing any project.
for project in "${pending[@]}"; do
    git -C "$android_root/$project" apply \
        "$repo/features/seamless-a16/patches/${project//\//__}.patch"
    echo "Applied: $project"
done
