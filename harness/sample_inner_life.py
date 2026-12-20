"""按需用本地配置的文字模型试聊。仅用内置合成场景，临时库，不启用工具。"""
import argparse
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import tempfile

from fixtures import seed
from giftia.config import load_settings
from giftia.llm import DeepSeekLLM, LLMError
from role_service import RoleService

SCENES = {
    "mixed": ("我拿到录取通知了，可一想到要离开家就有点难过。", "嗯，尤其是家里那只老猫。", "刚才跟爸妈说好了，每周视频看猫，现在好多了。"),
    "play": ("艾拉，今天你来挑个想一起做的小事吧。", "好呀，那你先来。", "你为什么选这个呀？"),
    "repair": ("我在楼下坐了一个小时。", "你误会了，我只是想等那家面包店开门。", "以后你也可以偶尔逗逗我，不用这么小心。"),
    "choice": ("以后别总顺着我，有不同意见就直说。", "我觉得小说封底最好把结局印上去，这样就不怕踩雷。你呢？", "你刚才认真的样子有点可爱。"),
}


class Sample:
    def __init__(self, service, model):
        self.service = service
        self.model = model

    def turn(self, session, text, **options):
        context = self.service.get_context(session)
        messages = [{"role": "system", "content": context["system"]}, *context["history"],
                    {"role": "user", "content": text}]
        try:
            return self.model.chat(messages, temperature=context["temperature"], max_tokens=400)
        except LLMError as error:
            code = str(error).split("：")[0].split(":")[0]
            raise SystemExit("模型未返回可用回复 " + (code if code.startswith(("HTTP ", "URLError", "TimeoutError")) else "调用失败")) from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", choices=SCENES)
    parser.add_argument("--live", action="store_true", help="调用已配置的文字模型，可能产生 API 费用")
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    if not args.live:
        parser.error("真实试聊需显式指定 --live，离线验证用 verify_inner_life.py")
    base = load_settings(force_mock=True, use_local=False)
    model = load_settings().model
    cfg = replace(base, model=model, memory=replace(base.memory, tools_enabled=False),
                  persona=replace(base.persona, inner_life=not args.baseline))
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        path = root / "sample.db"
        seed(path)
        service = RoleService(path, root, settings=cfg, rehearsal=True)
        with closing(service.store):
            runtime = Sample(service, DeepSeekLLM(model, retries=1))
            service.bind("sample-owner")
            for index, text in enumerate(SCENES[args.scene]):
                result = service.chat("sample-owner", str(index), text, runtime)
                print("搭档　" + text + "\n艾拉　" + result["reply"], flush=True)


if __name__ == "__main__":
    main()
