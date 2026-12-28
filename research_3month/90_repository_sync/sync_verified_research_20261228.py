#!/usr/bin/env python3
"""2026-12-28 research sync. Run in the user's dedicated WSL Git clone.
Never transfer raw pages, full prompts/responses, checkpoints, or private plans.
Public projections carry original hashes and are not substitutes for originals.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REPO = Path.home() / "LightRAG-github-sync"
PROJECT = Path("/mnt/d/xiangmu/LightRAG-main")
ALG = Path("/home/fangx/bac_gnn_crf_research")
F = Path("/mnt/f/BAC+LightRAG/bac_gnn_crf_research/experiments")
REVIEW = Path("/mnt/d/xiangmu/ALG20_本地复核/分析用")
DEST = Path("research_3month/20_algorithm/BAC-GNN-CRF")
INT = DEST / "experiments/integration"
RES = ALG / "experiments/integration/results"
ARCHIVE = Path("research_3month/00_project_management/研究进度存档.md")
MANIFEST = Path("research_3month/90_repository_sync/local_artifacts_sha256.txt")
URL = "https://github.com/fxm0730/LightRAG.git"
CLOUD = {
    INT / "results/alg20_diagnostics.json": (
        REVIEW / "alg20_diagnostics.json",
        "828c8da6583a26b1694751f6221d40e61680f51d8446af1ec4bed975c992599f"),
    INT / "results/alg21_schema_conflicts_v1_0.json": (
        REVIEW / "alg21_schema_conflicts_v1_0.json",
        "98fc6d9271e8711bbc2d254e20562e0ada56806758bf7c4b6f6fe7492e18e011"),
    INT / "alg19_batch.py": (
        Path("/mnt/d/xiangmu/alg19_batch.py"),
        "38fb0fce0ee49cf45c3e58ab30cbec471f1e2712deb89d04863c0f85879102f1"),
    INT / "results/ALG22_语义评价报告_20261228.md": (
        RES / "ALG22_语义评价报告_20261228.md",
        "909bb62bc693503285c9010003d13f7115696d143242936c0d83ba893ee07fd5"),
    INT / "results/ALG22_加权语义评价_20261228.json": (
        RES / "ALG22_加权语义评价_20261228.json",
        "54328de38da91dc186d755dbae839a38ab33dac243130b3ad418aa945ec3b840"),
    INT / "alg20_review.py": (
        Path("/mnt/d/xiangmu/alg20_review.py"),
        "963332863121fafb77f23750d1680bc9a4a9deec8cee93a8754885ddf5d552ce"),
}
SECRET = re.compile(
    rb"(?:\bsk-[A-Za-z0-9_-]{16,}|\bgh[pousr]_[A-Za-z0-9_]{20,}|"
    rb"\bgithub_pat_[A-Za-z0-9_]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    rb"\bBearer [A-Za-z0-9._-]{20,})", re.I)
ASSIGNED_SECRET = re.compile(
    rb"""(?im)^\s*["']?(?:[A-Z0-9_]*(?:API_KEY|ACCESS_TOKEN|PASSWORD|SECRET_KEY))["']?\s*[:=]\s*["']?[A-Za-z0-9._/+\-=]{18,}["']?\s*[,;]?(?:\s*#.*)?$""")
PRIVATE = {"项目执行原则.md", "东北民族地方志知识图谱研究规划方案.docx"}
MAX = 95 * 1024 * 1024
OMIT_DIRS = {".git", "__pycache__", "backup", "backups", "raw", "raw_scan",
             "raw_scans", "original_scan", "original_scans", "original_pdf_pages",
             "原始扫描图片", "corrected_text", "models", "checkpoints", "datasets"}
MARK = re.compile(r"(?m)^<!-- CURRENT_PROGRESS_(\d{4}_\d{2}_\d{2})_(START|END) -->[ \t]*(?=\r?$)")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def git(*args, binary=False):
    return subprocess.check_output(
        ["git", "-C", str(REPO), *map(str,args)],
        text=not binary
    )


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(p):
    require(p.is_file() and not p.is_symlink(), f"缺少实际文件或为链接：{p}")
    require(p.stat().st_size <= MAX, f"文件超过95MiB：{p}")
    return p.read_bytes()


def load(p):
    return json.loads(read(p).decode("utf-8-sig"))


def jbytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def demote(s):
    return MARK.sub(lambda m: m.group(0).replace("CURRENT_PROGRESS_", "HISTORICAL_PROGRESS_", 1), s)


def normalized(s):
    return "".join(s.split())


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


def check_public(path, data, pages):
    require(len(data) <= MAX, f"超限：{path}")
    require(not any(p in PRIVATE or p.startswith(".env") for p in path.parts), f"保护文件：{path}")
    require(not SECRET.search(data) and not ASSIGNED_SECRET.search(data),
            f"疑似凭据，停止，未显示或上传内容：{path}")
    if path.suffix.lower() in {".json", ".md", ".py", ".sh", ".csv", ".txt"}:
        content = data.decode("utf-8-sig")
        if path.suffix.lower() == ".json":
            fields = strings(json.loads(content))
        else:
            fields = [content]
        for field in fields:
            compact = normalized(field)
            if len(compact) >= 150:
                require(not any(page in compact for page in pages),
                        f"含完整试验原文页，保持本地，停止：{path}")


def walk_code(root):
    if not root.is_dir():
        return
    for here, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in OMIT_DIRS
                         and not d.startswith((".venv", ".", "release_preview"))
                         and not (Path(here)/d).is_symlink())
        for name in sorted(files):
            p = Path(here) / name
            if p.suffix.lower() in {".py", ".sh"} and not p.is_symlink() and not name.startswith("."):
                yield p


def native_projection(chunks):
    # Exact model predictions, not complete source pages or native prompt/response dumps.
    entities, relations = [], []
    for nodes, edges in chunks:
        for rows in nodes.values():
            for e in rows:
                entities.append({k:e[k] for k in ("entity_name","entity_type","description") if k in e})
        for rows in edges.values():
            for r in rows:
                relations.append({k:r[k] for k in ("src_id","tgt_id","keywords","description","weight") if k in r})
    return {"entities":entities,"relations":relations}


def safe_relative(root, rel):
    p = root / rel
    require(p.resolve().is_relative_to(root.resolve()), f"路径越界：{rel}")
    return p


def build_plan():
    plan = {}
    records = load(RES / "alg16_source_pages_v1_0.json")
    require(len(records["sources"]) == 11 and records["pending_source_count"] == 0,
            "原文页定位统计与11页实验不一致")
    pages = [normalized(x["text"]) for x in records["sources"]]
    require(all(len(x)>=150 for x in pages), "原文页数据异常")

    def put(dest, data):
        require(not dest.is_absolute() and ".." not in dest.parts, f"非法目标：{dest}")
        check_public(dest, data, pages)
        if dest in plan:
            require(plan[dest] == data, f"多个来源内容冲突：{dest}")
        plan[dest] = data

    def source(src, dest):
        put(dest, read(src))

    def report(p, dest, value):
        put(dest, jbytes({"publication_kind":"public_projection",
                          "original_filename":p.name,
                          "original_sha256":digest(read(p)),
                          "raw_pages_included":False,
                          "raw_llm_prompts_or_responses_included":False,
                          "data":value}))

    # Local archive is authoritative, but do not discard any remote history.
    local = read(PROJECT / ARCHIVE)
    remote = git("show", f"origin/main:{ARCHIVE.as_posix()}", binary=True)
    lt, rt = local.decode("utf-8-sig"), remote.decode("utf-8-sig")
    marks = list(MARK.finditer(lt))
    require(len(marks)==2 and marks[0].group(2)=="START" and
            marks[1].group(2)=="END" and marks[0].group(1)==marks[1].group(1),
            "唯一存档的权威区块标记异常")
    require(marks[0].group(1) >= "2026_12_28" and "ALG22-20261228-9dec8e60" in lt,
            "本地未找到已确认的12月28日存档")
    require(all(m.group(1)<=marks[0].group(1) for m in MARK.finditer(rt)),
            "远程有更晚的权威记录，禁止覆盖")
    require(local==remote or demote(rt).replace("\r\n","\n").strip() in lt.replace("\r\n","\n"),
            "远程历史记录未完整包含在本地，禁止覆盖")
    put(ARCHIVE, local)

    # Preexisting published baseline, audits, and December 7 results are retained.
    # Source code only; raw data, model files, unreviewed reports never enter by extension alone.
    for rel in ("src", "experiments"):
        root = ALG / rel
        for p in walk_code(root):
            source(p, DEST / rel / p.relative_to(root))
    # The exact archived ALG19 and ALG20 programs are in CLOUD. Missing local
    # copies are restored from their SHA256-verified committed copies, not rerun.

    # Verified run metadata only (never open checkpoints).
    runs = ["NER_04_bac_gnn_crf_external_v1_1", "NER_05_bac_gnn_crf_gated_v1_1",
            *[f"NER_{model}_matched_seed_{seed}_v1_0"
              for model in ("04","05") for seed in ("20261204","20261205")]]
    expected = [8,8,12,11,12,11]
    for run,n in zip(runs,expected):
        root = F / run
        certs = sorted(root.glob("*.complete.json"))
        require(len(certs)==n, f"正式实验完成凭证数量异常：{run}")
        for p in [root/"run_manifest.json",root/"final_summary.json",*certs]:
            source(p, DEST/"reports/run_metadata"/run/p.name)

    # Safe aggregate reports, exact bytes, for all verified stages.
    for name in (
        "alg15_formal_schema_audit_v1_0.json",
        "alg16_pilot_candidates_v1_0.json",
        "alg17_batch_comparison_v1_0.json",
        "alg19_abc_summary_v1_0.json",
        "alg19_manual_review_selection_v1_0.json",
    ):
        source(RES / name, INT / "results" / name)
    # The first inference and bridge are a known synthetic smoke pair.
    # They are not the 11 real pages, and preserve their original completion status.
    infer=ALG/"experiments/inference_results/ner04_smoke_20261228_110911_589250.json"
    if infer.is_file():
        smoke_result=load(infer)
        require(smoke_result.get("validation")=="SMOKE_PASS" and smoke_result.get("test_set_used") is False,
                "NER推理烟雾结果状态异常")
        report(infer,DEST/"experiments/inference_results/ner04_smoke_public_20261228.json",
               {k:smoke_result[k] for k in ("model","validation","test_set_used","entities","bio_tags") if k in smoke_result})
    bridge=RES/"ner_lightrag_bridge_20261228_111321_255398.json"
    if bridge.is_file():
        payload=load(bridge)
        require(payload.get("validation")=="BRIDGE_SMOKE_PASS" and payload.get("source_kind")=="synthetic_smoke_test",
                "初次协同接口结果状态异常")
        report(bridge,INT/"results/ner_lightrag_bridge_smoke_public_20261228.json",
               {k:payload[k] for k in ("schema_version","validation","source_kind","source_sha256",
                         "candidates","relation_status","schema_mapping_status","approved_for_graph_insert") if k in payload})
    smoke = RES / "alg14_b08ca7bf418c6d1d"
    source(smoke/"offline_audit_v1_0.json", INT/"results"/smoke.name/"offline_audit_v1_0.json")
    raw = load(smoke/"comparison.json")
    require(raw["status"]=="BOTH_NATIVE_ARMS_PASS", "ALG14状态异常")
    report(smoke/"comparison.json",INT/"results"/smoke.name/"public_comparison.json",
           {"status":raw["status"],"A":native_projection(raw["baseline"]),
            "B":native_projection(raw["ner_guided"])})

    # Source inventories and NER candidate outputs: publish evidence hashes and
    # spans, never the 11 complete input pages or evidence-string duplication.
    report(RES/"alg16_source_pages_v1_0.json", INT/"results/alg16_source_pages_public_v1_0.json",
           {"located_source_count":11,"sources":[
             {k:x[k] for k in ("source_id","file_path","source_sha256","sample_ids",
               "text_length","page_file_located","exact_original_chunk_verified","gold_standard") if k in x}
             for x in records["sources"]]})
    batch = load(RES/"alg16_batch_ner_results_v1_0.json")
    require(batch["status"]=="BATCH_NER_PASS" and len(batch["page_results"])==11,
            "ALG16推理状态异常")
    output=[]
    for page in batch["page_results"]:
        p=page["lightrag_payload"]
        output.append({**{k:p[k] for k in ("source_id","file_path","source_kind","source_sha256",
                "offset_convention","approved_for_graph_insert") if k in p},
                "candidates":[{k:c[k] for k in ("candidate_id","entity_name","ner_type","start","end",
                                "model","confidence","status") if k in c} for c in p["candidates"]]})
    require(sum(len(x["candidates"]) for x in output)==236,"NER候选数量异常")
    report(RES/"alg16_batch_ner_results_v1_0.json",INT/"results/alg16_batch_ner_results_public_v1_0.json",
           {"status":batch["status"],"page_results":output})

    ab=load(RES/"alg17_batch_comparison_v1_0.json")
    abc=load(RES/"alg19_abc_summary_v1_0.json")
    require(ab["status"]=="BATCH_COMPARISON_PASS" and abc["status"]=="ALG19_ABC_COMPARISON_PASS"
            and len(ab["pages"])==len(abc["pages"])==11,"A/B/C 未完整完成")
    require(digest(read(RES/"alg17_batch_comparison_v1_0.json"))==abc["hashes"]["ab_summary"],
            "A/B汇总与C组记录的哈希不符")
    byid={x["source_id"]:x for x in ab["pages"]}
    for page in abc["pages"]:
        sid=page["source_id"]
        a=byid[sid]
        abpath=safe_relative(RES,Path(a["result_dir"]).name+"/comparison.json")
        cpath=safe_relative(RES,page["c_file"])
        r=load(abpath)
        c=load(cpath)
        require(digest(read(cpath))==page["c_sha256"] and
                r["status"]=="BOTH_NATIVE_ARMS_PASS" and c["status"]=="PASS" and
                r["text"]==c["text"] and digest(r["text"].encode())==page["source_sha256"],
                f"A/B/C对应关系不符：{sid}")
        common={"source_id":sid,"file_path":page["file_path"],"source_sha256":page["source_sha256"]}
        report(abpath,INT/"results"/abpath.parent.name/"public_comparison.json",
               {**common,"status":r["status"],"A":native_projection(r["baseline"]),
                "B":native_projection(r["ner_guided"])})
        report(cpath,INT/"results"/cpath.relative_to(RES).parent/("public_"+cpath.name),
               {**common,"status":c["status"],"C":native_projection(c["native_extraction_result"])})
    # Original ALG20/21 diagnosis reports were verified against ALG22 input
    # hashes and archived. Restore missing local copies from these bytes too.
    # Cloud-verified reports already committed. Match the exact release bytes.
    for dest,(local,sha) in CLOUD.items():
        data=read(REPO/dest)
        require(digest(data)==sha,f"已上传报告或程序哈希不一致：{dest}")
        if local.exists():
            require(read(local)==data,f"本地与已上传成果存在冲突：{local}")
        put(dest,data)
    return plan


def write(path,data):
    require(not path.is_symlink(), f"拒绝符号链接：{path}")
    path.parent.mkdir(parents=True,exist_ok=True)
    require(path.resolve().is_relative_to(REPO.resolve()) if path.is_relative_to(REPO) else True,
            f"目标越界：{path}")
    path.write_bytes(data)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--apply",action="store_true")
    args=ap.parse_args()
    require(REPO.is_dir() and PROJECT.is_dir() and ALG.is_dir(), "工作区缺失")
    require(git("remote","get-url","origin").strip()==URL,"远程仓库不符")
    require(git("branch","--show-current").strip()=="main","请使用专用克隆 main 分支")
    require(not git("status","--porcelain"),"克隆目录非干净，保护现有文件")
    require(git("rev-parse","HEAD")==git("rev-parse","origin/main"),
            "请先 fast-forward 到 origin/main")
    mount = subprocess.check_output(["findmnt","-rn","-M","/mnt/f","-o","TARGET,SOURCE,FSTYPE"],text=True).strip()
    require(mount=="/mnt/f F: 9p" and F.is_dir(),"F盘未正确挂载或实际路径异常")
    plan=build_plan()
    changed=[p for p,data in sorted(plan.items()) if not (REPO/p).is_file() or (REPO/p).read_bytes()!=data]
    print(f"核验范围: {len(plan)} 个文件；需新增或更新: {len(changed)} 个")
    print("历史图谱发布包与12月7日已同步成果保留，不重拷或重算；原文、提示词、响应原件、模型及盲审原始材料不公开。")
    for p in changed:
        print("SYNC",p)
    if not args.apply:
        print("RESULT: SYNC_PREVIEW_PASS")
        return
    # Protect the user from overwriting a file changed after validation.
    for p,(local,sha) in CLOUD.items():
        if not local.exists():
            local.parent.mkdir(parents=True,exist_ok=True)
            with local.open("xb") as f:
                f.write(plan[p])
    for p in changed:
        write(REPO/p,plan[p])
    if changed:
        git("add","--",*changed)

    # SHA256 manifest: cover all tracked managed paths including the old release.
    # Read files once, and don't regenerate unrelated data or checkpoints.
    tracked=git("ls-files","-z",binary=True).decode("utf-8").split("\0")
    scopes=("research_3month/","吉林通志知识图谱成果/","research/jilin-tongzhi-knowledge-graph/v7.3-baseline-release/")
    lines=[]
    legacy_navigation = {'research/README.md', 'research/PROJECT_PROGRESS_2026-12-03.md', 'research/bac-gnn-crf/README.md'}
    for name in sorted({n for n in tracked if n.startswith(scopes) or n in legacy_navigation}):
        p=Path(name)
        if p==MANIFEST:
            continue
        file=REPO/p
        require(file.is_file() and not file.is_symlink(),f"托管文件异常：{p}")
        # Only newly staged code/reports are scanned for credential patterns.
        require(not any(x in PRIVATE for x in p.parts), f"已跟踪保护文件需人工核查：{p}")
        lines.append(f"{digest(file.read_bytes())}  {p.as_posix()}\n")
    manifest="".join(lines).encode("utf-8")
    if not (REPO/MANIFEST).is_file() or (REPO/MANIFEST).read_bytes()!=manifest:
        write(REPO/MANIFEST,manifest)
        git("add","--",MANIFEST)

    staged=set(filter(None,git("diff","--cached","--name-only","-z",binary=True).decode().split("\0")))
    require(staged <= {str(p) for p in changed}|{str(MANIFEST)}, "发现预期外暂存文件")
    if staged:
        subprocess.check_call(["git","-C",str(REPO),"commit","-m","research: sync verified December 28 research results and archive"])
        subprocess.check_call(["git","-C",str(REPO),"-c","http.version=HTTP/1.1","push","origin","main"])
    subprocess.check_call(["git","-C",str(REPO),"-c","http.version=HTTP/1.1","fetch","origin","main"])
    require(git("rev-parse","HEAD")==git("rev-parse","origin/main"),"远程HEAD未对齐")
    for path,data in {**plan,MANIFEST:manifest}.items():
        require(git("show","origin/main:"+path.as_posix(),binary=True)==data,f"远程回读不同：{path}")
    require(read(PROJECT/ARCHIVE)==plan[ARCHIVE],"主项目存档在同步过程中发生变化")
    require(not git("status","--porcelain"),"同步克隆仍有未提交改动")
    print("远程提交:",git("rev-parse","HEAD").strip())
    print("唯一进度存档 SHA256:",digest(plan[ARCHIVE]))
    print("RESULT: VERIFIED_RESEARCH_SYNC_PASS")
    print("保护边界：以上为已核验公开成果；原始数据及未授权文件本地保留。")

if __name__=="__main__":
    try:
        main()
    except (RuntimeError,OSError,ValueError,KeyError,subprocess.CalledProcessError) as exc:
        # No raw input or secrets in diagnostics.
        sys.exit(f"STOP: {exc}")
