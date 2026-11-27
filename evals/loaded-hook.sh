#!/bin/sh
# Mirrors Pi's tool_result post-read note; cannot load a skill or approve a call.
set -eu
name=$(jq -r 'if .tool_name == "Skill" then .tool_input.skill elif .tool_name == "Read" and (.tool_input.file_path|endswith("/SKILL.md")) then .tool_input.file_path|split("/")[-2] else "" end')
case "$name" in
 docx-cli) jq -Rs '{hookSpecificOutput:{hookEventName:"PostToolUse",additionalContext:.}}' /bundle/extensions/after-load.txt;;
 soffice|docx-render|office-workflow) head -n1 /bundle/extensions/after-load.txt | jq -Rs '{hookSpecificOutput:{hookEventName:"PostToolUse",additionalContext:.}}';;
esac
