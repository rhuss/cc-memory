#!/usr/bin/env bash
# =============================================================================
# sync-memory-to-obsidian.sh - Sync Claude Code memory files to Obsidian vault
# =============================================================================
#
# Setup: Add to ~/.claude/settings.json under hooks.SessionEnd:
#   {
#     "hooks": {
#       "SessionEnd": [
#         {
#           "hooks": [
#             {
#               "type": "command",
#               "command": "~/.claude/hooks/sync-memory-to-obsidian.sh"
#             }
#           ]
#         }
#       ]
#     }
#   }
#
# Environment:
#   OBSIDIAN_VAULT - Path to Obsidian vault (default: ~/Obsidian/ro14nd/)
#
# =============================================================================

set -euo pipefail

# --- Configuration ---
CC_MEMORY_DIR="$HOME/.claude/projects"
OBSIDIAN_VAULT="${OBSIDIAN_VAULT:-$HOME/Obsidian/ro14nd}"
OUTPUT_DIR="$OBSIDIAN_VAULT/Claude-Memory"
LAST_SYNC_FILE="$OUTPUT_DIR/.last-sync"
LOCK_DIR="$OUTPUT_DIR/.sync-lock"
LOCK_TIMEOUT=60

# Wikilink scan directories (relative to vault)
WIKILINK_DIRS=("04-Zettelkasten/permanent" "01-Projects")

# --- Functions ---

acquire_lock() {
  # Check for stale lock
  if [[ -d "$LOCK_DIR" ]]; then
    local lock_age
    # macOS stat format
    if stat -f %m "$LOCK_DIR" &>/dev/null; then
      lock_age=$(( $(date +%s) - $(stat -f %m "$LOCK_DIR") ))
    else
      # Linux stat format
      lock_age=$(( $(date +%s) - $(stat -c %Y "$LOCK_DIR") ))
    fi

    if [[ $lock_age -gt $LOCK_TIMEOUT ]]; then
      rmdir "$LOCK_DIR" 2>/dev/null || true
    else
      # Lock is held and not stale, skip
      return 1
    fi
  fi

  # Atomic lock acquisition via mkdir
  if ! mkdir "$LOCK_DIR" 2>/dev/null; then
    return 1
  fi
  return 0
}

release_lock() {
  rmdir "$LOCK_DIR" 2>/dev/null || true
}

find_changed_files() {
  # Build find command for all memory directories
  # Pattern: ~/.claude/projects/*/memory/*.md
  if [[ ! -d "$CC_MEMORY_DIR" ]]; then
    return
  fi

  # Collect all memory directories
  local mem_dirs=()
  while IFS= read -r d; do
    mem_dirs+=("$d")
  done < <(find "$CC_MEMORY_DIR" -maxdepth 2 -type d -name "memory" 2>/dev/null)

  if [[ ${#mem_dirs[@]} -eq 0 ]]; then
    return
  fi

  for mem_dir in "${mem_dirs[@]}"; do
    if [[ -f "$LAST_SYNC_FILE" ]]; then
      # Incremental: only files newer than last sync
      find "$mem_dir" -maxdepth 1 -name "*.md" -newer "$LAST_SYNC_FILE" -type f 2>/dev/null
    else
      # First run: all files
      find "$mem_dir" -maxdepth 1 -name "*.md" -type f 2>/dev/null
    fi
  done | grep -v '/MEMORY\.md$' || true
}

extract_project_name() {
  # Input: CC project directory name like "-Users-rhuss-Work-projects-kagenti"
  # Output: last meaningful path segment (e.g., "kagenti", "cc-blog")
  local dir_name="$1"

  # The CC path encoding replaces / with -
  # Decode: replace leading dash, then split on single dashes that represent /
  # Strategy: the directory name represents a path like /Users/rhuss/Work/projects/kagenti
  # We need to reconstruct the path and take basename

  # Remove leading dash
  dir_name="${dir_name#-}"

  # Known path prefixes to strip (common home directory patterns)
  # The path segments are separated by dashes, but project names can also contain dashes
  # Use a heuristic: split on known path components
  local decoded_path
  decoded_path=$(echo "$dir_name" | sed \
    -e 's/^Users-[^-]*-//' \
    -e 's/^home-[^-]*-//' \
    -e 's/^private-//' \
  )

  # Now we have something like "Work-projects-kagenti" or "Development-context-engineering-cc-blog"
  # Known intermediate path components to strip
  local -a common_segments=("Work" "Development" "projects" "priv" "src" "code" "repos" "context" "engineering" "ai" "personal" "open-source" "opensource" "tmp" "temp")

  # Split remaining path and find the last meaningful segment(s)
  # Walk from the end, collecting segments until we hit a common directory name
  local IFS='-'
  local -a parts
  read -ra parts <<< "$decoded_path"

  # Find where project name starts (from the end, skip common segments)
  local start_idx=${#parts[@]}
  local i
  for ((i=${#parts[@]}-1; i>=0; i--)); do
    local segment="${parts[$i]}"
    local is_common=false
    for common in "${common_segments[@]}"; do
      if [[ "$segment" == "$common" ]]; then
        is_common=true
        break
      fi
    done
    if $is_common; then
      break
    fi
    start_idx=$i
  done

  # Join remaining segments with hyphens
  local project_name=""
  for ((i=start_idx; i<${#parts[@]}; i++)); do
    if [[ -n "$project_name" ]]; then
      project_name="$project_name-${parts[$i]}"
    else
      project_name="${parts[$i]}"
    fi
  done

  # Fallback: if nothing extracted, use last segment
  if [[ -z "$project_name" ]]; then
    project_name="${parts[-1]}"
  fi

  echo "$project_name"
}

is_valid_transition() {
  local from="$1"
  local to="$2"
  case "$from" in
    active)
      [[ "$to" == "questioned" ]] && return 0
      ;;
    questioned)
      [[ "$to" == "active" ]] && return 0
      ;;
  esac
  return 1
}

parse_frontmatter_field() {
  local file="$1"
  local field="$2"
  local in_fm=false
  while IFS= read -r line; do
    if [[ "$line" == "---" ]]; then
      if $in_fm; then
        break
      else
        in_fm=true
        continue
      fi
    fi
    if $in_fm; then
      case "$line" in
        "$field":*)
          local value="${line#"$field":}"
          value="${value## }"
          echo "$value"
          return 0
          ;;
      esac
    fi
  done < "$file"
  return 1
}

sanitize_filename() {
  local name="$1"
  # Replace underscores with hyphens
  name="${name//_/-}"
  # Strip non-alphanumeric characters except hyphens and dots
  name=$(echo "$name" | sed 's/[^a-zA-Z0-9._-]//g')
  echo "$name"
}

transform_frontmatter() {
  # Input: CC memory file path, project name
  # Output: Obsidian-compatible frontmatter to stdout
  local file="$1"
  local project="$2"
  local today
  today=$(date +%Y-%m-%d)

  # Parse CC frontmatter fields
  local name="" description="" type="" in_frontmatter=false
  local status="" last_validated="" superseded_by="" questioned_reason=""
  local referenced_count="" last_referenced=""

  while IFS= read -r line; do
    if [[ "$line" == "---" ]]; then
      if $in_frontmatter; then
        break
      else
        in_frontmatter=true
        continue
      fi
    fi

    if $in_frontmatter; then
      local trimmed="${line#"${line%%[![:space:]]*}"}"
      case "$trimmed" in
        name:*)
          name="${trimmed#name:}"
          name="${name## }"
          ;;
        description:*)
          description="${trimmed#description:}"
          description="${description## }"
          ;;
        type:*)
          type="${trimmed#type:}"
          type="${type## }"
          ;;
        status:*)
          status="${trimmed#status:}"
          status="${status## }"
          ;;
        last-validated:*)
          last_validated="${trimmed#last-validated:}"
          last_validated="${last_validated## }"
          ;;
        superseded-by:*)
          superseded_by="${trimmed#superseded-by:}"
          superseded_by="${superseded_by## }"
          ;;
        questioned-reason:*)
          questioned_reason="${trimmed#questioned-reason:}"
          questioned_reason="${questioned_reason## }"
          ;;
        referenced-count:*)
          referenced_count="${trimmed#referenced-count:}"
          referenced_count="${referenced_count## }"
          ;;
        last-referenced:*)
          last_referenced="${trimmed#last-referenced:}"
          last_referenced="${last_referenced## }"
          ;;
      esac
    fi
  done < "$file"

  # Default type if missing
  if [[ -z "$type" ]]; then
    type="unknown"
  fi

  # Default status to active if absent
  if [[ -z "$status" ]]; then
    status="active"
  fi

  # Output Obsidian frontmatter
  echo "---"
  echo "tags:"
  echo "  - claude-memory"
  echo "  - $project"
  echo "project: $project"
  echo "memory-type: $type"
  echo "source: claude-code"
  echo "synced: $today"
  echo "status: $status"
  if [[ -n "$name" ]]; then
    echo "name: $name"
  fi
  if [[ -n "$description" ]]; then
    echo "description: $description"
  fi
  if [[ -n "$last_validated" ]]; then
    echo "last-validated: $last_validated"
  fi
  if [[ -n "$superseded_by" ]]; then
    echo "superseded-by: \"[[$superseded_by]]\""
  fi
  if [[ -n "$questioned_reason" ]]; then
    echo "questioned-reason: $questioned_reason"
  fi
  if [[ -n "$referenced_count" ]]; then
    echo "referenced-count: $referenced_count"
  fi
  if [[ -n "$last_referenced" ]]; then
    echo "last-referenced: $last_referenced"
  fi
  echo "---"
}

get_body() {
  # Extract body content (everything after the second ---)
  # If no frontmatter delimiters exist, output the entire file
  local file="$1"
  local in_frontmatter=false past_frontmatter=false
  local -a buffer=()

  while IFS= read -r line; do
    if [[ "$line" == "---" ]]; then
      if $in_frontmatter; then
        past_frontmatter=true
        continue
      else
        in_frontmatter=true
        continue
      fi
    fi

    if $past_frontmatter; then
      echo "$line"
    else
      buffer+=("$line")
    fi
  done < "$file"

  # If no frontmatter was found, output the buffered content (entire file)
  if ! $past_frontmatter && ! $in_frontmatter; then
    for line in "${buffer[@]}"; do
      echo "$line"
    done
  fi
}

inject_wikilinks() {
  # Input: body text via stdin or $1
  # Output: body with wikilinks injected + ## Related section
  local body="$1"

  # Collect vault filenames for matching
  local -a vault_names=()
  for scan_dir in "${WIKILINK_DIRS[@]}"; do
    local full_dir="$OBSIDIAN_VAULT/$scan_dir"
    if [[ -d "$full_dir" ]]; then
      while IFS= read -r f; do
        local fname
        fname=$(basename "$f" .md)
        vault_names+=("$fname")
      done < <(find "$full_dir" -maxdepth 1 -name "*.md" -type f 2>/dev/null)
    fi
  done

  if [[ ${#vault_names[@]} -eq 0 ]]; then
    echo "$body"
    return
  fi

  # Find matches and replace first occurrence in body
  local -a matched=()
  local processed_body="$body"

  for name in "${vault_names[@]}"; do
    # Case-sensitive exact substring match (FR-019)
    if echo "$processed_body" | grep -qF "$name"; then
      # Replace only the first occurrence with [[name]]
      # Use awk to replace only first match
      processed_body=$(echo "$processed_body" | awk -v search="$name" -v replace="[[$name]]" '{
        if (!done && index($0, search) > 0) {
          pos = index($0, search)
          $0 = substr($0, 1, pos-1) replace substr($0, pos+length(search))
          done = 1
        }
        print
      }')
      matched+=("$name")
    fi
  done

  echo "$processed_body"

  # Append Related section if any matches found
  if [[ ${#matched[@]} -gt 0 ]]; then
    echo ""
    echo "## Related"
    echo ""
    for m in "${matched[@]}"; do
      echo "- [[$m]]"
    done
  fi
}

sync_file() {
  local file="$1"

  # Extract project directory name from path
  # Path format: ~/.claude/projects/<project-dir>/memory/<file>.md
  local project_dir
  project_dir=$(basename "$(dirname "$(dirname "$file")")")
  local project_name
  project_name=$(extract_project_name "$project_dir")

  # Sanitize output filename
  local basename_file
  basename_file=$(basename "$file")
  local output_name
  output_name=$(sanitize_filename "$basename_file")

  # Create project output directory
  local output_dir="$OUTPUT_DIR/$project_name"
  mkdir -p "$output_dir"

  local output_file="$output_dir/$output_name"

  # Check for broken superseded-by references
  local file_status
  file_status=$(parse_frontmatter_field "$file" "status" 2>/dev/null || true)
  if [[ "$file_status" == "revised" ]]; then
    local superseded_ref
    superseded_ref=$(parse_frontmatter_field "$file" "superseded-by" 2>/dev/null || true)
    if [[ -n "$superseded_ref" ]]; then
      local mem_dir
      mem_dir=$(dirname "$file")
      if [[ ! -f "$mem_dir/$superseded_ref" ]]; then
        echo "WARNING: broken superseded-by reference in $(basename "$file"): $superseded_ref not found" >&2
      fi
    fi
  fi

  # Transform frontmatter
  local frontmatter
  frontmatter=$(transform_frontmatter "$file" "$project_name")

  # Get body content
  local body
  body=$(get_body "$file")

  # Inject wikilinks into body
  local processed_body
  processed_body=$(inject_wikilinks "$body")

  # Write output file
  {
    echo "$frontmatter"
    echo "$processed_body"
  } > "$output_file"

  return 0
}

generate_moc() {
  local moc_file="$OUTPUT_DIR/MOC-Claude-Memory.md"
  local today
  today=$(date +%Y-%m-%d)

  # Collect all project directories
  local -a projects=()
  local _moc_proj_dir _moc_proj_name
  while IFS= read -r _moc_proj_dir; do
    _moc_proj_name=$(basename "$_moc_proj_dir")
    projects+=("$_moc_proj_name")
  done < <(find "$OUTPUT_DIR" -mindepth 1 -maxdepth 1 -type d ! -name '.*' 2>/dev/null | sort)

  # Write MOC header
  {
    echo "---"
    echo "tags:"
    echo "  - MOC"
    echo "  - claude-memory"
    echo "synced: $today"
    echo "---"
    echo ""
    echo "# Claude Memory Index"
    echo ""
    echo "Map of Content for all synced Claude Code memories."
    echo ""

    if [[ ${#projects[@]} -eq 0 ]]; then
      echo "No project memories synced yet."
    else
      for project in "${projects[@]}"; do
        # Skip the insights directory (handled separately below)
        [[ "$project" == "insights" ]] && continue

        echo "## $project"
        echo ""

        # List all markdown files in the project directory
        while IFS= read -r note_file; do
          local note_name
          note_name=$(basename "$note_file" .md)

          # Read name, description, type, and status from frontmatter
          local name="" description="" mem_type="" note_status="" q_reason=""
          local in_fm=false
          while IFS= read -r line; do
            if [[ "$line" == "---" ]]; then
              if $in_fm; then
                break
              else
                in_fm=true
                continue
              fi
            fi
            if $in_fm; then
              case "$line" in
                name:*) name="${line#name:}"; name="${name## }" ;;
                description:*) description="${line#description:}"; description="${description## }" ;;
                memory-type:*) mem_type="${line#memory-type:}"; mem_type="${mem_type## }" ;;
                status:*) note_status="${line#status:}"; note_status="${note_status## }" ;;
                questioned-reason:*) q_reason="${line#questioned-reason:}"; q_reason="${q_reason## }" ;;
              esac
            fi
          done < "$note_file"

          # Format entry with type badge and status indicator
          local badge=""
          if [[ -n "$mem_type" && "$mem_type" != "unknown" ]]; then
            badge="\`[$mem_type]\` "
          fi
          local status_tag=""
          if [[ "$note_status" == "questioned" ]]; then
            if [[ -n "$q_reason" ]]; then
              status_tag=" \`[questioned: $q_reason]\`"
            else
              status_tag=" \`[questioned]\`"
            fi
          elif [[ "$note_status" == "retired" ]]; then
            status_tag=" \`[retired]\`"
          elif [[ "$note_status" == "revised" ]]; then
            status_tag=" \`[revised]\`"
          fi
          if [[ -n "$description" ]]; then
            echo "- ${badge}[[$note_name]] - $description${status_tag}"
          else
            echo "- ${badge}[[$note_name]]${status_tag}"
          fi
        done < <(find "$OUTPUT_DIR/$project" -maxdepth 1 -name "*.md" -type f 2>/dev/null | sort)

        echo ""
      done
    fi

    # Concepts section: list concept files from Claude-Memory/concepts/
    local concepts_dir="$OUTPUT_DIR/concepts"
    if [[ -d "$concepts_dir" ]]; then
      local -a concept_files=()
      while IFS= read -r f; do
        concept_files+=("$f")
      done < <(find "$concepts_dir" -maxdepth 1 -name "*.md" -type f 2>/dev/null | sort)

      if [[ ${#concept_files[@]} -gt 0 ]]; then
        local -a concept_entries=()
        for concept_file in "${concept_files[@]}"; do
          [[ ! -r "$concept_file" ]] && continue

          local concept_note_name
          concept_note_name=$(basename "$concept_file" .md)
          local c_description="" c_status="" c_source_count="" c_membership_count="" in_c_fm=false
          while IFS= read -r line; do
            if [[ "$line" == "---" ]]; then
              if $in_c_fm; then break; else in_c_fm=true; continue; fi
            fi
            if $in_c_fm; then
              case "$line" in
                description:*) c_description="${line#description:}"; c_description="${c_description## }" ;;
                status:*) c_status="${line#status:}"; c_status="${c_status## }" ;;
                source-count:*) c_source_count="${line#source-count:}"; c_source_count="${c_source_count## }" ;;
                membership-count:*) c_membership_count="${line#membership-count:}"; c_membership_count="${c_membership_count## }" ;;
              esac
            fi
          done < "$concept_file"

          [[ "$c_status" == "retired" || "$c_status" == "merged" ]] && continue

          local c_badge=""
          if [[ -n "$c_source_count" && -n "$c_membership_count" ]]; then
            c_badge="\`[${c_source_count} sources, ${c_membership_count} members]\` "
          fi
          local c_status_tag=""
          if [[ "$c_status" == "questioned" ]]; then
            c_status_tag=" \`[questioned]\`"
          fi

          local entry=""
          if [[ -n "$c_description" ]]; then
            entry="- ${c_badge}[[$concept_note_name]] - $c_description${c_status_tag}"
          else
            entry="- ${c_badge}[[$concept_note_name]]${c_status_tag}"
          fi
          concept_entries+=("$entry")
        done

        if [[ ${#concept_entries[@]} -gt 0 ]]; then
          echo "## Concepts"
          echo ""
          for entry in "${concept_entries[@]}"; do
            echo "$entry"
          done
          echo ""
        fi
      fi
    fi

    # Insights section: list insight notes from Claude-Memory/insights/
    local insights_dir="$OUTPUT_DIR/insights"
    if [[ -d "$insights_dir" ]]; then
      local -a insight_files=()
      while IFS= read -r f; do
        insight_files+=("$f")
      done < <(find "$insights_dir" -maxdepth 1 -name "*.md" -type f 2>/dev/null | sort)

      if [[ ${#insight_files[@]} -gt 0 ]]; then
        local -a insight_entries=()
        for insight_file in "${insight_files[@]}"; do
          [[ ! -r "$insight_file" ]] && continue

          local insight_note_name
          insight_note_name=$(basename "$insight_file" .md)
          local i_description="" i_source_projects="" i_status="" in_i_fm=false in_sp=false
          while IFS= read -r line; do
            if [[ "$line" == "---" ]]; then
              if $in_i_fm; then break; else in_i_fm=true; continue; fi
            fi
            if $in_i_fm; then
              case "$line" in
                description:*) i_description="${line#description:}"; i_description="${i_description## }"; in_sp=false ;;
                status:*) i_status="${line#status:}"; i_status="${i_status## }"; in_sp=false ;;
                source-projects:*) in_sp=true ;;
                *[![:space:]]*)
                  if [[ "$line" == *:* ]]; then
                    in_sp=false
                  elif $in_sp; then
                    local trimmed="${line#"${line%%[![:space:]]*}"}"
                    if [[ "$trimmed" == "- "* ]]; then
                      local sp_val="${trimmed#- }"
                      if [[ -n "$i_source_projects" ]]; then
                        i_source_projects="$i_source_projects, $sp_val"
                      else
                        i_source_projects="$sp_val"
                      fi
                    fi
                  fi
                  ;;
              esac
            fi
          done < "$insight_file"

          [[ "$i_status" == "retired" || "$i_status" == "revised" ]] && continue

          local entry=""
          if [[ -n "$i_description" && -n "$i_source_projects" ]]; then
            entry="- [[$insight_note_name]] - $i_description (projects: $i_source_projects)"
          elif [[ -n "$i_description" ]]; then
            entry="- [[$insight_note_name]] - $i_description"
          else
            entry="- [[$insight_note_name]]"
          fi
          insight_entries+=("$entry")
        done

        if [[ ${#insight_entries[@]} -gt 0 ]]; then
          echo "## Insights"
          echo ""
          for entry in "${insight_entries[@]}"; do
            echo "$entry"
          done
          echo ""
        fi
      fi
    fi
  } > "$moc_file"
}

detect_active_projects() {
  local last_sync_ts=0
  if [[ -f "$LAST_SYNC_FILE" ]]; then
    if stat -f %m "$LAST_SYNC_FILE" &>/dev/null; then
      last_sync_ts=$(stat -f %m "$LAST_SYNC_FILE")
    else
      last_sync_ts=$(stat -c %Y "$LAST_SYNC_FILE" 2>/dev/null || echo 0)
    fi
  fi

  while IFS= read -r mem_dir; do
    local has_recent=false
    while IFS= read -r file; do
      local file_mtime
      if stat -f %m "$file" &>/dev/null; then
        file_mtime=$(stat -f %m "$file")
      else
        file_mtime=$(stat -c %Y "$file" 2>/dev/null || echo 0)
      fi
      if [[ "$file_mtime" -gt "$last_sync_ts" ]]; then
        has_recent=true
        break
      fi
    done < <(find "$mem_dir" -maxdepth 1 -name "*.md" -type f ! -name "MEMORY.md" 2>/dev/null)
    if $has_recent; then
      echo "$mem_dir"
    fi
  done < <(find "$CC_MEMORY_DIR" -maxdepth 2 -type d -name "memory" 2>/dev/null)
}

track_activation() {
  local active_projects
  active_projects=$(detect_active_projects)

  if [[ -z "$active_projects" ]]; then
    return 0
  fi

  local tracked=0
  while IFS= read -r mem_dir; do
    while IFS= read -r file; do
      local status=""
      local in_fm=false
      while IFS= read -r line; do
        if [[ "$line" == "---" ]]; then
          if $in_fm; then break; else in_fm=true; continue; fi
        fi
        if $in_fm; then
          local trimmed="${line#"${line%%[![:space:]]*}"}"
          case "$trimmed" in
            status:*) status="${trimmed#status:}"; status="${status## }" ;;
          esac
        fi
      done < "$file"
      [[ "$status" == "questioned" ]] && continue
      update_activation_fields "$file" 1
      tracked=$((tracked + 1))
    done < <(find "$mem_dir" -maxdepth 1 -name "*.md" -type f ! -name "MEMORY.md" 2>/dev/null)
  done <<< "$active_projects"

  if [[ $tracked -gt 0 ]]; then
    echo "$tracked memories activation-tracked"
  fi
}

update_activation_fields() {
  local file="$1"
  local increment="${2:-1}"
  local today
  today=$(date "+%Y-%m-%d")
  local tmp
  tmp=$(mktemp "${file}.XXXXXX") || return 1
  awk -v inc="$increment" -v today="$today" '
    BEGIN { in_fm=0; fm_count=0; ref_set=0; last_set=0 }
    /^---$/ {
      fm_count++
      if (fm_count == 1) { in_fm=1; print; next }
      if (fm_count == 2) {
        in_fm=0
        if (!ref_set) { print "referenced-count: " inc }
        if (!last_set) { print "last-referenced: " today }
        print; next
      }
    }
    in_fm && /^referenced-count:/ {
      split($0, parts, ":")
      old_val = parts[2] + 0
      print "referenced-count: " (old_val + inc)
      ref_set=1; next
    }
    in_fm && /^last-referenced:/ {
      print "last-referenced: " today
      last_set=1; next
    }
    { print }
  ' "$file" > "$tmp" && mv "$tmp" "$file" || { rm -f "$tmp"; return 1; }
}

flag_memory_questioned() {
  local file="$1"
  local reason="$2"
  local tmp
  tmp=$(mktemp "${file}.XXXXXX") || return 1
  awk -v reason="$reason" '
    BEGIN { in_fm=0; fm_count=0; status_set=0; reason_set=0 }
    /^---$/ {
      fm_count++
      if (fm_count == 1) { in_fm=1; print; next }
      if (fm_count == 2) {
        in_fm=0
        if (!status_set) { print "status: questioned" }
        if (!reason_set) { print "questioned-reason: " reason }
        print; next
      }
    }
    in_fm && /^status:/ { print "status: questioned"; status_set=1; next }
    in_fm && /^questioned-reason:/ { print "questioned-reason: " reason; reason_set=1; next }
    { print }
  ' "$file" > "$tmp" && mv "$tmp" "$file" || { rm -f "$tmp"; return 1; }
}

check_staleness() {
  local age_flagged=0

  local validation_days="${STALENESS_VALIDATION_DAYS:-$(read_config_field "validation_threshold_days" 2>/dev/null)}"
  validation_days="${validation_days:-90}"
  local inactive_no_refs_days="${STALENESS_INACTIVE_NO_REFS_DAYS:-$(read_config_field "inactive_no_refs_threshold_days" 2>/dev/null)}"
  inactive_no_refs_days="${inactive_no_refs_days:-60}"
  local active_protection_days="${STALENESS_ACTIVE_PROTECTION_DAYS:-$(read_config_field "active_protection_days" 2>/dev/null)}"
  active_protection_days="${active_protection_days:-30}"

  local threshold_date inactive_threshold_date active_threshold_date
  if date -j -v-1d "+%Y-%m-%d" &>/dev/null; then
    threshold_date=$(date -j -v-${validation_days}d "+%Y-%m-%d")
    inactive_threshold_date=$(date -j -v-${inactive_no_refs_days}d "+%Y-%m-%d")
    active_threshold_date=$(date -j -v-${active_protection_days}d "+%Y-%m-%d")
  else
    threshold_date=$(date -d "$validation_days days ago" "+%Y-%m-%d" 2>/dev/null || echo "1970-01-01")
    inactive_threshold_date=$(date -d "$inactive_no_refs_days days ago" "+%Y-%m-%d" 2>/dev/null || echo "1970-01-01")
    active_threshold_date=$(date -d "$active_protection_days days ago" "+%Y-%m-%d" 2>/dev/null || echo "1970-01-01")
  fi

  while IFS= read -r mem_dir; do
    while IFS= read -r file; do
      local status="" validated="" ref_count="" last_ref="" in_fm=false
      while IFS= read -r line; do
        if [[ "$line" == "---" ]]; then
          if $in_fm; then break; else in_fm=true; continue; fi
        fi
        if $in_fm; then
          local trimmed="${line#"${line%%[![:space:]]*}"}"
          case "$trimmed" in
            status:*) status="${trimmed#status:}"; status="${status## }" ;;
            last-validated:*) validated="${trimmed#last-validated:}"; validated="${validated## }" ;;
            referenced-count:*) ref_count="${trimmed#referenced-count:}"; ref_count="${ref_count## }" ;;
            last-referenced:*) last_ref="${trimmed#last-referenced:}"; last_ref="${last_ref## }" ;;
          esac
        fi
      done < "$file"

      [[ "$status" == "retired" || "$status" == "revised" ]] && continue

      # Active protection: recently referenced memories are never flagged
      if [[ -n "$last_ref" ]] && [[ "$last_ref" > "$active_threshold_date" || "$last_ref" == "$active_threshold_date" ]]; then
        continue
      fi

      local should_flag=false
      local flag_reason="age"

      if [[ -n "$ref_count" ]] || [[ -n "$last_ref" ]]; then
        # Has activation data
        local ref_count_num=$((ref_count + 0))
        if [[ $ref_count_num -eq 0 ]]; then
          # Zero references: tighter threshold
          if [[ -z "$validated" ]]; then
            should_flag=true
            flag_reason="inactive"
          elif [[ "$validated" < "$inactive_threshold_date" ]]; then
            should_flag=true
            flag_reason="inactive"
          fi
        else
          # Has references but not recent: standard age threshold
          if [[ -z "$validated" ]]; then
            should_flag=true
          elif [[ "$validated" < "$threshold_date" ]]; then
            should_flag=true
          fi
        fi
      else
        # No activation data (legacy): fall back to age-only
        if [[ -z "$validated" ]]; then
          should_flag=true
        elif [[ "$validated" < "$threshold_date" ]]; then
          should_flag=true
        fi
      fi

      if $should_flag; then
        local current_status="${status:-active}"
        if is_valid_transition "$current_status" "questioned"; then
          flag_memory_questioned "$file" "$flag_reason"
          age_flagged=$((age_flagged + 1))
        fi
      fi
    done < <(find "$mem_dir" -maxdepth 1 -name "*.md" -type f ! -name "MEMORY.md" 2>/dev/null)
  done < <(find "$CC_MEMORY_DIR" -maxdepth 2 -type d -name "memory" 2>/dev/null)

  echo "$age_flagged"
}

read_config_field() {
  local field="$1"
  local config_file
  config_file="$(dirname "$(dirname "$(dirname "${BASH_SOURCE[0]}")")")/memory/knowledge/config.yaml"
  if [[ -f "$config_file" ]]; then
    awk -v field="$field" '$1 == field":" { print $2 }' "$config_file" 2>/dev/null
  fi
}

parse_concept_membership() {
  local concept_file="$1"
  local in_membership=false
  while IFS= read -r line; do
    if [[ "$line" == "## Membership" ]]; then
      in_membership=true
      continue
    fi
    if $in_membership && [[ "$line" =~ ^## ]] && [[ "$line" != "### "* ]]; then
      break
    fi
    if $in_membership && [[ "$line" =~ \`([^/]+)/ ]]; then
      echo "${BASH_REMATCH[1]}"
    fi
  done < "$concept_file" | sort -u
}

parse_insight_projects() {
  local insight_file="$1"
  local in_fm=false in_sp=false
  while IFS= read -r line; do
    if [[ "$line" == "---" ]]; then
      if $in_fm; then break; else in_fm=true; continue; fi
    fi
    if $in_fm; then
      if [[ "$line" =~ ^source-projects: ]]; then
        local inline="${line#source-projects:}"
        inline="${inline## }"
        if [[ "$inline" =~ ^\[.*\]$ ]]; then
          echo "$inline" | tr -d '[]' | tr ',' '\n' | sed 's/^ *//;s/ *$//'
          return
        fi
        in_sp=true
        continue
      fi
      if $in_sp; then
        if [[ "$line" =~ ^[[:space:]]*-[[:space:]]+(.*) ]]; then
          echo "${BASH_REMATCH[1]}" | sed 's/^ *//;s/ *$//'
        else
          break
        fi
      fi
    fi
  done < "$insight_file"
}

build_knowledge_entries() {
  local cfg_concepts_dir
  cfg_concepts_dir=$(read_config_field concepts_dir || true)
  local concepts_dir="$OUTPUT_DIR/${cfg_concepts_dir:-concepts}"
  local insights_dir="$OUTPUT_DIR/insights"

  declare -gA KNOWLEDGE_MAP

  if [[ -d "$concepts_dir" ]]; then
    while IFS= read -r cfile; do
      local cstatus
      cstatus=$(parse_frontmatter_field "$cfile" "status" || true)
      [[ "$cstatus" == "retired" || "$cstatus" == "merged" || "$cstatus" == "questioned" ]] && continue

      local cname cdesc
      cname=$(parse_frontmatter_field "$cfile" "name" || true)
      cdesc=$(parse_frontmatter_field "$cfile" "description" || true)
      [[ -z "$cname" ]] && continue

      local entry="- [$cname]($cfile) — $cdesc"

      while IFS= read -r proj; do
        [[ -z "$proj" ]] && continue
        KNOWLEDGE_MAP["$proj"]+="${entry}"$'\n'
      done < <(parse_concept_membership "$cfile")
    done < <(find "$concepts_dir" -maxdepth 1 -name "*.md" -type f 2>/dev/null)

    # Hierarchy-aware relevance: if concept A generalizes concept B,
    # and A is relevant to project P, then B is also relevant to P.
    while IFS= read -r cfile; do
      local cname gen_line
      cname=$(parse_frontmatter_field "$cfile" "name" || true)
      [[ -z "$cname" ]] && continue

      # Parse generalizes list from frontmatter
      local in_gen=false
      while IFS= read -r line; do
        if [[ "$line" =~ ^generalizes: ]]; then
          local inline_val="${line#generalizes:}"
          inline_val="${inline_val## }"
          if [[ "$inline_val" == "[]" || -z "$inline_val" ]]; then
            in_gen=true
            continue
          fi
          break
        fi
        if $in_gen; then
          if [[ "$line" =~ ^[[:space:]]*-[[:space:]]+(.*) ]]; then
            local child_name="${BASH_REMATCH[1]}"
            child_name="${child_name## }"
            child_name="${child_name%% }"
            local child_file="$concepts_dir/${child_name}.md"
            if [[ -f "$child_file" ]]; then
              local child_desc
              child_desc=$(parse_frontmatter_field "$child_file" "description" || true)
              local child_entry="- [$child_name]($child_file) — $child_desc"
              # Add child concept to all projects where parent is relevant
              for proj in "${!KNOWLEDGE_MAP[@]}"; do
                if echo "${KNOWLEDGE_MAP[$proj]}" | grep -qF "[$cname]"; then
                  if ! echo "${KNOWLEDGE_MAP[$proj]}" | grep -qF "[$child_name]"; then
                    KNOWLEDGE_MAP["$proj"]+="${child_entry}"$'\n'
                  fi
                fi
              done
            fi
          else
            in_gen=false
          fi
        fi
      done < "$cfile"
    done < <(find "$concepts_dir" -maxdepth 1 -name "*.md" -type f 2>/dev/null)
  fi

  if [[ -d "$insights_dir" ]]; then
    while IFS= read -r ifile; do
      local iname idesc
      iname=$(parse_frontmatter_field "$ifile" "name" || true)
      idesc=$(parse_frontmatter_field "$ifile" "description" || true)
      [[ -z "$iname" ]] && continue

      local entry="- [$iname]($ifile) — $idesc"

      while IFS= read -r proj; do
        [[ -z "$proj" ]] && continue
        KNOWLEDGE_MAP["$proj"]+="${entry}"$'\n'
      done < <(parse_insight_projects "$ifile")
    done < <(find "$insights_dir" -maxdepth 1 -name "*.md" -type f 2>/dev/null)
  fi
}

write_knowledge_section() {
  local memory_md="$1"
  local entries="$2"

  if [[ ! -f "$memory_md" ]]; then
    mkdir -p "$(dirname "$memory_md")"
    {
      echo "## Knowledge"
      echo ""
      echo "$entries"
    } > "$memory_md"
    return
  fi

  # Compare existing Knowledge section with new content; skip write if unchanged
  if grep -q "^## Knowledge" "$memory_md"; then
    local existing
    existing=$(sed -n '/^## Knowledge$/,$p' "$memory_md")
    local new_section
    new_section=$(printf '## Knowledge\n\n%s\n' "$entries")
    if [[ "$existing" == "$new_section" ]]; then
      return
    fi
    if [[ "$(uname)" == "Darwin" ]]; then
      sed -i '' '/^## Knowledge$/,$d' "$memory_md"
    else
      sed -i '/^## Knowledge$/,$d' "$memory_md"
    fi
  fi

  # Strip trailing blank lines to prevent whitespace accumulation across syncs
  local tmp
  tmp=$(cat "$memory_md")
  printf '%s\n' "$tmp" > "$memory_md"

  {
    echo ""
    echo "## Knowledge"
    echo ""
    echo "$entries"
  } >> "$memory_md"
}

refresh_all_knowledge_indexes() {
  unset KNOWLEDGE_MAP
  declare -gA KNOWLEDGE_MAP
  build_knowledge_entries

  if [[ ${#KNOWLEDGE_MAP[@]} -eq 0 ]]; then
    return
  fi

  while IFS= read -r mem_dir; do
    local proj_dir_name
    proj_dir_name=$(basename "$(dirname "$mem_dir")")
    local short_name
    short_name=$(extract_project_name "$proj_dir_name")

    if [[ -n "${KNOWLEDGE_MAP[$short_name]+_}" ]]; then
      local memory_md="$mem_dir/MEMORY.md"
      write_knowledge_section "$memory_md" "${KNOWLEDGE_MAP[$short_name]}"
    fi
  done < <(find "$CC_MEMORY_DIR" -maxdepth 2 -type d -name "memory" 2>/dev/null)
}

check_distillation_needed() {
  local last_distill_file="$OUTPUT_DIR/.last-distill"

  local threshold
  threshold=$(read_config_field "suggestion_threshold")
  threshold="${threshold:-20}"

  local count=0
  if [[ ! -f "$last_distill_file" ]]; then
    # No prior distillation: count all memories
    while IFS= read -r mem_dir; do
      local total
      total=$(find "$mem_dir" -maxdepth 1 -name "*.md" -type f ! -name "MEMORY.md" 2>/dev/null | wc -l)
      count=$((count + total))
    done < <(find "$CC_MEMORY_DIR" -maxdepth 2 -type d -name "memory" 2>/dev/null)
  else
    # Count memories newer than last distillation
    while IFS= read -r mem_dir; do
      local newer
      newer=$(find "$mem_dir" -maxdepth 1 -name "*.md" -type f ! -name "MEMORY.md" -newer "$last_distill_file" 2>/dev/null | wc -l)
      count=$((count + newer))
    done < <(find "$CC_MEMORY_DIR" -maxdepth 2 -type d -name "memory" 2>/dev/null)
  fi

  if [[ $count -ge $threshold ]]; then
    write_distill_suggestion "$count"
  fi
}

write_distill_suggestion() {
  local count="$1"
  local global_memory="$HOME/.claude/MEMORY.md"
  local last_distill_file="$OUTPUT_DIR/.last-distill"
  local last_date="unknown"
  if [[ -f "$last_distill_file" ]]; then
    if stat -f %Sm -t %Y-%m-%d "$last_distill_file" &>/dev/null; then
      last_date=$(stat -f %Sm -t %Y-%m-%d "$last_distill_file")
    elif stat -c %y "$last_distill_file" &>/dev/null; then
      last_date=$(stat -c %y "$last_distill_file" | cut -d' ' -f1)
    fi
  fi

  local suggestion
  if [[ "$last_date" == "unknown" ]]; then
    suggestion="- [Distillation suggested](memory-distill-suggestion.md) — ${count} memories, never distilled"
  else
    suggestion="- [Distillation suggested](memory-distill-suggestion.md) — ${count} new memories since last run (${last_date})"
  fi

  if [[ ! -f "$global_memory" ]]; then
    echo "$suggestion" > "$global_memory"
    return
  fi

  if grep -qF "Distillation suggested" "$global_memory"; then
    if [[ "$(uname)" == "Darwin" ]]; then
      sed -i '' "s|.*Distillation suggested.*|${suggestion}|" "$global_memory"
    else
      sed -i "s|.*Distillation suggested.*|${suggestion}|" "$global_memory"
    fi
  else
    echo "$suggestion" >> "$global_memory"
  fi
}

check_project_activity() {
  local inactive_flagged=0
  local now
  now=$(date +%s)
  local threshold=$((60 * 86400))

  while IFS= read -r mem_dir; do
    local newest_mtime=0
    while IFS= read -r file; do
      local mtime
      if stat -f %m "$file" &>/dev/null; then
        mtime=$(stat -f %m "$file")
      else
        mtime=$(stat -c %Y "$file" 2>/dev/null || echo "0")
      fi
      [[ $mtime -gt $newest_mtime ]] && newest_mtime=$mtime
    done < <(find "$mem_dir" -maxdepth 1 -name "*.md" -type f ! -name "MEMORY.md" 2>/dev/null)

    [[ $newest_mtime -eq 0 ]] && continue

    local age=$((now - newest_mtime))
    if [[ $age -gt $threshold ]]; then
      while IFS= read -r file; do
        local status="" in_fm=false
        while IFS= read -r line; do
          if [[ "$line" == "---" ]]; then
            if $in_fm; then break; else in_fm=true; continue; fi
          fi
          if $in_fm; then
            case "$line" in status:*) status="${line#status:}"; status="${status## }" ;; esac
          fi
        done < "$file"

        [[ "$status" == "retired" || "$status" == "revised" || "$status" == "questioned" ]] && continue

        local current_status="${status:-active}"
        if is_valid_transition "$current_status" "questioned"; then
          flag_memory_questioned "$file" "project-inactive"
          inactive_flagged=$((inactive_flagged + 1))
        fi
      done < <(find "$mem_dir" -maxdepth 1 -name "*.md" -type f ! -name "MEMORY.md" 2>/dev/null)
    fi
  done < <(find "$CC_MEMORY_DIR" -maxdepth 2 -type d -name "memory" 2>/dev/null)

  echo "$inactive_flagged"
}

# --- Main ---

main() {
  # Skip sync in transient sessions (e.g., "claude plugin install" triggers
  # SessionEnd but cancels hooks before completion)
  if [[ "${CLAUDE_CODE_SAFE_MODE:-}" == "1" ]] || \
     [[ "${CLAUDE_CODE_SIMPLE:-}" == "1" ]]; then
    return 0
  fi

  # Validate vault exists
  if [[ ! -d "$OBSIDIAN_VAULT" ]]; then
    echo "ERROR: Obsidian vault not found at $OBSIDIAN_VAULT" >&2
    return 1
  fi

  # Ensure output directory exists
  mkdir -p "$OUTPUT_DIR"

  # Acquire lock
  acquire_lock || return 0

  # Ensure lock is released on any exit (error, signal, or normal)
  trap release_lock EXIT

  # Track activation for memories in projects that had sessions
  track_activation

  # Run staleness detection before sync so flagged files are synced in one pass
  local age_count inactive_count
  age_count=$(check_staleness)
  inactive_count=$(check_project_activity)

  local total_flagged=$((age_count + inactive_count))
  if [[ $total_flagged -gt 0 ]]; then
    echo "$total_flagged memories flagged as questioned ($age_count age, $inactive_count project-inactive)"
  fi

  # Find changed files (includes any staleness-modified files)
  local changed_files
  changed_files=$(find_changed_files)

  if [[ -z "$changed_files" ]]; then
    # No files to sync, but still run housekeeping
    check_distillation_needed
    refresh_all_knowledge_indexes
    trap - EXIT
    release_lock
    return 0
  fi

  # Sync each changed file
  local synced=0
  while IFS= read -r file; do
    if sync_file "$file"; then
      synced=$((synced + 1))
    fi
  done <<< "$changed_files"

  # Generate MOC if any files were synced
  if [[ $synced -gt 0 ]]; then
    generate_moc
  fi

  # Update last-sync timestamp
  touch "$LAST_SYNC_FILE"

  # Check if distillation should be suggested
  check_distillation_needed

  # Refresh knowledge indexes in all project MEMORY.md files
  refresh_all_knowledge_indexes

  # Release lock and clear trap
  trap - EXIT
  release_lock
}

# Only run main when executed directly (not sourced for testing)
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  main "$@"
fi
