"""人物称呼只影响理解，不改动原消息、分区或历史中的人名。"""
import re

NAME = "汐音"
FORMER_NAME = "艾拉"
ADDRESSES = (NAME, FORMER_NAME, "小汐", "小艾")
CALL = "(?:" + "|".join(map(re.escape, ADDRESSES)) + ")"
_ADDRESS = re.compile(rf"^{CALL}(?:[，,、！!：:～~\s]+|(?=你|我回来了|晚安|早安|早上好|在吗|你好|再见|拜拜))")


def without_address(text: str) -> str:
    """去掉句首的直接称呼，保留转述、作品名和其他人名。"""
    return _ADDRESS.sub("", text.strip(), count=1)
