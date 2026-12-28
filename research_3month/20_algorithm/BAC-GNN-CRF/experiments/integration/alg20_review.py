#!/usr/bin/env python3
"""ALG-20 v1.0 | 《吉林通志》11 页试验的本地诊断、匿名复核及分层汇总。

Ubuntu-Recovery / Python 3.12 标准库。默认只读本机 ALG-15/17/18/19 文件。
运行 python -B alg20_review.py 生成离线复核页。完成后在复核页导出进度，
运行 python -B alg20_review.py --score <导出的.json> 才会计算人工支持率。
不启动 LightRAG、模型、浏览器服务或 API。不改动源数据、审核表或图谱。
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import sys

RESULTS = Path.home() / 'bac_gnn_crf_research/experiments/integration/results'
OUTPUT = Path('/mnt/d/xiangmu/ALG20_本地复核')
SEED = 'ALG20-JILIN-C-v1'
ARMS = ('A', 'B', 'C')
TYPES = ('ENTITY', 'RELATION')
TITLES = {'ENTITY': '实体', 'RELATION': '关系'}
RATINGS = ['支持', '不支持', '存疑']
NOT_TYPED = {'unmapped_relation', 'unmapped_entity', 'unknown', ''}
FOCUS = '0018_p0288.txt'
STRICT, EXPLICIT, MULTI, FORMAT, CODE, FREE, EMPTY = (
    '严格代码','明确未映射','含多个关键词','代码书写差异','表外代码样式','其他关键词','字段为空')
def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def h(b):
    return hashlib.sha256(b).hexdigest()


def js(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def stable(value):
    return h(js(value).encode())


def read(path, sha=None):
    b = path.read_bytes()
    if sha:
        require(h(b) == sha, f'文件与上次汇总的 SHA256 不同，保留原件 {path.name}')
    return json.loads(b.decode('utf-8-sig'))


def write(path, value):
    """独占新文件，重复运行只复用字节完全一致的文件。"""
    b = (value if isinstance(value, str) else json.dumps(value, ensure_ascii=False,
         sort_keys=True, indent=2, allow_nan=False)).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.read_bytes() == b, f'已有文件内容不同，未覆盖。请用 --out 选择新目录。{path}')
        return
    with path.open('xb') as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    require(h(path.read_bytes()) == h(b), f'回读不一致 {path}')


def pct(n, d):
    return f'{n/d:.2%}' if d else '无分母'


def relative_file(res, rel):
    p = (res / rel).resolve()
    require(p.is_relative_to(res), '源路径不在实验目录内')
    return p


def raw_index(responses):
    """仅识别明确的 LightRAG 行格式。按有向端点定位，不能唯一定位则保留待查。"""
    found = defaultdict(list)
    for n, answer in enumerate(responses, 1):
        for line_no, line in enumerate(answer.splitlines(), 1):
            for sep in ('<|#|>', '<|>'):
                if line.count(sep) != 4:
                    continue
                fields = [s.strip().strip('"').strip() for s in line.strip().strip('()').split(sep)]
                if len(fields) != 5 or fields[0].casefold() not in ('relationship','relation'):
                    continue
                found[(fields[1], fields[2])].append(
                    {'response':n, 'line':line_no, 'keyword':fields[3]})
                break
    return found


def code_kind(kw, codes):
    k = kw.strip()
    if k in codes:
        return STRICT
    if not k:
        return EMPTY
    if k.casefold() == 'unmapped_relation':
        return EXPLICIT
    if len([w for w in re.split(r'[,，;；|、]+', k) if w.strip()]) > 1:
        return MULTI
    if re.sub(r'[\s-]+', '_', k).upper() in codes:
        return FORMAT
    if re.fullmatch('[A-Z][A-Z0-9_]*', k):
        return CODE
    return FREE


def trace(lines, label):
    if len(lines) == 0:
        return '未唯一定位', ''
    if len(lines) != 1:
        return '同向端点有多行', ''
    raw = lines[0]['keyword']
    return ('原始字段一致' if raw == label.strip() else '字段有差异，待查'), raw


def type_map(formal):
    result={}
    for zh, en in formal['formal_entities'].items():
        result[zh.casefold()]=result[en.casefold()]=zh
    for key, val in {'location':'地点', 'place':'地点', 'person':'人物','organization':'组织机构',
                     'event':'历史事件', 'time':'时间','document':'文献与作品',
                     'ethnic group':'族群','official position':'职官'}.items():
        if val in formal['formal_entities']:
            result.setdefault(key,val)
    return result


def parse_native(chunks, sid):
    """与 ALG-17/18/19 共用页内键，保留同一键的不同说明。"""
    items = defaultdict(set)
    for nodes, edges in chunks:
        for records in nodes.values():
            for e in records:
                key = (sid,'ENTITY',e['entity_name'],e['entity_type'],'')
                items[key].add(str(e.get('description') or ''))
        for records in edges.values():
            for e in records:
                key = (sid,'RELATION',e['src_id'],e['keywords'],e['tgt_id'])
                items[key].add(str(e.get('description') or ''))
    return items


def load(res):
    abc = read(res / 'alg19_abc_summary_v1_0.json')
    require(abc['status'] == 'ALG19_ABC_COMPARISON_PASS' and len(abc['pages']) == 11,
            '需要已完成的 11 页 ALG-19 汇总')
    ab = read(res/'alg17_batch_comparison_v1_0.json',abc['hashes']['ab_summary'])
    formal = read(res/'alg15_formal_schema_audit_v1_0.json',abc['hashes']['formal_schema'])
    codes = formal['formal_relations']
    rows_ab = {r['source_id']:r for r in ab['pages']}
    require(len(rows_ab)==11 and len(codes)==35, '页数或正式关系表版本不符')
    texts, files = {}, {}
    population = {a:{} for a in ARMS}
    issues, missing, counts, shifts = [], [], [], []
    raw_pairs, cm = Counter(), Counter()
    types=type_map(formal)
    type_issues=[]
    draft_keys=['unique_relation_mapping','draft_forward_only','draft_both','draft_reverse_only',
                'draft_type_review','endpoint_type_pending']
    draft={a:[abc['totals'][a].get(k) for k in draft_keys] for a in ARMS}
    draft={a:counts for a,counts in draft.items() if all(x is not None for x in counts)}
    for a, stats in draft.items():
        require(stats[0]==sum(stats[1:]),f'方向候选计数不符 {a}')
    for page in abc['pages']:
        sid, file = page['source_id'], page['file_path']
        require(sid not in texts and sid in rows_ab and rows_ab[sid]['file_path']==file,
                f'来源未配对 {file}')
        ab_page = rows_ab[sid]
        ab_path = relative_file(res, Path(ab_page['result_dir']).name + '/comparison.json')
        ab_raw = read(ab_path)
        c_raw = read(relative_file(res, page['c_file']), page['c_sha256'])
        txt = c_raw['text']
        require(ab_raw['text'] == txt and h(txt.encode())==page['source_sha256']
                and c_raw['identity']['source_id']==sid and c_raw['experiment']=='schema_guided'
                and c_raw['status']=='PASS',f'页文本或 C 组标识不一致 {file}')
        texts[sid],files[sid] = txt,file
        index = raw_index(c_raw['llm_responses'])
        pairs = {}
        for arm, chunks in [('A',ab_raw['baseline']),('B',ab_raw['ner_guided']),
                            ('C',c_raw['native_extraction_result'])]:
            items = parse_native(chunks,sid)
            ents = {k for k in items if k[1]=='ENTITY'}
            rels = set(items)-ents
            if arm in ('A','B'):
                old = ab_page['baseline' if arm=='A' else 'guided']
                require(ents=={(sid,'ENTITY',n,k,'') for n,k in old['entities']}
                        and rels=={(sid,'RELATION',s,k,t) for s,t,k in old['relations']},
                        f'原生结果与 A/B 台账不符 {file}')
            names = {k[2] for k in ents}
            pairs[arm] = {(k[2],k[4]) for k in rels}
            m = page['arms'][arm]
            unmatched=[k for k in sorted(ents) if k[3].strip().casefold() not in types]
            if 'entity_type_mapped' in m:
                require(len(ents)-len(unmatched)==m['entity_type_mapped'], f'实体映射计数不符 {file}')
            for k in unmatched:
                type_issues.append(dict(arm=arm,file=file,name=k[2],label=k[3],in_page=k[2] in txt))
            population[arm].update(items)
            nstrict, nmissing = 0,0
            for key in sorted(rels):
                _,_,s,k,t = key
                bad = [n for n in dict.fromkeys((s,t)) if n not in names]
                if bad:
                    nmissing += 1
                    missing.append(dict(arm=arm, file=file, source=s, target=t, label=k,
                                        missing_names=bad, in_page=[n in txt for n in bad],
                                        description=sorted(items[key])))
                cat=code_kind(k,codes)
                nstrict += int(cat==STRICT)
                if arm=='C' and cat!=STRICT:
                    lines=index.get((s,t),[])
                    clue, raw = trace(lines,k)
                    cm[cat]+=1
                    raw_pairs[clue]+=1
                    issues.append(dict(file=file,source=s,target=t,keyword=k,category=cat,
                                       description=sorted(items[key]),trace=clue,raw_keyword=raw,
                                       detected_lines=lines))
            actual = (len(ents),len(rels),nstrict,nmissing)
            require(actual==tuple(m[x] for x in ('entities','relations','whole_field_code',
                    'relations_missing_endpoint')),f'统计单位不符 {arm} {file}')
            if arm=='C':
                counts.append(dict(file=file,relations=len(rels),strict=nstrict,
                                   miss=len(rels)-nstrict))
        for name,a,b in [('B→C','B','C'),('A→B','A','B'),('A→C','A','C')]:
            lost = sorted(pairs[a]-pairs[b])
            new = sorted(pairs[b]-pairs[a])
            shifts.append(dict(file=file,comparison=name,shared=len(pairs[a]&pairs[b]),
                left_only=lost,right_only=new,reversal_candidates=[list(x) for x in new if x[::-1] in lost]))
    for arm in ARMS:
        mm=abc['totals'][arm]
        require(len(population[arm])==mm['entities']+mm['relations'] and
                sum(x['arm']==arm for x in missing)==mm['relations_missing_endpoint'],
                f'总数核对不一致 {arm}')
    require(len(issues)==abc['totals']['C']['relations']-abc['totals']['C']['whole_field_code'],
            '严格代码统计不一致')
    diagnostic=dict(task='ALG20', input_sha256=h((res/'alg19_abc_summary_v1_0.json').read_bytes()),
        strict_by_page=counts, label_classes=dict(cm), raw_trace_counts=dict(raw_pairs),
        type_issues=type_issues,draft_fields=draft_keys,draft_totals=draft,
        non_strict=issues, missing_endpoint_relations=missing, pair_diffs=shifts,
        notes=['整字段去首尾空白后与正式英文标识严格比较。未映射标志单独记录。',
               '原始响应仅按已知格式与同向端点定位，字段差异需核对。未定位或多行不能确定原因。',
               '有向端点对按页去重，忽略关键词，仅用于判断端点组合变化。',
               '原文为本批输入的页文本，仍需按研究要求核对影印页。'],
        manual_approval=False,formal_graph_modified=False)
    return diagnostic, population, texts, files, formal


def review_plan(res, pop, texts, files, formal, summary_hash):
    """保留旧六层的入样对象。新 C 层独立选取，完全同键仅呈现一次。"""
    picked=read(res/'alg19_manual_review_selection_v1_0.json')['selected_ids']
    keylist=read(res/'alg18_blind_review_key_v1_0.json')
    keymap={x['review_id']:x for x in keylist}
    require(len(set(picked))==len(picked)==60, '抽样索引与原 60 条不一致')
    union=set(pop['A'])|set(pop['B'])
    def layer(k):
        return k[1]+'/' + ''.join(a for a in 'AB' if k in pop[a])
    sizes=Counter(layer(k) for k in union)
    prev=defaultdict(list)
    old_ids={}
    with (res/'alg19_manual_review_pilot60_v1_0.csv').open('r',encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            rid=row['review_id']
            meta=keymap[rid]
            k=(meta['source_id'],row['review_kind'],row['entity_or_subject'],
               row['type_or_relation'],row['object'])
            require(k in union and rid in picked and k not in old_ids
                    and files[k[0]]==row['source_file'],f'原样本标识与台账不符 {rid}')
            require(set(meta['arms'])=={v for a,v in [('A','baseline'),('B','guided')] if k in pop[a]},
                    f'原盲审分组不符 {rid}')
            old_ids[k]=rid
            prev[layer(k)].append(k)
            if any((row.get(x) or '').strip() for x in ('人工结论','原文证据','建议规范类型','建议标准关系','错误类别','审核备注')):
                raise ValueError('原试审表已有人工填写痕迹，明细诊断已生成。为保护原意见，本轮不另建重复任务，请先衔接已有评审。')
    require(set(picked)==set(old_ids.values()) and len(prev)==len(sizes)==6 and
            all(len(v)==10 for v in prev.values()),'既有 60 条复核清单与分层不符')
    strata=[]
    for name in sorted(sizes):
        typ, arms = name.split('/')
        strata.append((name,typ,arms,sizes[name],prev[name]))
    codes = formal['formal_relations']
    pools=defaultdict(list)
    for k in pop['C']:
        if k[1]=='ENTITY':
            s='entity'
        elif k[3].strip() in codes:
            s='code'
        elif files[k[0]]==FOCUS:
            s='noncode_p0288'
        else:
            s='noncode_other'
        pools[s].append(k)
    for s, n in [('entity',15),('code',10),('noncode_p0288',3),('noncode_other',2)]:
        pool=pools[s]
        if pool:
            chosen=sorted(pool,key=lambda k:stable([SEED,s,k]))[:n]
            strata.append(('C/'+s, 'ENTITY' if s=='entity' else 'RELATION','C',len(pool),chosen))
    cases = sorted({k for _,_,_,_,ks in strata for k in ks}, key=lambda k:stable([SEED,'mix',k]))
    ids={k:'J'+stable([SEED,'id',k])[:9].upper() for k in cases}
    require(len(set(ids.values()))==len(ids),'复核 ID 不唯一')
    labels = type_map(formal)
    labels.update({'location':'地点','event':'历史事件','time':'时间','ethnic group':'族群',
                   'official position':'职官','creature':'生物','other':'其他',
                   'content':'内容','concept':'概念'})
    headings={code.casefold():r['name'] for code,r in codes.items()}
    items=[]
    for k in cases:
        sid,typ,s,kw,t=k
        term=kw.strip().casefold()
        label=(labels if typ=='ENTITY' else headings).get(term,kw)
        hint=''
        if term in NOT_TYPED:
            label='未指明类型' if typ=='ENTITY' else '未指明关系'
            if typ=='RELATION':
                claims=sorted({v for a in ARMS if k in pop[a] for v in pop[a][k] if v.strip()})
                hint=' ／ '.join(claims)
        items.append(dict(id=ids[k],kind=TITLES[typ],page=files[sid],source=s,target=t,
                          label=label,hint=hint))
    # HTML 文本框将 Windows 换行变成 LF，复核界面与手工证据使用同一口径。
    book=dict(items=items,pages={files[sid]:texts[sid].replace('\r\n','\n').replace('\r','\n')
                               for sid in texts})
    book['batch']=stable([SEED,summary_hash,book])[:20]
    secret=dict(batch=book['batch'],seed=SEED,
        strata=[dict(name=name,kind=typ,arms=arms,N=N,n=len(lst),
                     ids=[ids[k] for k in lst]) for name,typ,arms,N,lst in strata],
        links={ids[k]:dict(tuple=list(k),old_id=old_ids.get(k)) for k in cases},
        unit='同一页、实体名称及类型相同，或同一页、主体和客体及原始关键词均相同，复用一次判断。',
        assumptions='按各层 N/n 加权。仅估计本批预测条目得到原文支持的比例，存疑单列。')
    return book, secret


def valid(entry,text):
    if not isinstance(entry,dict) or entry.get('rating') not in RATINGS:
        return False
    ev, note=entry.get('evidence',''),entry.get('note','')
    return (isinstance(ev,str) and isinstance(note,str) and (not ev or ev in text)
            and (bool(ev.strip()) if entry['rating']=='支持' else bool(note.strip())))


def score(book,secret,result_file,out):
    review=read(result_file)
    require(review.get('batch')==book['batch'],'导出记录与本批试审不匹配')
    answers=review['answers']
    require(isinstance(answers,dict) and set(answers)<=set(secret['links']), '复核记录含未知编号')
    done=[item for item in book['items'] if valid(answers.get(item['id']),book['pages'][item['page']])]
    print(f"有效评审 {len(done)}/{len(book['items'])}")
    require(len(done)==len(book['items']), '仍有未判定或证据无效的条目。请在复核页导入进度后继续，暂不计算总体比率')
    scores={}
    for a in ARMS:
        scores[a]={}
        for kind in TYPES:
            layers=[s for s in secret['strata'] if s['kind']==kind and a in s['arms']]
            N=sum(s['N'] for s in layers)
            weighted=Counter()
            for layer in layers:
                for rid in layer['ids']:
                    weighted[answers[rid]['rating']]+=layer['N']/layer['n']
            rates={r:min(1.0,weighted[r]/N) for r in RATINGS}
            require(abs(sum(rates.values())-1)<1e-8,'权重异常')
            scores[a][kind]=dict(population=N,sample_slots=sum(s['n'] for s in layers),rates=rates)
            print(a,TITLES[kind],'  '.join(f'{r} {rates[r]:.2%}' for r in RATINGS))
    dest=out/('人工评价_'+stable(review)[:12]+'.json')
    write(dest,dict(batch=book['batch'],method=secret['assumptions'],weighted=scores,
                    note='判断单位为本批预测项。未独立标注全部原文，不据此计算召回率或 F1。',
                    answers_sha256=stable(review)))
    print('已保存',dest)
    print('RESULT: ALG20_REVIEW_SCORED')

HEAD = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>吉林通志 · 本地复核</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#182d30;font:15px/1.6 "Microsoft YaHei",system-ui,sans-serif;background:#f4f6f4}
main{width:min(1350px,95%);margin:0 auto 24px}h1{font:700 24px/1.4 "Noto Serif CJK SC","SimSun",serif;margin:0}
h2{font-size:17px;margin:0 0 9px}h3{font-size:16px;margin:12px 0 6px}
p{margin:6px 0}small,.muted{font-size:13px;color:#4e6567}.top,.row,nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.top{justify-content:space-between;padding:18px 0 12px}.grow{flex:1}.box{border:1px solid #d6e1df;border-radius:12px;background:#fff;padding:18px;min-width:0}
button,select,input,textarea{font:inherit;color:inherit;border:1px solid #b5c8c5;background:white;border-radius:7px;padding:7px 12px;max-width:100%}
textarea{display:block;min-height:64px;width:100%;resize:vertical;margin:4px 0 8px;padding:7px 10px}
select{background:#fff}button,select{cursor:pointer}button:hover{background:#e3f0ec}button:disabled{opacity:.4;cursor:default}
button:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid #77b9a8}
button.primary,button.active{background:#115d53;border-color:#115d53;color:#fff}
button[data-v="不支持"].active{background:#983e2f;border-color:#983e2f}button[data-v="存疑"].active{background:#7e5919;border-color:#7e5919}
progress{width:155px;height:12px;accent-color:#146454}nav{margin:6px 0 14px}
.cols{display:grid;grid-template-columns:minmax(0,1.47fr) minmax(345px,1fr);gap:16px}
#page{font:18px/1.97 "Noto Serif CJK SC","Songti SC","SimSun",serif;white-space:pre-wrap;overflow-wrap:anywhere;max-height:64vh;overflow:auto;padding:4px 8px 12px 0}
label{font-weight:600}mark,.subj{color:#6d4207;background:#fff0bc;border-radius:3px}mark.obj,.obj{color:#15548b;background:#d9ecfc}
.subj,.obj{display:inline-block;padding:1px 6px;overflow-wrap:anywhere}
#claim{font-size:18px;font-weight:600;line-height:1.9;margin:10px 0 12px;overflow-wrap:anywhere}
#noteClaim{overflow-wrap:anywhere}.choice{margin:6px 0 14px}.choice button{flex:1}
#status,#action{color:#185f53;font-size:13px;min-height:23px}
#status.warn,#action.warn{color:#9b4426}.thin{border-top:1px solid #e2e8e6;margin:14px 0 10px;padding-top:12px}
details{margin-top:14px}summary{cursor:pointer;color:#19594f;font-weight:600}
table{border-collapse:collapse;width:100%;font-size:14px}th{color:#355556;background:#ebf3f1;text-align:left}
td,th{padding:8px 10px;border-bottom:1px solid #dfe7e5;vertical-align:top;overflow-wrap:anywhere}
tbody tr:hover{background:#f9f9ee}.pane{overflow:auto}td{max-width:300px}
.pane table{min-width:670px}.hint{color:#8b4822}.metrics{display:flex;gap:20px;flex-wrap:wrap}
@media(max-width:850px){.cols{grid-template-columns:1fr}.box{padding:13px}#page{max-height:43vh;font-size:16px}
h1{font-size:20px}.top{padding-top:12px}button,select{font-size:14px}nav{gap:6px}progress{width:120px}}
</style><body><main>'''

REVIEW = '''<header class="top"><h1>《吉林通志》原文复核</h1>
<div class="row"><button id="load">导入进度</button><input type="file" accept=".json" hidden id="file">
<button class="primary" id="export">导出进度</button></div></header>
<nav><button id="prev">上一条</button><select id="jump" aria-label="跳到记录"></select><button id="next">下一条</button>
<button id="todo">下个未完成</button><span class="grow"></span><span id="count"></span><progress id="bar"></progress></nav>
<div class="cols"><section class="box">
<div class="row"><h2 id="fileName"></h2><span class="grow"></span><button id="capture">选取原文作证据</button></div>
<p class="muted" id="matches"></p><div id="page"></div></section>
<section class="box"><div class="muted" id="unit"></div><div id="claim"></div><p id="noteClaim" class="muted"></p>
<p class="thin" id="question"></p><div class="row choice"><button data-v="支持">支持</button><button data-v="不支持">不支持</button><button data-v="存疑">存疑</button></div>
<label for="evidence">原文证据</label><textarea id="evidence" rows="2" placeholder="判为支持时，请摘录本页连续原文。"></textarea>
<label for="note">判断依据与修订意见</label><textarea id="note" rows="2" placeholder="不支持或存疑时，请简要说明原因。"></textarea>
<div id="action" role="status"></div>
<div class="row"><button id="go" class="primary grow">记录并继续</button><button id="reset">清空本条</button></div>
<div class="thin muted" id="status" role="status"></div></section></div>
<details class="box"><summary>复核口径与保存方法</summary>
<p>逐条按页文本判断。实体需同时核对指代、名称边界和类型。关系需核对主体、客体、语义及有向关系的方向。不得把同页共现、模型解释或文字高亮当作事实依据。</p>
<p>原文明确支持选“支持”，并摘录原文。出现错指、错类、方向错误或无据增补选“不支持”。异体字、OCR、缺上下页等造成证据不足时选“存疑”。无法从标签判断时，请区分未归类与事实错误。</p>
<p>部分英文类型和正式关系标识以中文释名显示，组别未显示。页文来自本次实验输入，影印本核查仍须另行记录。这里的判断不直接批准修改知识图谱。</p>
<p>选中左侧文字后点“选取原文作证据”。高亮只标注名称原样出现的位置。换浏览器或关闭前，请导出进度并保存文件。导出文件可在本页重新导入。</p>
</details>
</main><script id="data" type="application/json">@@JSON@@</script>
<script>
"use strict";
const $=id=>document.getElementById(id), data=JSON.parse($("data").textContent), rows=data.items, n=rows.length;
const key="JilinReview-"+data.batch, allowed=["支持","不支持","存疑"];
const ids=new Set(rows.map(x=>x.id));
let answers={}, index=0, dirty=false, cached=true;
const current=()=>rows[index], words=x=>data.pages[x.page], value=x=>answers[x.id]||{rating:"",evidence:"",note:""};
function status(s,w=false){$("status").textContent=s;$("status").classList.toggle("warn",w)}
function error(s,w=true){$("action").textContent=s;$("action").classList.toggle("warn",w)}
function unpack(o){
 if (!o||o.batch!==data.batch||!o.answers||typeof o.answers!=="object"||Array.isArray(o.answers)) throw Error("复核批次不匹配");
 const result={};
 for(const [id,a] of Object.entries(o.answers)){
  if(!ids.has(id)||!a||!["",...allowed].includes(a.rating)||typeof a.evidence!=="string"||typeof a.note!=="string") throw Error("进度格式无效");
  result[id]={rating:a.rating,evidence:a.evidence,note:a.note}
 }
 return result
}
function pack(){return {batch:data.batch,answers:answers,position:index}}
try{let o=JSON.parse(localStorage.getItem(key)||"null");if(o){answers=unpack(o);if(Number.isInteger(o.position)&&o.position>=0&&o.position<n)index=o.position}}
catch(e){cached=false}
function store(){
 if(cached)try{localStorage.setItem(key,JSON.stringify(pack()))}catch(e){cached=false}
 status(cached?"草稿保存在当前浏览器。关闭前请导出进度。":"浏览器本地存储不可用，请及时导出进度。",!cached)
}
function reason(x){
 const a=value(x);
 if(!allowed.includes(a.rating))return "请选择判断。";
 if(a.evidence&&!words(x).includes(a.evidence))return "摘录与本页原文不一致，请重新选取连续原文。";
 if(a.rating==="支持"&&!a.evidence.trim())return "请选取或粘贴能支持判断的原文。";
 if(a.rating!=="支持"&&!a.note.trim())return "请填写简短理由。";
 return ""
}
function update(){
 let done=0;
 rows.forEach((x,i)=>{let ok=!reason(x);if(ok)done++;$("jump").options[i].text=(ok?"✓ ":"")+String(i+1).padStart(2,"0")+" · "+x.kind+" "+x.page.replace(/.*_p|[.]txt/g,"")});
 $("count").textContent="已完成 "+done+" / "+n;$("bar").max=n;$("bar").value=done;$("todo").disabled=done===n;
 const a=value(current());
 document.querySelectorAll("[data-v]").forEach(b=>{let on=a.rating===b.dataset.v;b.classList.toggle("active",on);b.setAttribute("aria-pressed",String(on))});
 const why=reason(current());error(why||(done===n?"全部完成，请导出进度。":"本条已完成。"),!!why&&!!a.rating)
}
function record(field,v){
 answers[current().id]={...value(current()),[field]:v};dirty=true;update();store()
}
function highlight(x){
 let t=words(x), ranges=[], wanted=[...new Set([x.source,x.target].filter(Boolean))];
 let desc=wanted.map((s,k)=>{
   let i=0,c=0;
   while((i=t.indexOf(s,i))>=0){ranges.push([i,i+s.length,k]);i+=s.length;c++}
   return s+" "+c+" 处"
 });
 $("matches").textContent="页内原样匹配  "+desc.join("　·　");
 const box=$("page");box.replaceChildren();let pos=0;
 for(const [a,b,k] of ranges.sort((x,y)=>x[0]-y[0]||y[1]-x[1])){
  if(a<pos)continue;
  const m=document.createElement("mark");m.className=k?"obj":"";m.textContent=t.slice(a,b);
  box.append(document.createTextNode(t.slice(pos,a)),m);pos=b
 }
 box.append(document.createTextNode(t.slice(pos)));box.scrollTop=0
}
function show(i){
 index=i;$("jump").selectedIndex=i;
 let x=current(),a=value(x);
 $("fileName").textContent=x.page+" · 页文本";$("unit").textContent=x.kind+"复核　"+x.id;
 const span=(s,cls)=>{let t=document.createElement("span");t.className=cls;t.textContent=s;return t};
 let c=$("claim");c.replaceChildren(span(x.source,"subj"));
 if(x.kind==="关系"){c.append("  →  "+x.label+"  →  ",span(x.target,"obj"))}else{c.append("　"+x.label)}
 $("noteClaim").textContent=x.hint?"待核说明（不作证据）　"+x.hint:"";
 $("question").textContent=x.kind==="实体"?"本页能否同时支持实体的指代、边界和类型？":"本页能否支持两端之间的关系及适用的方向？";
 $("evidence").value=a.evidence;$("note").value=a.note;
 $("prev").disabled=i===0;$("next").disabled=i===n-1;
 highlight(x);update();store()
}
function nextTodo(){for(let t=1;t<=n;t++){let j=(index+t)%n;if(reason(rows[j])){show(j);return}}error("全部完成，请导出进度。",false)}
for(let i=0;i<n;i++)$("jump").add(new Option("",String(i)));
$("jump").onchange=e=>show(+e.target.value);
$("prev").onclick=()=>show(index-1);$("next").onclick=()=>show(index+1);
$("todo").onclick=nextTodo;
$("go").onclick=()=>{let msg=reason(current());if(msg)error(msg);else nextTodo()};
document.querySelectorAll("[data-v]").forEach(b=>b.onclick=()=>record("rating",b.dataset.v));
for(let id of ["evidence","note"])$(id).oninput=e=>record(id,e.target.value);
$("capture").onmousedown=e=>e.preventDefault();
$("capture").onclick=()=>{
 const s=window.getSelection(),v=s?s.toString():"";
 if(!s||!v.trim()||!$("page").contains(s.anchorNode)||!$("page").contains(s.focusNode)||!words(current()).includes(v)){error("请先在页文本中选中一段连续原文。");return}
 $("evidence").value=v;record("evidence",v)
};
$("reset").onclick=()=>{if(confirm("清除当前一条的判断与摘录？")){delete answers[current().id];dirty=true;show(index)}};
$("load").onclick=()=>$("file").click();
$("file").onchange=async e=>{
 let f=e.target.files[0];if(!f)return;
 try{let o=JSON.parse(await f.text()), restored=unpack(o);
 if(Object.keys(answers).length&&!confirm("导入后会替换当前浏览器的草稿。请确认已先导出需要保留的进度。"))return;
 answers=restored;dirty=false;let next=rows.findIndex(x=>reason(x));show(next>=0?next:0);status("进度已导入。")}
 catch(err){status("无法导入。请选择本批导出的 JSON 进度文件。",true)}finally{e.target.value=""}
};
$("export").onclick=()=>{
 const a=document.createElement('a'), url=URL.createObjectURL(new Blob([JSON.stringify(pack(),null,2)],{type:"application/json"}));
 a.href=url;a.download="alg20_review_"+data.batch.slice(0,8)+"_"+Date.now()+".json";
 document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),15000);dirty=false;
 status("已发起导出，请确认文件已在下载目录保存。")
};
window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue=""}});
show(index)
</script></body></html>'''


def render_review(book):
    data = js(book).replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    return HEAD+REVIEW.replace('@@JSON@@',data)


def table(labels, rows):
    def cells(seq, typ):
        return '<tr>'+''.join('<'+typ+'>'+escape(str(i))+'</'+typ+'>' for i in seq)+'</tr>'
    return ('<div class="pane"><table><thead>'+cells(labels,'th')+'</thead><tbody>'
            +''.join(cells(r,'td') for r in rows)+'</tbody></table></div>')


def render_diag(d):
    counts=d['strict_by_page']
    misses=d['non_strict']
    total=sum(x['relations'] for x in counts)
    pieces=[HEAD.replace('本地复核','诊断明细'),'<header class="top"><h1>《吉林通志》关系抽取诊断</h1>'
        '<span class="muted">研究员用 · 含组别信息，请与复核页分开</span></header>',
        '<section class="box"><h2>关系代码逐页核查</h2>',
        f'<p>C 组 {total-len(misses)} / {total} 条关系整字段命中正式代码。下表按未命中数排序，所有页面均进入汇总。</p>',
        table(['页面','关系数','严格命中','未严格命中','命中率'],
            [[r['file'],r['relations'],r['strict'],r['miss'],pct(r['strict'],r['relations'])]
             for r in sorted(counts,key=lambda r:(-r['miss'],r['file']))]),'</section>',
        '<details class="box" open><summary>C 组未严格命中明细</summary>',
        '<p>“明确未映射”表示解析后字段为 UNMAPPED_RELATION。其他分类仅描述字段形态。请同时核对原文、关系语义和解析结果。</p>',
        table(['页面','主体','客体','解析后关键词','分类','原始响应定位','原始字段','模型说明（仅供排查）'],
              [[x['file'],x['source'],x['target'],x['keyword'],x['category'],x['trace'],
                x['raw_keyword'] or '—',' ／ '.join(x['description'])] for x in misses]),'</details>',
        '<details class="box" open><summary>缺少同名实体的关系</summary>'
        '<p>按页内实体名称集合核对。缺端点指抽取结果中的结构问题，原文可能仍有该名称。</p>',
        table(['组别','页面','主体','关键词','客体','缺少名称','缺少名称在页文本中'],
            [[x['arm'],x['file'],x['source'],x['label'],x['target'],'、'.join(x['missing_names']),
              '、'.join('是' if z else '否' for z in x['in_page'])] for x in d['missing_endpoint_relations']]),
        '</details><details class="box" open><summary>领域类型与方向</summary>',
        '<p>沿用 ALG-19 的候选映射。方向按草案的端点类型对判断，仍需依据正式定义和原文复核。表中后五列合计为唯一映射数。</p>',
        table(['组别','唯一映射','仅正向相容','双向相容','仅反向相容','两向均不相容','端点类型待定'],
            [[a]+values for a,values in d['draft_totals'].items()]),
        '<p>以下为实体类型未映射明细。名称出现在原文中也可能存在断句或类型问题。</p>',
        table(['组别','页面','名称','原始类型','原样出现'],
            [[x['arm'],x['file'],x['name'],x['label'],'是' if x['in_page'] else '否'] for x in d['type_issues']]),
        '</details><details class="box"><summary>分离端点组合变化与关键词变化</summary>',
        '<p>每页仅比较两个端点的名称和次序，忽略关系标签。共有端点对仍可能对应不同语义，反向候选也需要核对。</p>',
        table(['比较','页面','共有端点对','仅前组','仅后组','疑似反向'],
            [[x['comparison'],x['file'],x['shared'],len(x['left_only']),len(x['right_only']),
              len(x['reversal_candidates'])] for x in d['pair_diffs']]),'</details>',
        '<p class="muted">A 为原始 LightRAG，B 增加 NER 候选，C 再加入正式领域 Schema 提示。'
        '未按名称自动补端点，未改写标签或原始数据。</p></main></body></html>']
    return ''.join(pieces)


def show_diagnostics(d):
    print('C 组逐页诊断（全部页面计入）')
    affected=[x for x in d['strict_by_page'] if x['miss']]
    for x in sorted(affected,key=lambda r:-r['miss']):
        miss=[r for r in d['non_strict'] if r['file']==x['file']]
        n_by_class=dict(Counter(r['category'] for r in miss))
        print(f"  {x['file']}  严格命中 {x['strict']}/{x['relations']}  未严格命中 {x['miss']}  {n_by_class}")
    print('非严格项与原始响应的比对',d['raw_trace_counts'])
    print('缺端点关系所在页',[(r['arm'],r['file']) for r in d['missing_endpoint_relations']])
    ends=d['missing_endpoint_relations']
    if len(ends)==3 and len({x['arm'] for x in ends})==3:
        print('三组缺端点关系是否同页且同向端点相同',len({(x['file'],x['source'],x['target']) for x in ends})==1)
    print('C 组实体类型未映射的页面和类型',[(r['file'],r['label']) for r in d['type_issues'] if r['arm']=='C'])
    if 'C' in d['draft_totals']:
        u,fw,bi,rev,other,unknown=d['draft_totals']['C']
        print(f'C 组唯一映射 {u} 条，草案类型对仅正向 {fw}，双向 {bi}，仅反向 {rev}，两向均不符 {other}，类型待定 {unknown}')
    print('有向端点对（按页去重，忽略关系关键词）')
    for comp in ['A→B','B→C','A→C']:
        changes=[x for x in d['pair_diffs'] if x['comparison']==comp]
        a=sum(x['shared'] for x in changes)
        b=sum(len(x['left_only']) for x in changes)
        c=sum(len(x['right_only']) for x in changes)
        print(f'  {comp} 共有 {a}，仅前组 {b}，仅后组 {c}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,default=RESULTS,help='本机既有 results 目录')
    parser.add_argument('--out',type=Path,default=OUTPUT,help='本地独立输出目录')
    parser.add_argument('--score',type=Path,help='复核完成后导出的进度 JSON 路径')
    args=parser.parse_args()
    os.umask(0o077)
    res=args.results.expanduser().resolve()
    out=args.out.expanduser().resolve()
    require(not out.is_relative_to(res),'输出请使用实验 results 目录之外的独立目录')
    d,pop,texts,files,formal=load(res)
    admin=out/'分析用'
    if not args.score:
        show_diagnostics(d)
        write(admin/'alg20_diagnostics.json',d)
        write(admin/'诊断明细.html',render_diag(d))
        print('诊断明细',admin/'诊断明细.html')
    book,secret=review_plan(res,pop,texts,files,formal,d['input_sha256'])
    if args.score:
        require(read(admin/'分层索引.json')==secret,'进度与原先取样版本不同，未计算支持率')
        score(book,secret,args.score,admin)
        return
    n_c=sum(x['n'] for x in secret['strata'] if x['arms']=='C')
    n=len(book['items'])
    write(admin/'分层索引.json',secret)
    write(out/'原文复核.html',render_review(book))
    print(f'原有 A/B 抽样 60 条，新增 C 组抽样 {n_c} 条，跨样本同键合并后需复核 {n} 条。')
    print('复核入口',out/'原文复核.html')
    print('仅分发复核入口。分析用目录包含组别信息。人工审核尚未完成。')
    print('RESULT: ALG20_REVIEW_READY')


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,KeyError,TypeError,IndexError,csv.Error) as exc:
        sys.exit(f'STOP  {type(exc).__name__}  {exc}')
