#!/usr/bin/env python3
"""《吉林通志》ALG-19。复用 A/B，只调本机已生成的 C 组程序。

Ubuntu-Recovery 中运行，默认离线。加 --run 时只给缺失页发起抽取。
失败保留已保存的页面。重跑时先核验输入、模型设置、程序和已保存结果。
不调用 git、训练、图谱插入或测试集。日志和汇总不输出原文或密钥。
"""
import argparse
import fcntl
import getpass
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import warnings
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path.home() / "bac_gnn_crf_research" / "experiments" / "integration"
PROJECT = Path("/mnt/d/xiangmu/LightRAG-main")
RES = ROOT / "results"
LR = PROJECT / ".venv-lightrag/bin/python"
C_RUN = ROOT / "alg19_schema_guided_v1_0.py"
SCHEMA = RES / "alg15_formal_schema_audit_v1_0.json"
DRAFT = PROJECT / "results/audit_v74_military/run11_5_5_schema_constraints/schema_relation_constraints.json"
AB = RES / "alg17_batch_comparison_v1_0.json"
OUT = RES / "alg19_abc_summary_v1_0.json"
PROTOCOL = "NER_SCHEMA_GUIDED_V1"
ARMS = ("A", "B", "C")


class Stop(Exception):
    pass


def check(ok, message):
    if not ok:
        raise Stop(message)


def read(p):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError):
        raise Stop(f"无法读取完整 JSON，保留原件 {p}") from None


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(p):
    return sha(p.read_bytes())


def json_id(identity):
    return sha(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode())[:16]


def save_new(path, data):
    """先写完整的临时文件，再在同一 WSL 文件系统中独占发布。"""
    if path.exists():
        check(read(path) == data, f"已有文件与本轮不一致，未覆盖 {path}")
        return
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8",
                                     prefix=".alg19-", suffix=".tmp") as tmp:
        json.dump(data, tmp, indent=2, ensure_ascii=False, allow_nan=False)
        tmp.flush()
        os.fsync(tmp.fileno())
        os.link(tmp.name, path)
    check(read(path) == data, f"回读结果不一致 {path}")


def native(chunks):
    """与 ALG-17 使用相同的页内去重单位。"""
    ee, rr = [], []
    check(isinstance(chunks, list) and chunks, "抽取程序没有返回可解析文本块")
    for nodes, edges in chunks:
        for records in nodes.values():
            ee.extend((e["entity_name"], e["entity_type"]) for e in records)
        for records in edges.values():
            rr.extend((r["src_id"], r["tgt_id"], r["keywords"]) for r in records)
    check(ee or rr, "解析后实体和关系均为空，请核对原始响应，已保留文件")
    check(all(isinstance(s, str) for item in ee + rr for s in item),
          "原生抽取字段含非字符串，请检查格式")
    check(all(name.strip() for name, _ in ee), "存在空白实体名称")
    return sorted(set(ee)), sorted(set(rr)), len(ee), len(rr)


def maps(formal):
    """保留 ALG-18 的候选映射口径，另算整字段代码命中。"""
    entities = {}
    for zh, en in formal["formal_entities"].items():
        entities[zh.casefold()] = entities[en.casefold()] = zh
    for alias, zh in {
        "location": "地点", "place": "地点", "person": "人物", "organization": "组织机构",
        "event": "历史事件", "time": "时间", "document": "文献与作品",
        "ethnic group": "族群", "official position": "职官"
    }.items():
        if zh in formal["formal_entities"]:
            entities.setdefault(alias, zh)
    keywords = defaultdict(set)
    for code, item in formal["formal_relations"].items():
        for w in (code, item["name"]):
            keywords[w.casefold()].add(code)
    return entities, keywords


def measure(payload, raw, tables, codes, rules):
    ents, rels, raw_e, raw_r = raw
    by_type, by_label = tables
    types = defaultdict(set)
    names = {n for n, _ in ents}
    count = Counter(entities=len(ents), names=len(names), relations=len(rels),
                    name_matches=sum(n in payload["source_text"] for n in names),
                    raw_entity_records=raw_e, raw_relation_records=raw_r)
    for name, label in ents:
        zh = by_type.get(label.strip().casefold())
        if zh:
            types[name].add(zh)
            count["entity_type_mapped"] += 1
        if label.strip().casefold() == "unmapped_entity":
            count["unmapped_entity_explicit"] += 1
    for s, t, label in rels:
        if s not in names or t not in names:
            count["relations_missing_endpoint"] += 1
        # 与 ALG-18 的分词映射分开，整字段比较仅去首尾空白，保留大小写。
        if label.strip() in codes:
            count["whole_field_code"] += 1
        terms = [x.strip().casefold() for x in re.split(r"[,，;；|、]+", label) if x.strip()]
        hits = set().union(*(by_label.get(x, ()) for x in terms))
        if "unmapped_relation" in terms:
            count["unmapped_relation_explicit"] += 1
        if not hits:
            count["relation_mapping_pending"] += 1
            continue
        if len(hits) > 1:
            count["ambiguous_mapping"] += 1
            continue
        count["unique_relation_mapping"] += 1
        if any(x not in by_label for x in terms):
            count["unique_mapping_with_extra_terms"] += 1
        if not types[s] or not types[t]:
            count["endpoint_type_pending"] += 1
            continue
        allowed = {tuple(pair) for pair in rules[next(iter(hits))]["allowed_type_pairs"]}
        fwd = any((a, b) in allowed for a in types[s] for b in types[t])
        rev = any((b, a) in allowed for a in types[s] for b in types[t])
        if fwd and rev:
            count["draft_both"] += 1
        elif fwd:
            count["draft_forward_only"] += 1
        elif rev:
            count["draft_reverse_only"] += 1
        else:
            count["draft_type_review"] += 1
    return count


def metrics(count):
    keys = ("entities names relations name_matches entity_type_mapped whole_field_code "
            "unique_relation_mapping relations_missing_endpoint raw_entity_records "
            "raw_relation_records relation_mapping_pending ambiguous_mapping "
            "unique_mapping_with_extra_terms unmapped_entity_explicit unmapped_relation_explicit "
            "endpoint_type_pending draft_both draft_forward_only draft_reverse_only "
            "draft_type_review").split()
    result = {k: count[k] for k in keys}
    for key, denominator in (("name_matches", "names"), ("entity_type_mapped", "entities"),
                             ("unique_relation_mapping", "relations"), ("whole_field_code", "relations"),
                             ("relations_missing_endpoint", "relations")):
        d = count[denominator]
        result[key + "_rate"] = count[key] / d if d else None
    return result


def host_from(old):
    for base in ("https://api.deepseek.com", "https://api.deepseek.com/v1"):
        for host in (base, base + "/"):
            if sha(host.encode()) == old:
                return host
    raise Stop("A/B 的服务地址与预期的 DeepSeek 官方接口不符，已停止")


def validate_result(path, exp, payload, identity):
    obj = read(path)
    check(obj["status"] == "PASS" and obj["experiment"] == exp
          and obj["guided"] is (exp != "baseline")
          and obj["approved_for_graph_insert"] is False
          and obj["text"] == payload["source_text"] and obj["model"] == identity["model"]
          and obj["identity"] == identity, f"已存结果与输入、模型或实验组不一致 {path}")
    responses = obj["llm_responses"]
    check(isinstance(responses, list) and responses
          and all(isinstance(x, str) and x.strip() for x in responses),
          f"LLM 响应记录不完整 {path}")
    return native(obj["native_extraction_result"]), len(responses)


def check_input(payload, page):
    p = payload
    text = p["source_text"]
    check(p["source_kind"] == "jilin_tongzhi_pilot_page" and p["validation"] == "BATCH_NER_PASS"
          and p["approved_for_graph_insert"] is False and text.strip()
          and sha(text.encode()) == p["source_sha256"]
          and p["file_path"] == page["file_path"], f"原文与 A/B 来源不一致 {page['file_path']}")
    for item in p["candidates"]:
        a, b = item["start"], item["end"]
        check(0 <= a < b <= len(text) and text[a:b] == item["entity_name"]
              and item["status"] == "UNVERIFIED_CANDIDATE", f"候选与原文不符 {p['file_path']}")


def prepare():
    ab = read(AB)
    formal = read(SCHEMA)
    draft = read(DRAFT)
    codes = formal["formal_relations"]
    rules = draft["relations"]
    check(len(formal["formal_entities"]) == 15 and len(codes) == 35
          and set(codes) == set(rules) and formal["formal_entities"] == draft["entity_types"]
          and all(rules[k]["relation_name_zh"] == v["name"] for k, v in codes.items()),
          "Schema 或候选类型约束版本与 ALG-15 不符")
    check(ab["status"] == "BATCH_COMPARISON_PASS" and len(ab["pages"]) == 11,
          "未找到 11 页 A/B 完成记录")
    existing = {p["source_id"]: p for p in ab["pages"]}
    paths = sorted((RES / "alg17_inputs").glob("page_*.json"))
    check(len(paths) == len(existing) == 11, "11 页输入或 A/B 来源标识不完整")
    runner = C_RUN.read_text(encoding="utf-8")
    compile(runner, str(C_RUN), "exec")
    check(all(token in runner for token in (
        'await run_arm("schema_guided", True)', 'system_prompt += schema_prompt',
        'max_retries=0', 'max_tokens=4096', '"entity_extract_max_gleaning": 0',
        'finish_reason != "stop"', PROTOCOL)) and runner.count("await run_arm(") == 1,
        "当前程序与 ALG-19 准备版不符，请保留文件并核对版本")
    provenance = {
        "c_runner": digest(C_RUN), "formal_schema": digest(SCHEMA),
        "candidate_rules": digest(DRAFT), "ab_summary": digest(AB),
        "bridge": digest(ROOT / "ner_lightrag_bridge_v1_0.py")
    }
    todo = []
    used = set()
    tables = maps(formal)
    settings = set()
    total_candidates = 0
    for path in paths:
        p = read(path)
        sid = p["source_id"]
        check(sid in existing and sid not in used, f"输入页重复或未配对 {path.name}")
        used.add(sid)
        page = existing[sid]
        check_input(p, page)
        total_candidates += len(p["candidates"])
        folder = Path(page["result_dir"])
        check(folder.resolve().parent == RES.resolve(), "A/B 原始成果目录与本工作区不一致")
        old = read(folder / "ner_guided.json")["identity"]
        check(old["source_id"] == sid and old["source_kind"] == p["source_kind"]
              and old["file_path"] == p["file_path"] and old["source_sha256"] == p["source_sha256"]
              and old["candidate_payload"] == p["candidates"]
              and old["binding"] == "openai" and old["model"] == "deepseek-chat",
              f"第 {path.stem} 页 A/B 记录不匹配")
        settings.add((old["host_sha256"], old["native_source_sha256"], old["runner_sha256"]))
        counts, responses = {}, {}
        for arm, group, exp in (("A", "baseline", "baseline"), ("B", "guided", "ner_guided")):
            raw, responses[arm] = validate_result(folder / (exp + ".json"), exp, p, old)
            check(raw[0] == sorted(map(tuple, page[group]["entities"]))
                  and raw[1] == sorted(map(tuple, page[group]["relations"])),
                  f"A/B 汇总与存档不符 {path.stem} {arm}")
            counts[arm] = measure(p, raw, tables, codes, rules)
        identity = dict(old, protocol=PROTOCOL, schema_sha256=provenance["formal_schema"],
                        runner_sha256=provenance["c_runner"])
        cfile = RES / ("alg19_" + json_id(identity)) / "schema_guided.json"
        check(not cfile.parent.is_symlink() and not cfile.is_symlink(), f"请核对成果路径 {cfile}")
        todo.append(dict(path=path, payload=p, identity=identity, cfile=cfile, counts=counts,
                         input_hash=digest(path), responses=responses))
    check(len(settings) == 1, "A/B 记录中有多个实验配置，请分开处理")
    host_hash, native_hash, ab_hash = next(iter(settings))
    host = host_from(host_hash)
    provenance.update(native_source=native_hash, host=host_hash, ab_runner=ab_hash)
    check(total_candidates == 236, "NER 候选数与本批 236 条不一致")
    for arm, group in (("A", "baseline"), ("B", "guided")):
        sums = sum((j["counts"][arm] for j in todo), Counter())
        ref = ab["totals"][group]
        for label, orig in (("entities","entity_count"), ("relations","relation_count"),
                            ("names","unique_entity_name_count"), ("name_matches","name_exact_match_count"),
                            ("relations_missing_endpoint","missing_endpoints")):
            check(sums[label] == ref[orig], f"{arm} 组按页汇总与原始值不同 {label}")
    return todo, host, provenance, (tables, codes, rules), draft["status"]


def recover(job, context):
    path = job["cfile"]
    if not path.exists():
        return False
    raw, n = validate_result(path, "schema_guided", job["payload"], job["identity"])
    job["counts"]["C"] = measure(job["payload"], raw, *context)
    job["responses"]["C"] = n
    return True


def prompt_secret():
    check(sys.stdin.isatty(), "必须在交互式 WSL 终端执行，已停用明文回退")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            value = getpass.getpass("输入新 DeepSeek 密钥（隐藏输入，按回车启动，空回车退出） ").strip()
        except getpass.GetPassWarning:
            raise Stop("无法隐藏输入，未读取密钥") from None
    check(value, "已取消，本次未发送请求")
    check(re.fullmatch(r"sk-[A-Za-z0-9_-]{16,128}", value),
          "密钥格式未通过，本次未发送请求。请只在隐藏提示处输入一行新密钥")
    return value


def diagnose(log):
    """不转发子程序可能包含凭据、原文或提示词的输出。"""
    m = re.search(r"(?:HTTP状态码|Error code|HTTP status code)[:： ]+(\d{3})", log, re.I)
    if m:
        return "HTTP " + m.group(1)
    for token, why in (
        ("模型输出未正常结束", "响应结束标记异常，可能已截断"),
        ("AuthenticationError", "认证失败"),
        ("Timeout", "等待响应超时"),
        ("APIConnectionError", "网络连接失败"),
        ("ModuleNotFoundError", "LightRAG 环境缺少依赖"),
        ("AssertionError", "本机程序的前置检查或输出校验未通过"),
        ("实际抽取提示词未包含", "原文与提示词未正确绑定"),
        ("RateLimitError", "请求受限"),
        ("PermissionError", "路径权限异常"),
        ("FileNotFoundError", "输入或程序文件缺失"),
        ("大模型返回空结果", "返回内容为空"),
    ):
        if token in log:
            return why
    return "子程序失败，未回显可能包含私密信息的日志"


def run_one(job, host, secret, checksums):
    check(not job["cfile"].exists(), "已出现同页结果，请重新执行以便读取")
    check(digest(C_RUN) == checksums["c_runner"] and digest(SCHEMA) == checksums["formal_schema"]
          and digest(ROOT / "ner_lightrag_bridge_v1_0.py") == checksums["bridge"]
          and digest(job["path"]) == job["input_hash"]
          and digest(PROJECT / "lightrag/operate.py") == checksums["native_source"],
          "本轮运行期间文件发生了变化，停止后续请求")
    env = os.environ.copy()
    for var in ("OPENAI_API_KEY", "DEEPSEEK_API_KEY", "PYTHONOPTIMIZE", "OPENAI_LOG",
                "LLM_BINDING_API_KEY", "PYTHONINSPECT"):
        env.pop(var, None)
    env.update(LLM_BINDING="openai", LLM_MODEL="deepseek-chat", LLM_BINDING_HOST=host,
               LLM_BINDING_API_KEY=secret, PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run([str(LR), "-B", "-u", str(C_RUN), str(job["path"])],
                            cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    if result.returncode or "RESULT: SCHEMA_GUIDED_PASS" not in result.stdout:
        raise Stop(f"{job['path'].stem} {diagnose(result.stdout)}。保留已保存页，未自动重试")
    check(job["cfile"].is_file(), "子程序返回成功但预期目录中缺少文件，请勿直接重发")


def compare(jobs, hashes, draft_status):
    totals = {k: metrics(sum((j["counts"][k] for j in jobs), Counter())) for k in ARMS}
    details = []
    for j in jobs:
        p = j["payload"]
        details.append(dict(file_path=p["file_path"], source_id=p["source_id"],
                            source_sha256=p["source_sha256"], payload_sha256=j["input_hash"],
                            candidates=len(p["candidates"]),
                            c_file=str(j["cfile"].relative_to(RES)), c_sha256=digest(j["cfile"]),
                            saved_response_counts=j["responses"],
                            arms={k:metrics(j["counts"][k]) for k in ARMS}))
    changes = {}
    for old, new in (("A", "B"), ("B", "C"), ("A", "C")):
        differences = {}
        for label in ("name_matches_rate", "entity_type_mapped_rate",
                      "unique_relation_mapping_rate", "whole_field_code_rate",
                      "relations_missing_endpoint_rate"):
            a, b = totals[old][label], totals[new][label]
            delta = [x["arms"][new][label] - x["arms"][old][label] for x in details
                     if None not in (x["arms"][new][label], x["arms"][old][label])]
            differences[label] = dict(
                aggregate_delta_pp=round((b-a)*100, 6) if None not in (a, b) else None,
                paired_pages=len(delta), higher=sum(d>0 for d in delta),
                equal=sum(d==0 for d in delta), lower=sum(d<0 for d in delta))
        changes[new + "_minus_" + old] = differences
    report = dict(
        task="ALG-19", status="ALG19_ABC_COMPARISON_PASS", page_count=len(jobs),
        arms={"A":"baseline", "B":"ner_guided", "C":"schema_guided"}, model="deepseek-chat",
        protocol=PROTOCOL, hashes=hashes, totals=totals, comparisons=changes, pages=details,
        definitions={
            "population":"11页问题导向试验。页内去重后求和，未做跨页实体消歧。",
            "entities":"页内不同的名称与类型组合。names 只计该页不同名称。",
            "relations":"页内不同的有序主体、客体、关键词组合。相同三元组的描述可能不同。",
            "name_matches_rate":"页内名称直接出现次数（每个不同名称至多计一次）之和 / 各页名称数之和。",
            "entity_type_mapped_rate":"按 ALG-18 正式类型及候选别名可映射的实体数 / 实体数。",
            "unique_relation_mapping_rate":"沿用 ALG-18。关键词拆分后唯一命中某个代码或中文名，允许夹带未命中词。",
            "whole_field_code_rate":"仅去首尾空白，关键词整字段严格等于单个正式英文代码的关系占比。",
            "relations_missing_endpoint_rate":"至少一端没有同名实体的关系占比。每条关系至多计一次。",
            "draft":"候选约束的端点类型组合检查。不能据此确定关系语义或方向正确。",
            "zero_denominator":"分母为零记 null，按页差值只比较双方均有分母的页。",
            "responses":"只计已存的响应条目，不能据此推算完整计费、耗时或 token 数。",
            "review":"现有60条盲审仅从 A/B 并集分层抽取。C 组需独立纳入人工评价。"
        }, relation_constraints_status=draft_status, semantic_review="PENDING",
        graph_insert_approved=False, performance_gain_proven=False)
    save_new(OUT, report)
    print("\n组别  实体  关系   名称命中     类型映射    唯一映射    严格代码   缺端点关系")
    for k in ARMS:
        t = totals[k]
        def percent(label):
            n = t[label + "_rate"]
            return f"{n:.2%}" if n is not None else "无分母"
        print(f" {k}   {t['entities']:4d}  {t['relations']:4d}  "
              f"{percent('name_matches'):>9}  {percent('entity_type_mapped'):>9}  "
              f"{percent('unique_relation_mapping'):>9}  {percent('whole_field_code'):>9}    "
              f"{t['relations_missing_endpoint']:3d}")
    print("A 原始 LightRAG，B 加入 NER 候选，C 再加入领域 Schema。比率按页内去重后汇总。")
    print("表中数值仅表示文本命中、格式映射和结构情况。人工语义审核待完成。")
    for field, label in [("name_matches_rate", "原文名称命中"), ("entity_type_mapped_rate", "实体类型映射"),
                         ("unique_relation_mapping_rate", "关系唯一映射"), ("whole_field_code_rate", "关系严格代码")]:
        d = changes["C_minus_B"][field]
        if d["aggregate_delta_pp"] is not None:
            print(f"C 相对 B · {label} {d['aggregate_delta_pp']:+.2f} 个百分点，"
                  f"升/平/降页数 {d['higher']}/{d['equal']}/{d['lower']}")
    print("汇总文件", OUT)
    print("RESULT: ALG19_ABC_COMPARISON_PASS")


def execute(online):
    jobs, host, hashes, context, status = prepare()
    pending = [(i, j) for i, j in enumerate(jobs, 1) if not recover(j, context)]
    print(f"已配对 11 页，236 条 NER 候选。C 组可复用 {11-len(pending)} 页，待抽取 {len(pending)} 页。")
    if not pending:
        compare(jobs, hashes, status)
        return
    check(not OUT.exists(), "汇总文件已经存在但部分单页结果缺失，请先核对已有归档，未重发")
    check(os.access(LR, os.X_OK), f"未找到 LightRAG Python {LR}")
    check(digest(PROJECT / "lightrag/operate.py") == hashes["native_source"],
          "LightRAG 原生抽取源码与 A/B 运行时不同，未发请求")
    if not online:
        print("离线预检结束。加 --run 才会启动 C 组请求。")
        return
    print(f"将把这 {len(pending)} 页的原文、候选和 Schema 逐页发往 api.deepseek.com，"
          f"预计 {len(pending)} 次主要抽取请求，按平台规则计费。")
    if any(j["cfile"].parent.exists() for _, j in pending):
        print("有页面目录未保存完整结果。如果之前中途退出，已发出的请求可能已计费。")
    secret = prompt_secret()
    for i, job in pending:
        print(f"[{i:02d}/11] {job['payload']['file_path']} 正在抽取 C 组…", flush=True)
        t = time.monotonic()
        run_one(job, host, secret, hashes)
        check(recover(job, context), "未读到本页 C 组结果")
        c = job["counts"]["C"]
        print(f"          实体 {c['entities']}，关系 {c['relations']}，"
              f"整字段代码命中 {c['whole_field_code']}，单页进程 {time.monotonic()-t:.1f} 秒")
    del secret
    compare(jobs, hashes, status)


class CommandLine(argparse.ArgumentParser):
    def error(self, message):
        # 参数可能包含用户误粘贴的凭据，不能原样回显。
        self.exit(2, "命令行只接受 --run。请勿附加密钥。若误粘贴凭据，请撤销后换新。\n")


def main():
    parser = CommandLine(description=__doc__, allow_abbrev=False)
    parser.add_argument("--run", action="store_true", help="只为尚无结果的 C 组页面请求付费抽取")
    args = parser.parse_args()
    os.umask(0o077)
    lock_fd = os.open(RES, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop("已有批处理在运行，本次不重复提交")
        execute(args.run)
    finally:
        os.close(lock_fd)


if __name__ == "__main__":
    try:
        main()
    except (Stop, OSError) as exc:
        sys.exit(f"STOP  {exc}")
    except (KeyboardInterrupt, EOFError):
        sys.exit("已中止，已写入的结果保留。服务端可能已受理正在执行的请求。")
    except Exception as exc:
        import traceback
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit(f"STOP  {type(exc).__name__}，{frame.name} 第 {frame.lineno} 行。请保留原文件。")
