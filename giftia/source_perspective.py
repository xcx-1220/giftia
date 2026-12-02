"""Source labels describe how a memory was obtained, independently of recall confidence."""

import re

ORIGIN_LABELS = {
    "unknown": "来源未确认",
    "reported": "用户原话或转述",
    "conversation": "双方曾在聊天中说过",
    "fiction": "虚构或想象",
    "inference": "猜测或未确认的计划",
    "external": "用户提供的资料或工具线索",
}
NON_FACTUAL = {"fiction", "inference"}
SOURCE_GUIDANCE = (
    "【来源与知识视角】\n"
    "当下用户原话可以证明他说过什么，转述的作品、行程或消息仍归给说话人。"
    "能谈书里的片段，不据此声称读过、到过或做过；历史里的艾拉台词也只能证明曾经这样说过。\n"
    "工具结果、文档和系统状态按各自的依据使用，只能支持其实际返回的内容。"
    "外部资料、共同虚构、梦、设想以及线下感官和动作不能变成共同亲历。"
    "具体地说，没有记录时不声称出过门、关了灯、看见外面的天气或做过某件事。"
    "用户夸你刚才说得好时，可以接住他的好意。有原话时才确认自己确实说过哪一句。\n"
    "来源未确认的旧摘要只能谨慎提及为模糊印象。来源和记得有多清楚是两回事。"
)
EXTRACTION_ORIGINS = (
    "来源分类：可为草稿带 origin=reported|conversation|fiction|inference|external。"
    "整理虚构或猜想时保持假设的语气；助手提问及工具、附件不能证明用户的线下经历。"
)


def origin_for(evidence: list[dict], proposed: str = "") -> str:
    users = [str(row["content"]) for row in evidence if row["role"] == "user"]
    if not users:
        return "unknown"
    if proposed == "fiction" or any(re.search(r"^(?:来)?(?:想象|假想|假设)|假装|我们编(?:个|一)|虚构(?:的|故事)|梦里", text) for text in users):
        return "fiction"
    if proposed == "inference" or any(re.search(r"^如果|^(?:我)?(?:猜|也许|可能|说不准)[，,：: ]?|还没确定", text) for text in users):
        return "inference"
    if any(re.search(r"资料(?:里|写|说)|文档(?:里|中|写)|工具(?:显示|返回|结果)|PDF", text, re.IGNORECASE) for text in users):
        return "external"
    if proposed == "conversation" and any(row["role"] == "assistant" for row in evidence):
        return "conversation"
    return "reported"


def source_mark(origin: str) -> str:
    return f"[{ORIGIN_LABELS.get(origin, ORIGIN_LABELS['unknown'])}]"


def memory_source(memory: dict, enabled: bool) -> str:
    origin = memory.get("quality_origin", "unknown")
    return source_mark(origin) if enabled or origin != "unknown" else ""
