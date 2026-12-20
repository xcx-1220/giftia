"""一次普通对话只做一次行为选择。供网页与本地内核共用。"""
from dataclasses import dataclass

from .conversation import flash_reply_focus, partner_feedback, question_restraint, reply_focus
from .inner_life import CHARACTER, turn_direction


@dataclass(frozen=True)
class DialoguePlan:
    character: str
    conversation: str
    focus: str


def plan_dialogue(*, text, recent, now, settings, state, floor, stage, bond, partner, flash, gap_hours,
                  decision=None, reading=None):
    inner = partner and settings.persona.inner_life
    pacing = settings.persona.conversation_pacing
    enabled = settings.memory.conversation_state_enabled
    items = state.items(now, floor) if enabled else []
    updates = partner_feedback(text) if inner else []
    overrides = {key for key, _, _ in updates}
    conversation = state.render(
        now, floor, stage=stage, items=items, recent=recent, overrides=overrides,
        current_text=text if pacing else None,
    ) if enabled else ""

    # 本轮明确的互动约定优先于默认的简短告别。避免再叠加互相矛盾的风格要求。
    focus = ""
    if inner:
        focus = state.greeting(text, now, floor, items=items) if enabled else ""
        if not focus and updates:
            focus = "按他刚说的改变相处方式，直接体现在回应里。当前要求优先，不把相处习惯当成定时提醒。"
        if not focus and enabled and not stage.blur and decision and settings.persona.psyche_mode == "active":
            focus = decision.cue or (reading.focus if reading else "")
        if not focus:
            interested = stage.blur == 0 and any(x["kind"] == "self_interest" for x in items)
            focus = turn_direction(text, recent, now, bond.stage.key, has_interest=interested)
        if focus and question_restraint(text, recent):
            focus += " 他请你少问，先把自己的回应说完。"
    if not focus:
        style = flash_reply_focus if flash else reply_focus
        focus = style(text, recent, pacing=pacing, gap_hours=gap_hours)
    return DialoguePlan(CHARACTER if inner else "", conversation, focus)
