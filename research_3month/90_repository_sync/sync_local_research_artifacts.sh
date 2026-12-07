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
GRAPH_DEST="吉林通志知识图谱成果/V7.3_发布包"

command -v git >/dev/null 2>&1 || { echo "缺少git，请先安装git。"; exit 1; }
command -v rsync >/dev/null 2>&1 || { echo "缺少rsync；请执行 sudo apt-get install rsync 后重试。"; exit 1; }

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
fi

copy_tree() {
  local src="$1"
  local dst="$2"
  if [[ -d "$src" ]]; then
    if [[ "$MODE" == "--dry-run" ]]; then
      rsync -avn --exclude="*.pt" --exclude="*.pth" --exclude="*.safetensors" --exclude="*.jsonl" --exclude=".env*" --exclude="*.pem" --exclude="*.key" "$src/" "$dst/"
    else
      mkdir -p "$dst"
      rsync -av --checksum --exclude="*.pt" --exclude="*.pth" --exclude="*.safetensors" --exclude="*.jsonl" --exclude=".env*" --exclude="*.pem" --exclude="*.key" "$src/" "$dst/"
    fi
  fi
}

copy_selected_files() {
  local src_root="$1"
  local dst_root="$2"
  local pattern="$3"
  [[ -d "$src_root" ]] || return 0
  while IFS= read -r -d '' file; do
    local rel="${file#"$src_root"/}"
    local target="$dst_root/$rel"
    if [[ "$MODE" == "--dry-run" ]]; then
      printf 'COPY %s -> %s\n' "$file" "$target"
    else
      mkdir -p "$(dirname "$target")"
      if [[ -e "$target" ]] && ! cmp -s "$file" "$target"; then
        echo "目标文件已存在且内容不同，拒绝静默覆盖：$target"
        exit 1
      fi
      install -m 0644 "$file" "$target"
    fi
  done < <(find "$src_root" -type f -name "$pattern" ! -path '*/__pycache__/*' -print0)
}

echo "========== 1. 算法源码 =========="
copy_selected_files "$ALG_ROOT/src" "$CLONE_DIR/$ALG_DEST/src" "*.py"
copy_selected_files "$ALG_ROOT/docs" "$CLONE_DIR/$ALG_DEST/docs" "*.md"
copy_selected_files "$ALG_ROOT/experiments" "$CLONE_DIR/$ALG_DEST/experiments" "*.py"

echo "========== 2. 算法验证报告 =========="
copy_selected_files "$ALG_ROOT/experiments/model_validation" "$CLONE_DIR/$ALG_DEST/reports/model_validation" "*.json"
copy_selected_files "$ALG_ROOT/experiments/baseline_comparison" "$CLONE_DIR/$ALG_DEST/reports/baseline_comparison" "*.json"

echo "========== 3. 正式实验运行摘要与完成凭证 =========="
if [[ -d "$ALG_RESULTS" ]]; then
  while IFS= read -r -d '' file; do
    rel="${file#"$ALG_RESULTS"/}"
    target="$CLONE_DIR/$ALG_DEST/reports/run_metadata/$rel"
    if [[ "$MODE" == "--dry-run" ]]; then
      printf 'COPY %s -> %s\n' "$file" "$target"
    else
      mkdir -p "$(dirname "$target")"
      if [[ -e "$target" ]] && ! cmp -s "$file" "$target"; then
        echo "运行摘要已存在且内容不同，拒绝覆盖：$target"
        exit 1
      fi
      install -m 0644 "$file" "$target"
    fi
  done < <(find "$ALG_RESULTS" -type f \( -name 'run_manifest.json' -o -name 'final_summary.json' -o -name '*.complete.json' \) -print0)
fi

echo "========== 4. 数据审计摘要 =========="
copy_selected_files "$ALG_ROOT/datasets/derived" "$CLONE_DIR/$ALG_DEST/reports/data_audits" "*summary*.json"
copy_selected_files "$ALG_ROOT/datasets/derived" "$CLONE_DIR/$ALG_DEST/reports/data_audits" "*manifest*.json"

echo "========== 5. 吉林通志V7.3发布包 =========="
if [[ -d "$PROJECT_ROOT/github_release_jilin" ]]; then
  copy_tree "$PROJECT_ROOT/github_release_jilin" "$CLONE_DIR/$GRAPH_DEST"
else
  echo "未发现github_release_jilin，跳过该来源。"
fi

echo "========== 6. 吉林通志V7.4已验收审核成果 =========="
for rel in \
  run10_15_final_consistency_audit \
  run11_2_first_batch_source_matching \
  run11_3_master_audit_ledger \
  run11_4_full_relation_risk_screening \
  run11_4_1_rule_validation; do
  if [[ -d "$AUDIT_ROOT/$rel" ]]; then
    copy_tree "$AUDIT_ROOT/$rel" "$CLONE_DIR/$GRAPH_ROOT/V7.4_审核过程/$rel"
  fi
done

echo "========== 7. 最终交付目录中的正式文件 =========="
if [[ -d "$FINAL_DELIVERY" ]]; then
  while IFS= read -r -d '' file; do
    rel="${file#"$FINAL_DELIVERY"/}"
    case "$rel" in
      backup/*|release_preview_*/*|corrected_text/*|reports/ocr_manual_review/*|reports/original_pdf_pages/*|reports/original_scan_review/*|v7_3/original_page_review/*|v7_3/supplement_14_pages/*)
        continue
        ;;
    esac
    case "$file" in
      *.csv|*.json|*.md|*.xlsx|*.graphml|*.gexf|*.gephi|*.png) ;;
      *) continue ;;
    esac
    target="$CLONE_DIR/$GRAPH_ROOT/最终交付补充/$rel"
    if [[ "$MODE" == "--dry-run" ]]; then
      printf 'COPY %s -> %s\n' "$file" "$target"
    else
      mkdir -p "$(dirname "$target")"
      if [[ -e "$target" ]] && ! cmp -s "$file" "$target"; then
        echo "更新已版本化的最终交付文件：$target"
      fi
      install -m 0644 "$file" "$target"
    fi
  done < <(find "$FINAL_DELIVERY" -type f -print0)
fi

echo "========== 8. 安全扫描 =========="
if [[ "$MODE" == "--apply" ]]; then
  if find "$CLONE_DIR/$ALG_DEST" "$CLONE_DIR/$GRAPH_ROOT" -type f \( -name '*.pt' -o -name '*.pth' -o -name '*.safetensors' -o -name '*.jsonl' -o -name '.env*' -o -name '*.pem' -o -name '*.key' -o -name '*.token' -o -name '*.secret' -o -name 'id_rsa*' \) -print -quit 2>/dev/null | grep -q .; then
    echo "发现禁止同步的权重/密钥文件，停止提交。"
    exit 1
  fi
  if find "$CLONE_DIR/$ALG_DEST" "$CLONE_DIR/$GRAPH_ROOT" -type f -size +95M -print -quit 2>/dev/null | grep -q .; then
    echo "发现超过95MiB的文件，停止提交并单独审查。"
    exit 1
  fi
fi

if [[ "$MODE" == "--dry-run" ]]; then
  echo "预览结束。确认清单后运行：$0 --apply"
  exit 0
fi

echo "========== 9. 同步唯一进度存档到本地解压目录 =========="
LOCAL_ARCHIVE="$PROJECT_ROOT/$REMOTE_ARCHIVE"
REMOTE_TMP="$(mktemp)"
trap 'rm -f "$REMOTE_TMP"' EXIT

if git -C "$CLONE_DIR" show "origin/main:$REMOTE_ARCHIVE" > "$REMOTE_TMP"; then
  if grep -q 'CURRENT_PROGRESS_2026_12_07_START' "$REMOTE_TMP"; then
    if [[ -f "$LOCAL_ARCHIVE" ]] && grep -q 'CURRENT_PROGRESS_2026_12_06_START' "$LOCAL_ARCHIVE"; then
      mkdir -p "$(dirname "$LOCAL_ARCHIVE")"
      install -m 0644 "$REMOTE_TMP" "$LOCAL_ARCHIVE"
      echo "本地唯一进度存档已更新为远程2026-12-07版本。"
    elif [[ -f "$LOCAL_ARCHIVE" ]] && cmp -s "$REMOTE_TMP" "$LOCAL_ARCHIVE"; then
      echo "本地唯一进度存档已同步。"
    else
      echo "本地进度存档不是已知的2026-12-06旧版；为防止覆盖新内容，跳过自动替换。"
    fi
  fi
fi

echo "========== 10. Git提交与推送 =========="
git -C "$CLONE_DIR" add "$ALG_DEST" "$GRAPH_ROOT"

if ! git -C "$CLONE_DIR" diff --cached --quiet; then
  git -C "$CLONE_DIR" -c core.quotepath=false status --short
  git -C "$CLONE_DIR" commit -m "research: sync verified BAC-GNN-CRF and Jilin Tongzhi artifacts"
  git -C "$CLONE_DIR" push origin main
else
  echo "没有新增或变化的成果文件，无需重复提交。"
fi

echo "========== 11. 最终状态 =========="
git -C "$CLONE_DIR" log -1 --oneline
git -C "$CLONE_DIR" status --short
echo "同步脚本执行结束。"
