#!/usr/bin/env bash
set -euo pipefail

MODE="${1:---dry-run}"
REPO_URL="https://github.com/fxm0730/LightRAG.git"
CLONE_DIR="${HOME}/LightRAG-github-sync"
PROJECT_ROOT="/mnt/d/xiangmu/LightRAG-main"
ALG_ROOT="/home/fangx/bac_gnn_crf_research"
ALG_RESULTS="/mnt/f/bac_gnn_crf_research/experiments"
AUDIT_ROOT="$PROJECT_ROOT/results/audit_v74_military"
FINAL_DELIVERY="$PROJECT_ROOT/results/final_delivery"
GRAPH_ROOT="吉林通志知识图谱成果"
REMOTE_ARCHIVE="research_3month/00_project_management/研究进度存档.md"
ALG_DEST="research_3month/20_algorithm/BAC-GNN-CRF"
GRAPH_DEST="$GRAPH_ROOT/V7.3_发布包"
PLAN_DOCX="/mnt/d/xiangmu/东北民族地方志知识图谱研究规划方案.docx"
BASELINE_RELEASE="$PROJECT_ROOT/research/jilin-tongzhi-knowledge-graph/v7.3-baseline-release"

command -v git >/dev/null 2>&1 || { echo "缺少git，请先安装git。"; exit 1; }
command -v rsync >/dev/null 2>&1 || { echo "缺少rsync；请执行 sudo apt-get install rsync 后重试。"; exit 1; }
command -v sha256sum >/dev/null 2>&1 || { echo "缺少sha256sum。"; exit 1; }

if [[ "$MODE" != "--dry-run" && "$MODE" != "--apply" ]]; then
  echo "用法：$0 [--dry-run|--apply]"
  exit 2
fi

if [[ ! -d "$PROJECT_ROOT" || ! -d "$ALG_ROOT" ]]; then
  echo "主项目或算法工作区不存在，停止。"
  exit 1
fi

if ! mountpoint -q /mnt/f; then
  echo "F盘未独立挂载，停止；禁止从根文件系统的空/mnt/f目录同步。"
  exit 1
fi

MOUNT_INFO="$(findmnt -rn -M /mnt/f -o TARGET,SOURCE,FSTYPE)"
if [[ "$MOUNT_INFO" != "/mnt/f F: 9p" ]]; then
  echo "F盘挂载源异常：$MOUNT_INFO"
  exit 1
fi

if [[ "$MODE" == "--dry-run" ]]; then
  echo "模式：只读预览，不复制、不提交、不推送。"
else
  echo "模式：正式同步。"
fi

if [[ ! -d "$CLONE_DIR/.git" ]]; then
  if [[ "$MODE" == "--dry-run" ]]; then
    echo "尚无专用Git克隆：$CLONE_DIR"
    echo "正式执行 --apply 时将先克隆 $REPO_URL"
    exit 0
  fi
  git clone --depth 1 "$REPO_URL" "$CLONE_DIR"
fi

ORIGIN="$(git -C "$CLONE_DIR" remote get-url origin)"
if [[ "$ORIGIN" != "$REPO_URL" ]]; then
  echo "克隆目录origin不匹配：$ORIGIN"
  exit 1
fi

if [[ -n "$(git -C "$CLONE_DIR" status --porcelain)" ]]; then
  echo "专用克隆存在未提交改动，停止以保护用户文件：$CLONE_DIR"
  exit 1
fi

if [[ "$MODE" == "--apply" ]]; then
  git -C "$CLONE_DIR" fetch origin main
  git -C "$CLONE_DIR" pull --ff-only origin main

  echo "========== 预检：唯一研究进度存档 =========="
  LOCAL_ARCHIVE="$PROJECT_ROOT/$REMOTE_ARCHIVE"
  REMOTE_TMP="$(mktemp)"
  trap 'rm -f "$REMOTE_TMP"' EXIT
  if ! git -C "$CLONE_DIR" show "origin/main:$REMOTE_ARCHIVE" > "$REMOTE_TMP"; then
    echo "远程唯一进度存档读取失败，停止同步。"
    exit 1
  fi
  if [[ ! -f "$LOCAL_ARCHIVE" ]]; then
    echo "本地唯一研究进度存档不存在，停止同步。"
    exit 1
  elif ! cmp -s "$REMOTE_TMP" "$LOCAL_ARCHIVE"; then
    echo "本地与远程唯一研究进度存档不同；尚未复制任何成果，停止以保护本地内容。"
    diff -u "$REMOTE_TMP" "$LOCAL_ARCHIVE" | head -n 120 || true
    exit 1
  fi
  echo "PASS：本地与远程唯一研究进度存档完全一致。"
fi

is_excluded_rel() {
  local rel="$1"
  case "$rel" in
    00_project_management/研究进度存档.md|90_repository_sync/*|20_algorithm/BAC-GNN-CRF/*|\
    */__pycache__/*|__pycache__/*|*/.git/*|.git/*|\
    原始扫描图片/*|*/原始扫描图片/*|\
    raw_scan/*|*/raw_scan/*|raw_scans/*|*/raw_scans/*|\
    original_scan/*|*/original_scan/*|original_scans/*|*/original_scans/*|\
    original_pdf_pages/*|*/original_pdf_pages/*|\
    backup/*|*/backup/*|release_preview_*/*|*/release_preview_*/*|\
    corrected_text/*|*/corrected_text/*|\
    reports/ocr_manual_review/*|*/reports/ocr_manual_review/*|\
    reports/original_scan_review/*|*/reports/original_scan_review/*|\
    v7_3/original_page_review/*|*/v7_3/original_page_review/*|\
    v7_3/supplement_14_pages/*|*/v7_3/supplement_14_pages/*)
      return 0 ;;
  esac
  case "$(basename "$rel")" in
    *_backup.*|*.bak|*.tmp) return 0 ;;
  esac
  return 1
}

is_allowed_artifact() {
  local lower="${1,,}"
  case "$lower" in
    *.py|*.md|*.csv|*.json|*.xlsx|*.graphml|*.gexf|*.gephi|*.png|*.docx|*.sh)
      return 0 ;;
    *) return 1 ;;
  esac
}

copy_filtered_tree() {
  local src_root="$1"
  local dst_root="$2"
  local label="$3"

  if [[ ! -d "$src_root" ]]; then
    echo "未发现来源，跳过：$src_root"
    return 0
  fi

  echo "--- $label ---"
  while IFS= read -r -d '' file; do
    local rel="${file#"$src_root"/}"
    local target="$dst_root/$rel"

    is_excluded_rel "$rel" && continue
    is_allowed_artifact "$file" || continue
    if (( $(stat -c %s "$file") > 99614720 )); then
      printf 'REVIEW_LARGE %s (over 95 MiB; not copied)\n' "$file"
      continue
    fi

    if [[ "$MODE" == "--dry-run" ]]; then
      if [[ -e "$target" ]]; then
        if cmp -s "$file" "$target"; then
          printf 'SAME %s\n' "$file"
        else
          printf 'UPDATE %s -> %s\n' "$file" "$target"
        fi
      else
        printf 'COPY %s -> %s\n' "$file" "$target"
      fi
    else
      mkdir -p "$(dirname "$target")"
      if [[ ! -e "$target" ]] || ! cmp -s "$file" "$target"; then
        install -m 0644 "$file" "$target"
        printf 'SYNC %s\n' "$target"
      fi
    fi
  done < <(find "$src_root" -type f -print0)
}

copy_one_file() {
  local src="$1"
  local target="$2"
  if [[ ! -f "$src" ]]; then
    echo "未发现单文件来源，跳过：$src"
    return 0
  fi
  if (( $(stat -c %s "$src") > 99614720 )); then
    echo "REVIEW_LARGE：单文件超过95 MiB，未复制：$src"
    return 0
  fi
  if [[ "$MODE" == "--dry-run" ]]; then
    if [[ -e "$target" ]]; then
      if cmp -s "$src" "$target"; then
        printf 'SAME %s\n' "$src"
      else
        printf 'UPDATE %s -> %s\n' "$src" "$target"
      fi
    else
      printf 'COPY %s -> %s\n' "$src" "$target"
    fi
  else
    mkdir -p "$(dirname "$target")"
    if [[ ! -e "$target" ]] || ! cmp -s "$src" "$target"; then
      install -m 0644 "$src" "$target"
      printf 'SYNC %s\n' "$target"
    fi
  fi
}

copy_run_metadata() {
  [[ -d "$ALG_RESULTS" ]] || { echo "未发现F盘正式实验目录：$ALG_RESULTS"; return 0; }
  echo "--- F盘正式实验运行摘要与完成凭证 ---"
  while IFS= read -r -d '' file; do
    local rel="${file#"$ALG_RESULTS"/}"
    local target="$CLONE_DIR/$ALG_DEST/reports/run_metadata/$rel"
    if (( $(stat -c %s "$file") > 99614720 )); then
      printf 'REVIEW_LARGE %s (over 95 MiB; not copied)\n' "$file"
      continue
    fi
    if [[ "$MODE" == "--dry-run" ]]; then
      if [[ -e "$target" ]]; then
        if cmp -s "$file" "$target"; then
          printf 'SAME %s\n' "$file"
        else
          printf 'UPDATE %s -> %s\n' "$file" "$target"
        fi
      else
        printf 'COPY %s -> %s\n' "$file" "$target"
      fi
    else
      mkdir -p "$(dirname "$target")"
      if [[ ! -e "$target" ]] || ! cmp -s "$file" "$target"; then
        install -m 0644 "$file" "$target"
        printf 'SYNC %s\n' "$target"
      fi
    fi
  done < <(find "$ALG_RESULTS" -type f \( -name 'run_manifest.json' -o -name 'final_summary.json' -o -name '*.complete.json' \) -print0)
}

echo "========== 1. 项目研究文档与管理资料 =========="
copy_filtered_tree "$PROJECT_ROOT/research_3month" "$CLONE_DIR/research_3month" "研究规划、项目文档与已完成记录（跳过唯一进度存档、同步脚本和算法镜像目录）"
copy_one_file "$PLAN_DOCX" "$CLONE_DIR/research_3month/00_project_management/东北民族地方志知识图谱研究规划方案.docx"

echo "========== 2. BAC-GNN-CRF源码与研发文档 =========="
copy_filtered_tree "$ALG_ROOT/src" "$CLONE_DIR/$ALG_DEST/src" "算法源码"
copy_filtered_tree "$ALG_ROOT/docs" "$CLONE_DIR/$ALG_DEST/docs" "算法研发文档（仅可公开的MD文档；不复制论文全文TXT）"
copy_filtered_tree "$ALG_ROOT/experiments" "$CLONE_DIR/$ALG_DEST/experiments" "算法实验脚本、审核表、分析报告与结构化结果"
copy_filtered_tree "$ALG_ROOT/datasets/derived" "$CLONE_DIR/$ALG_DEST/reports/data_audits" "派生数据审计摘要与表格（排除JSONL原始/派生数据和二进制数组）"
copy_run_metadata

echo "========== 3. 吉林通志V7.3发布包与基准成果 =========="
copy_filtered_tree "$PROJECT_ROOT/github_release_jilin" "$CLONE_DIR/$GRAPH_DEST" "V7.3正式发布包"
copy_filtered_tree "$BASELINE_RELEASE" "$CLONE_DIR/research/jilin-tongzhi-knowledge-graph/v7.3-baseline-release" "V7.3基准发布目录（如存在）"

echo "========== 4. 吉林通志V7.4全量审核过程归档 =========="
copy_filtered_tree "$AUDIT_ROOT" "$CLONE_DIR/$GRAPH_ROOT/V7.4_审核过程/全量过程归档" "V7.4全量审核过程（保留候选/待审核状态；排除原始扫描图片、备份和临时文件）"

echo "========== 5. 吉林通志最终交付成果 =========="
copy_filtered_tree "$FINAL_DELIVERY" "$CLONE_DIR/$GRAPH_ROOT/最终交付补充" "最终交付目录（CSV/JSON/MD/XLSX/GraphML/GEXF/Gephi/PNG；排除原始扫描、备份和预览）"

echo "========== 6. 安全扫描 =========="
MANAGED_PATHS=("$CLONE_DIR/$ALG_DEST" "$CLONE_DIR/$GRAPH_ROOT" "$CLONE_DIR/research_3month")
if [[ -d "$CLONE_DIR/research/jilin-tongzhi-knowledge-graph/v7.3-baseline-release" ]]; then
  MANAGED_PATHS+=("$CLONE_DIR/research/jilin-tongzhi-knowledge-graph/v7.3-baseline-release")
fi
if [[ "$MODE" == "--apply" ]]; then
  if find "${MANAGED_PATHS[@]}" -type f \( \
    -name '*.pt' -o -name '*.pth' -o -name '*.safetensors' -o -name '*.jsonl' -o \
    -name '.env*' -o -name '*.pem' -o -name '*.key' -o -name '*.token' -o \
    -name '*.secret' -o -name 'id_rsa*' -o -name '*.pdf' -o -name '*.npy' \
  \) -print -quit 2>/dev/null | grep -q .; then
    echo "发现禁止同步的权重、原始数据、论文全文或密钥文件，停止提交。"
    exit 1
  fi
  LARGE_FILE="$(find "${MANAGED_PATHS[@]}" -type f -size +95M -print -quit 2>/dev/null || true)"
  if [[ -n "$LARGE_FILE" ]]; then
    echo "发现超过95MiB的文件，停止提交并单独审查：$LARGE_FILE"
    exit 1
  fi
fi

if [[ "$MODE" == "--dry-run" ]]; then
  echo "========== 7. 预览统计 =========="
  echo "请在终端中另行运行grep统计20261205与run11_5命中情况。"
  echo "预览结束。确认COPY/UPDATE清单和安全范围后运行：$0 --apply"
  exit 0
fi

echo "========== 7. 生成SHA256同步清单 =========="
MANIFEST="$CLONE_DIR/research_3month/90_repository_sync/local_artifacts_sha256.txt"
mkdir -p "$(dirname "$MANIFEST")"
(
  cd "$CLONE_DIR"
  HASH_PATHS=("$ALG_DEST" "$GRAPH_ROOT" research_3month)
  if [[ -d research/jilin-tongzhi-knowledge-graph/v7.3-baseline-release ]]; then
    HASH_PATHS+=(research/jilin-tongzhi-knowledge-graph/v7.3-baseline-release)
  fi
  find "${HASH_PATHS[@]}" -type f \
    ! -path "research_3month/90_repository_sync/local_artifacts_sha256.txt" \
    -print0 | sort -z | xargs -0 -r sha256sum
) > "$MANIFEST"
(
  cd "$CLONE_DIR"
  sha256sum -c research_3month/90_repository_sync/local_artifacts_sha256.txt
)

echo "========== 9. Git提交与推送 =========="
git -C "$CLONE_DIR" add -A -- "$ALG_DEST" "$GRAPH_ROOT" research_3month
if [[ -d "$CLONE_DIR/research/jilin-tongzhi-knowledge-graph/v7.3-baseline-release" ]]; then
  git -C "$CLONE_DIR" add -A -- research/jilin-tongzhi-knowledge-graph/v7.3-baseline-release
fi

if ! git -C "$CLONE_DIR" diff --cached --quiet; then
  git -C "$CLONE_DIR" -c core.quotepath=false status --short
  git -C "$CLONE_DIR" commit -m "research: sync verified algorithm, graph, audit and project artifacts"
  git -C "$CLONE_DIR" push origin main
else
  echo "没有新增或变化的成果文件，无需重复提交。"
fi

echo "========== 10. 远程同步状态核验 =========="
git -C "$CLONE_DIR" fetch origin main
LOCAL_HEAD="$(git -C "$CLONE_DIR" rev-parse HEAD)"
REMOTE_HEAD="$(git -C "$CLONE_DIR" rev-parse origin/main)"
if [[ "$LOCAL_HEAD" != "$REMOTE_HEAD" ]]; then
  echo "本地HEAD与远程main不一致，推送验收失败。"
  exit 1
fi
git -C "$CLONE_DIR" status --short
if [[ -n "$(git -C "$CLONE_DIR" status --porcelain)" ]]; then
  echo "同步仓库仍有未提交改动，验收失败。"
  exit 1
fi
echo "PASS：本地HEAD与origin/main一致；工作区干净。"
echo "SHA256清单：$MANIFEST"
echo "同步脚本执行结束。"
