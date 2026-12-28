"""ALG-14 原始LightRAG与NER辅助抽取对照实验。"""

import os
import sys
import json
import asyncio
import inspect
import hashlib
import runpy
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent

project = Path("/mnt/d/xiangmu/LightRAG-main")

os.chdir(project)
sys.path.insert(0, str(project))

load_dotenv(project / ".env", override=False)

from lightrag.operate import extract_entities

payload = json.loads(
    Path(sys.argv[1]).read_text(encoding="utf-8")
)

bridge = runpy.run_path(
    str(ROOT / "ner_lightrag_bridge_v1_0.py")
)

text = payload["source_text"]

assert payload["source_kind"] == "jilin_tongzhi_pilot_page"
assert payload["approved_for_graph_insert"] is False

assert hashlib.sha256(
    text.encode("utf-8")
).hexdigest() == payload["source_sha256"]

for candidate in payload["candidates"]:
    assert 0 <= candidate["start"] < candidate["end"] <= len(text)
    assert text[candidate["start"]:candidate["end"]] == candidate["entity_name"]

binding = os.getenv("LLM_BINDING", "").lower()
host = os.getenv("LLM_BINDING_HOST", "")
model = os.getenv("LLM_MODEL", "")

key = (
    os.getenv("LLM_BINDING_API_KEY")
    or os.getenv("OPENAI_API_KEY")
    or ""
)

if payload.get("validation") != "BATCH_NER_PASS":
    raise SystemExit("候选接口未通过验收")

sig = inspect.signature(extract_entities)

required = {
    name for name, param in sig.parameters.items()
    if param.default is inspect.Parameter.empty
    and param.kind not in (
        inspect.Parameter.VAR_POSITIONAL,
        inspect.Parameter.VAR_KEYWORD
    )
}

if not required <= {"chunks", "global_config"}:
    raise SystemExit(
        f"本机抽取接口需要适配：{sig}"
    )

if binding not in ("openai", "ollama"):
    raise SystemExit(
        "现有LLM配置未明确为支持的OpenAI兼容或Ollama接口"
    )

if not host or not model:
    raise SystemExit(
        "已有LLM配置缺少模型或服务地址，不新建配置"
    )

if binding == "openai" and not key:
    raise SystemExit(
        "已有OpenAI兼容配置缺少API密钥，不执行请求"
    )

print("LightRAG实际源码:", inspect.getfile(extract_entities))
print("模型:", model)
print("绑定方式:", binding)
print("API密钥不会输出")

from urllib.parse import urlparse

assert binding == "openai"
assert urlparse(host).scheme == "https"
assert urlparse(host).hostname == "api.deepseek.com"
assert model == "deepseek-chat"

schema_file = ROOT / "results/alg15_formal_schema_audit_v1_0.json"

formal_schema = json.loads(
    schema_file.read_text(encoding="utf-8")
)

schema_entities = formal_schema["formal_entities"]
schema_relations = formal_schema["formal_relations"]

schema_prompt = (
    "\n\n---正式领域Schema约束---\n"
    "本实验使用以下领域实体类型和关系定义，"
    "通用实体类型列表不作为本实验最终类型标准。\n"
    "NER候选仅作为辅助线索，不是人工真值。\n"
    "允许补充NER漏识别的实体。\n"
    "实体类型优先使用以下正式英文标识。\n"
    "无法可靠映射的实体标记UNMAPPED_ENTITY。\n"
    "每条关系的keywords优先使用一个正式关系代码。\n"
    "关系必须同时满足原文证据、语义定义和方向约束。\n"
    "不得为了满足Schema强行改变原意或构造关系。\n"
    "无法可靠归类的关系保留原始语义描述，"
    "keywords标记UNMAPPED_RELATION。\n"
    "不要改变LightRAG原有输出结构及分隔符。\n"
    "关系方向以原文和Schema共同决定。\n"
    "实体优先保留原文名称，不补充原文未支持的事实。\n"
)

schema_prompt += "\n正式实体类型：\n"

for zh, en in schema_entities.items():
    schema_prompt += f"{en}: {zh}\n"

schema_prompt += "\n正式关系类型：\n"

for code, rule in schema_relations.items():
    schema_prompt += (
        f"{code} | {rule['name']} | "
        f"{rule['direction']} | "
        f"{rule['definition']}\n"
    )

identity = {
    "schema_sha256": hashlib.sha256(
        schema_file.read_bytes()
    ).hexdigest(),
    "protocol": "NER_SCHEMA_GUIDED_V1",
    "source_id": payload["source_id"],
    "file_path": payload["file_path"],
    "source_kind": payload["source_kind"],
    "source_sha256": payload["source_sha256"],
    "candidate_payload": payload["candidates"],
    "binding": binding,
    "model": model,
    "host_sha256": hashlib.sha256(
        host.encode()
    ).hexdigest(),
    "runner_sha256": hashlib.sha256(
        Path(__file__).read_bytes()
    ).hexdigest(),
    "native_source_sha256": hashlib.sha256(
        Path(inspect.getfile(extract_entities)).read_bytes()
    ).hexdigest()
}

run_id = hashlib.sha256(
    json.dumps(
        identity, sort_keys=True, ensure_ascii=False
    ).encode()
).hexdigest()[:16]

output_dir = ROOT / "results" / f"alg19_{run_id}"

output_dir.mkdir(parents=True, exist_ok=True)


def serializable(value):
    if isinstance(value, dict):
        return {
            str(k): serializable(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple, set)):
        return [serializable(x) for x in value]

    if value is None or isinstance(
        value, (str, int, float, bool)
    ):
        return value

    return str(value)


async def real_llm(prompt, system_prompt, history):
    messages = []

    if system_prompt:
        messages.append({
            "role": "system",
            "content": system_prompt
        })

    messages.extend(history or [])

    messages.append({
        "role": "user",
        "content": prompt
    })

    if binding == "openai":

        from openai import AsyncOpenAI

        async with AsyncOpenAI(
            api_key=key,
            base_url=host,
            timeout=120,
            max_retries=0
        ) as client:

            response = await client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0,
                max_tokens=4096
            )

            if response.choices[0].finish_reason != "stop":
                raise RuntimeError("模型输出未正常结束，停止保存")
            return response.choices[0].message.content

    from ollama import AsyncClient

    client = AsyncClient(host=host)

    response = await client.chat(
        model=model,
        messages=messages,
        options={
            "temperature": 0,
            "num_predict": 2048
        }
    )

    return response.message.content


async def run_arm(name, guided):

    path = output_dir / f"{name}.json"

    if path.exists():
        saved = json.loads(
            path.read_text(encoding="utf-8")
        )

        assert saved["identity"] == identity
        assert saved["status"] == "PASS"

        print("复用已完成实验:", name)

        return saved

    responses = []

    async def callback(
        prompt,
        system_prompt=None,
        history_messages=None,
        **kwargs
    ):

        system_prompt = system_prompt or ""

        if guided:

            if text not in prompt:
                raise ValueError(
                    "实际抽取提示词未包含对应源文本"
                )

            system_prompt = bridge[
                "augment_extraction_prompt"
            ](
                system_prompt, text, payload
            )

            system_prompt += schema_prompt

        try:
            answer = await real_llm(
                prompt,
                system_prompt,
                history_messages
            )
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            code = getattr(exc, "code", None)
            message = str(exc)

            if key:
                message = message.replace(
                    key, "[REDACTED]"
                )

            detail = (
                f"原始API异常: {type(exc).__name__}; "
                f"HTTP状态码: {status}; "
                f"错误代码: {code}; "
                f"错误信息: {message[:1000]}"
            )

            print(detail, flush=True)

            raise RuntimeError(detail) from None

        if not answer:
            raise ValueError("大模型返回空结果")

        responses.append(answer)

        return answer

    config = {
        "llm_model_func": callback,
        "role_llm_funcs": {
            "extract": callback
        },
        "llm_model_name": model,
        "entity_extract_max_gleaning": 0,
        "entity_extract_max_records": 100,
        "entity_extract_max_entities": 50,
        "entity_extraction_use_json": False,
        "llm_model_max_async": 1,
        "enable_llm_cache_for_entity_extract": False,
        "addon_params": {
            "language": "Chinese"
        },
        "tokenizer": None
    }

    chunks = {
        ("pilot-page:" + payload["source_id"]): {
            "content": text,
            "tokens": len(text),
            "full_doc_id": "pilot-page:" + payload["file_path"],
            "chunk_order_index": 0,
            "file_path": payload["file_path"],
            "llm_cache_list": []
        }
    }

    kwargs = {
        "chunks": chunks,
        "global_config": config
    }

    for optional in (
        "llm_response_cache",
        "text_chunks_storage"
    ):
        if optional in sig.parameters:
            kwargs[optional] = None

    native_result = await extract_entities(**kwargs)

    assert responses, "未发生真实模型调用"
    assert native_result is not None

    saved = {
        "status": "PASS",
        "identity": identity,
        "experiment": name,
        "guided": guided,
        "text": text,
        "model": model,
        "llm_responses": responses,
        "native_extraction_result": serializable(
            native_result
        ),
        "schema_mapping_status": "PENDING",
        "approved_for_graph_insert": False
    }

    with path.open("x", encoding="utf-8") as f:
        json.dump(
            saved, f,
            ensure_ascii=False, indent=2
        )

    print("PASS:", name)

    print(json.dumps(
        saved["native_extraction_result"],
        ensure_ascii=False,
        indent=2
    ))

    return saved


async def main():

    print("========== Schema增强协同抽取 ==========")

    result = await run_arm("schema_guided", True)

    assert result["status"] == "PASS"

    print("RESULT: SCHEMA_GUIDED_PASS")
    print("成果目录:", output_dir)
    print("未修改正式知识图谱")



if __name__ == "__main__":

    try:
        asyncio.run(main())

    except Exception as exc:

        message = str(exc)

        if key:
            message = message.replace(key, "[REDACTED]")

        print("STOP:", type(exc).__name__, message)

        raise SystemExit(1)
