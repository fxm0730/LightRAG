
import re

ALIASES = {
    "職官": "职官",
    "官职": "职官",
    "官職": "职官",
    "地點": "地点",
    "時間": "时间",
    "歷史事件": "历史事件",
    "文獻與作品": "文献与作品",
    "組織機構": "组织机构",
    "文化習俗": "文化习俗",
    "物質對象": "物质对象",
    "社會群體": "社会群体",
    "節令": "节令",
    "信仰對象": "信仰对象",
    "文獻記載": "文献记载"
}

DISPUTED = {
    "HOLDS_OFFICE": {
        ("人物", "制度")
    },
    "FOLLOWS_INSTITUTION": {
        ("人物", "职官"),
        ("文化习俗", "职官"),
        ("社会群体", "职官"),
        ("组织机构", "职官")
    }
}

PRIORITY_FLAGS = {
    "UNDEFINED_RELATION",
    "UNKNOWN_ENTITY_TYPE",
    "TYPE_CONFLICT",
    "SEMANTIC_CONSTRAINT_REVIEW",
    "EVENT_MEDIATOR_REVIEW",
    "EVENT_LOCATION_ROLE_REVIEW",
    "PERSON_PLACE_ROLE_REVIEW"
}

def normalize_type(raw, standard_types):
    raw = str(raw).strip()

    if raw in standard_types:
        return raw

    if raw in ALIASES:
        candidate = ALIASES[raw]
        if candidate in standard_types:
            return candidate

    english = {
        code.casefold(): name
        for name, code in standard_types.items()
    }

    return english.get(raw.casefold())

def extract_codes(value):
    return sorted({
        token.strip().upper()
        for token in re.split(
            r"[,，;；]|<SEP>", str(value)
        )
        if re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_]*",
            token.strip()
        )
    })

def inspect_code(code, left, right, rules):

    flags = []

    if code not in rules:
        flags.append("UNDEFINED_RELATION")

    if left is None or right is None:
        flags.append("UNKNOWN_ENTITY_TYPE")

    if flags:
        return flags

    pairs = {
        tuple(pair)
        for pair in rules[code]["allowed_type_pairs"]
    }

    forward = (left, right) in pairs
    reverse = (right, left) in pairs

    if forward and reverse:
        if rules[code]["symmetric"]:
            flags.append("SYMMETRIC_TYPE_COMPATIBLE")
        else:
            flags.append("DIRECTION_AMBIGUOUS")
    elif forward:
        flags.append("FORWARD_CANDIDATE")
    elif reverse:
        flags.append("REVERSE_CANDIDATE")
    else:
        flags.append("TYPE_CONFLICT")

    questionable = DISPUTED.get(code, set())

    if (
        (left, right) in questionable
        or (right, left) in questionable
    ):
        flags.append("SEMANTIC_CONSTRAINT_REVIEW")

    pair = {left, right}

    if code == "OCCURS_AT":
        if "历史事件" not in pair:
            flags.append("EVENT_MEDIATOR_REVIEW")
        elif "地点" not in pair:
            flags.append("EVENT_LOCATION_ROLE_REVIEW")

    if code == "OCCURS_DURING":
        if "历史事件" not in pair:
            flags.append("EVENT_MEDIATOR_REVIEW")

    if code == "PARTICIPATES_IN":
        if not pair.intersection(
            {"历史事件", "文化习俗"}
        ):
            flags.append("EVENT_MEDIATOR_REVIEW")

    if code == "LOCATED_IN":
        if pair == {"人物", "地点"}:
            flags.append("PERSON_PLACE_ROLE_REVIEW")

    return flags

def classify(codes, left, right, rules):

    per_code = {
        code: inspect_code(code, left, right, rules)
        for code in codes
    }

    flags = {
        flag
        for values in per_code.values()
        for flag in values
    }

    if not codes:
        flags.add("UNDEFINED_RELATION")

    if len(codes) > 1:
        flags.add("MULTI_RELATION_REVIEW")

    if flags & PRIORITY_FLAGS:
        priority = "重点审核候选"
    elif (
        "MULTI_RELATION_REVIEW" in flags
        or "DIRECTION_AMBIGUOUS" in flags
    ):
        priority = "常规语义审核"
    else:
        priority = "结构兼容_仍需原文核验"

    return per_code, flags, priority
