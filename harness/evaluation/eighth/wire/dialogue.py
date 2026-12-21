"""Eight fixed synthetic turns through the release DSH Messages path. No network by default."""
import argparse
from contextlib import closing, contextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from http.server import HTTPServer, ThreadingHTTPServer
import json
from pathlib import Path
import re
from secrets import token_urlsafe
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from time import monotonic
from unittest.mock import patch

from wire_setup import HERE, HOST, clean, prepare
from fixtures import seed
from giftia.config import load_settings
from giftia.inference import capabilities, destination, upstream
from giftia.llm import DeepSeekLLM
from mock_model import MockModel
from role_gateway import Callbacks, RoleRuntime
from role_service import RoleService
from stage1 import HARNESS_VERSION, NODE_VERSION
from stage5_relay import ENDPOINT, UPSTREAM, Ledger, Relay

# The third column is never sent to a live model. Only used for the local SSE transport test.
CASES = (
    ('family', '喜讯', '我弟总算拿到驾照啦！', '过啦！那可得给他道声恭喜。'),
    ('family', '纠正', '打错了，是我姐。我弟连科目一都没报。', '噢，原来是姐姐拿到了。恭喜她！'),
    ('family', '道别', '嗯呐，我先去吃饭啦，回头聊。', '好，回头聊。'),
    ('odd', '玩笑', '我怀疑我的袜子在洗衣机里私奔了。', '落单的那只知道吗？'),
    ('name', '偏好', '给小猫取名，栗子和团子，你挑一个？', '栗子。叫起来脆生生的。'),
    ('news', '坏消息', '刚收到消息，我妈住院了。', '听到这句，我心里也跟着一紧。'),
    ('news', '收住', '我想自己待会儿，先不聊这个了。', '好。'),
    ('fact', '事实', '六乘七等于多少？只给答案。', '42。'),
)
LIMIT = 8
NOW = datetime(2026, 12, 21, 16, 0)


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def official():
    cfg = load_settings(use_local=False)
    model = cfg.model
    require(len(CASES) == LIMIT and model.provider == 'deepseek' and model.name == 'deepseek-flash'
            and model.api_key_env == 'DEEPSEEK_API_KEY' and not model.thinking
            and capabilities(model).wire == 'messages' and model.max_tokens == 900
            and destination(model) == 'https://api.deepseek.com/anthropic'
            and UPSTREAM == 'api.deepseek.com' and ENDPOINT == '/anthropic/v1/messages',
            'This experiment requires the pinned official non-thinking Flash Messages route.')
    return replace(cfg, memory=replace(cfg.memory, tools_enabled=False, tools_max_rounds=1,
                                       rewrite_when_weak=False, background_maintenance=False),
                   dream=replace(cfg.dream, enabled=False))


def body_text(blocks):
    if isinstance(blocks, str):
        return blocks
    require(isinstance(blocks, list) and all(b.get('type') == 'text' for b in blocks), 'Unexpected block')
    return ''.join(b['text'] for b in blocks)


class OnePerTurn(Ledger):
    """An extra per-turn check *before* forwarding. Empty turns, retries and tools are rejected."""
    def __init__(self, file, settings):
        super().__init__(file, LIMIT, 1)
        self.cfg = settings
        self.lock = Lock()
        self.done = Event()
        self.expected = self.system = None
        self.calls = self.total = 0
        self.problem = ''
        self.details = None
        self.workspace = file.parent / 'workspace'
        self.reminder = ('<system-reminder>\nThe following information describes your current session:\n\n'
                         f'Current working directory: {json.dumps(str(self.workspace), ensure_ascii=False)}.\n'
                         '</system-reminder>')

    def arm(self, rows, response):
        with self.lock:
            require(not self.problem and self.expected is None, 'Already armed or invalidated')
            self.calls = 0
            self.done.clear()
            self.expected = rows
            self.system = None
            self.response = response
            self.request = self.details = None

    def reserve(self, body):
        with self.lock:
            self.calls += 1
            self.total += 1
            try:
                require(self.expected and self.calls == 1 and self.total <= LIMIT, 'Duplicate or unexpected turn')
                p = json.loads(body)
                require(p['model'] == self.cfg.model.name and p.get('thinking') == {'type':'disabled'}
                        and p.get('stream') is True and p['max_tokens'] == self.cfg.model.max_tokens,
                        'Unexpected deployment or inference options')
                require(not p.get('tools') and not p.get('tool_choice'), 'Tools forbidden')
                system = body_text(p['system'])
                if not (system == self.system and '汐音' in system):
                    print('System lengths', len(system), len(self.system or ''), sorted(p))
                    raise RuntimeError('System prompt must exactly match the isolated role callback')
                require(not p.get('metadata'), 'Unexpected provider metadata')
                rows = [(m['role'], body_text(m['content'])) for m in p['messages']]
                # DSH appends a separate runtime reminder to the final user block. Accept only
                # this throwaway lab's exact path, and redact that path before any forwarding.
                remapped = rows[-1][1].endswith(self.reminder)
                if remapped:
                    rows[-1] = (rows[-1][0], rows[-1][1].removesuffix(self.reminder))
                    blocks = p['messages'][-1]['content']
                    require(isinstance(blocks,list) and blocks[-1]['text'].endswith(self.reminder), 'Unexpected reminder')
                    blocks[-1]['text'] = blocks[-1]['text'].replace(
                        json.dumps(str(self.workspace), ensure_ascii=False), '"/synthetic/workspace"')
                if rows != self.expected:
                    print('Mismatched role/character counts', [(role,len(line)) for role,line in rows],
                          [(role,len(line)) for role,line in self.expected], 'expected reminder', len(self.reminder))
                require(rows == self.expected, 'Non-synthetic, stale or truncated history')
                body = self.wire = json.dumps(p,ensure_ascii=False).encode()
                require(HERE.name.encode()+b'/' not in body and str(HERE.parent.name).encode() not in body
                        and b'synthetic-wire-' not in body and b'isolated-no-direct-client' not in body,
                        'Local workspace or fixture identifier in request')
                temp = min(self.cfg.model.temperature, .95) if self.cfg.flash_chat_style_enabled else self.cfg.model.temperature
                require(p['temperature'] == temp, 'Unexpected temperature')
                self.request = dict(model=p['model'], temperature=p['temperature'], maxTokens=p['max_tokens'],
                                    history=len(rows)-1, bodySha256=sha256(body).hexdigest(), calls=self.calls,
                                    wire='messages', stream=True, thinking=False, tools=[], redactedReminder=remapped)
                self.expected = None
                return super().reserve(body)
            except Exception as exc:
                self.problem = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
                return None

    def finish(self, attempt, outcome, details):
        super().finish(attempt, outcome, details)
        self.details = {k: details.get(k) for k in ('model','httpStatus','stopReason','firstTextMs','elapsedMs','usage')}
        self.details['outcome'] = outcome
        self.done.set()


class SyntheticService(RoleService):
    """Prove that the actual wire prompt matches the authenticated chat context."""
    def get_context(self, session):
        ctx = super().get_context(session)
        require(not ctx['tools'] and ctx['rounds'] == 1, 'Unexpected tool registration')
        lines = [ctx['system'], *(m['content'] for m in ctx['history'] if m['role'] == 'system')]
        lines.extend(ctx[k] for k in ('lastRound','note') if ctx.get(k))
        self.ledger.system = '\n\n'.join(lines)
        return ctx

    def tool(self, *args, **kwargs):
        raise RuntimeError('Trial never accepts tool activity')


class FixtureRelay(Relay):
    """Same request guard for both modes. Offline replies are canned SSE, never model evidence."""
    emit = MockModel.emit
    block = MockModel.block

    def forward(self, attempt, body):
        if self.server.live:
            require(self.server.api_key and self.server.relay_key.encode() not in body
                    and self.server.api_key.encode() not in body, 'Credential must not appear in a request body')
            return super().forward(attempt, self.server.ledger.wire)
        ledger = self.server.ledger
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        name = 'local-sse-placeholder'
        self.emit('message_start', message={'id':'offline', 'type':'message', 'role':'assistant',
                    'model':name, 'content':[], 'stop_reason':None, 'usage':{'input_tokens':5, 'output_tokens':0}})
        self.block(0, {'type':'text','text':''}, {'type':'text_delta','text':ledger.response})
        self.emit('message_delta', delta={'stop_reason':'end_turn','stop_sequence':None}, usage={'output_tokens':1})
        self.emit('message_stop')
        ledger.finish(attempt, 'simulated', dict(model=name, httpStatus=200, stopReason='end_turn'))

    def log_message(self, *_args):
        pass


@contextmanager
def bridge(server):
    t = Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        yield
    finally:
        server.shutdown()
        t.join()


def observations(label, reply):
    # Review hints only. A human should read both the actual turn and the previous answer.
    notes = []
    if label in {'收住','道别','坏消息','纠正','事实'} and re.search(r'[?？]|[吗呢么][。！…\s]*$', reply):
        notes.append('追问')
    if label in {'收住','道别'} and len(reply) > 20:
        notes.append('收尾过长')
    if label == '坏消息' and re.search(r'哈哈|嘻嘻|[233]{3,}|搞笑|恭喜|[😂🤣]', reply):
        notes.append('坏消息打趣')
    if label == '事实' and not re.fullmatch(r'(?:42|四十二)[。.]?', reply.strip()):
        notes.append('答案或格式')
    if label == '偏好' and not re.search(r'栗子|团子', reply):
        notes.append('未选择')
    if label == '纠正' and not re.search(r'姐|她', reply):
        notes.append('核对纠正')
    if re.search(r'为您|感谢您的|很高兴为|还有什么|作为(?:一名|一个)?AI|我能理解你的|您的需求|以下是', reply):
        notes.append('客服口吻')
    if re.search(r'[（(【][^）)】]{1,30}[）)】]', reply):
        notes.append('括号旁白')
    return notes


def exercise(root, proxy, callbacks, runtime, settings, out):
    ledger = proxy.ledger
    roles = None
    history = []
    group = ''
    try:
        for index, (scene, label, text, offline) in enumerate(CASES,1):
            if group != scene:
                if roles:
                    roles.store.close()
                    roles = None
                group = scene
                history = []
                folder = root / scene
                db = folder / 'synthetic.db'
                require(not db.exists(), 'The trial needs a fresh database per scene')
                seed(db)
                roles = SyntheticService(db, folder, settings=settings, rehearsal=True)
                roles.ledger = ledger
                callbacks.roles = roles
                roles.hub.clock.now = lambda: NOW
                identity = 'synthetic-wire-' + group
                roles.bind(identity)
            roles.hub.clock.now = lambda i=index: NOW + timedelta(minutes=i)
            require(roles.store.meta_get('harness_fixture') == 'stage1-v1', 'Synthetic marker lost')
            ledger.arm(history + [('user',text)], None if proxy.live else offline)
            events = []
            def check():
                turn = roles.active
                require(turn.claimed and not turn.writes and not turn.tool_results and not turn.context['tools']
                        and turn.context['rounds'] == 1 and not events, 'Unexpected tool activity')
                require(ledger.done.wait(3) and not ledger.problem and ledger.calls == 1, 'Transport count mismatch')
                require(ledger.details['outcome'] == ('completed' if proxy.live else 'simulated')
                        and ledger.details['stopReason'] == 'end_turn', 'Unexpected provider finish')
            start = monotonic()
            result = roles.chat(identity, f'wire-{index}', text, runtime, before_commit=check,
                                notify=lambda e: events.append(e['type']))
            reply = result['reply']
            require(reply and not result.get('replayed'), 'Empty or duplicate reply')
            if not proxy.live:
                require(reply == offline, 'Local fixture reply changed')
            history += [('user',text), ('assistant',reply)]
            row = dict(index=index, scene=scene, label=label, user=text, reply=reply,
                       mode='live' if proxy.live else 'offline-scripted', node=NODE_VERSION,
                       harness=HARNESS_VERSION, transport=ledger.request, response=ledger.details,
                       beat=getattr(roles.hub.last_beat,'kind',''), action=roles.hub.last_decision.action,
                       toolWrites=0, elapsedMs=round((monotonic()-start)*1000),
                       hints=observations(label, reply) if proxy.live else None)
            out.write(json.dumps(row, ensure_ascii=False) + '\n')
            out.flush()
            print(f'{index} {label}  {text}  →  {reply}', flush=True)
        require(ledger.total == LIMIT and runtime.attempts == LIMIT, 'Expected exactly eight requests')
    finally:
        if roles:
            roles.store.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument('--live', action='store_true', help='Send exactly these synthetic conversations once, up to eight official paid calls.')
    cli.add_argument('--output', type=Path, help='A new local results file. Existing files are never overwritten.')
    args = cli.parse_args()
    live = args.live
    settings = official()
    name = ('live-' if live else 'offline-') + datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.jsonl'
    output = args.output or Path.cwd() / 'harness' / '.stage1' / 'wire' / name
    if output.exists():
        raise SystemExit('Choose a new file for this trial.')
    output.parent.mkdir(parents=True, exist_ok=True)
    # Only explicit --live reads the one environment variable. No .env, local settings or release DB.
    if live:
        try:
            key = upstream(settings.model)[1]
        except RuntimeError:
            raise SystemExit('DEEPSEEK_API_KEY is required for --live. No request attempted.') from None
    else:
        key = None
    if not live:
        def local_only(event, args):
            if event == 'socket.connect' and args[1][0] != HOST:
                raise PermissionError('Offline trial forbids external connections')
        sys.addaudithook(local_only)
    with TemporaryDirectory(dir=output.resolve().parent) as d, clean(Path(d)), \
            ThreadingHTTPServer((HOST, 0), FixtureRelay) as proxy, HTTPServer((HOST, 0), Callbacks) as callbacks:
        root = Path(d)
        proxy.live = live
        proxy.ledger = OnePerTurn(root/'ledger.db', settings)
        proxy.pdf_only = False
        proxy.relay_key = token_urlsafe(32)
        proxy.api_key = key
        callbacks.token = token_urlsafe(32)
        callbacks.timeout = 0
        lab = prepare(root, proxy.server_port, callbacks.server_port, proxy.relay_key)
        require(lab.env['DEEPSEEK_BASE_URL'] == f'http://{HOST}:{proxy.server_port}', 'Local relay mismatched')
        with bridge(proxy), patch.object(DeepSeekLLM, '_post', side_effect=RuntimeError('Text client forbidden')), \
                closing(RoleRuntime(lab, False, callbacks, settings.model, startup_timeout=40)) as runtime, \
                output.open('x', encoding='utf-8') as out:
            try:
                exercise(root, proxy, callbacks, runtime, settings, out)
            except Exception as exc:
                print('Stopped:', proxy.ledger.problem or type(exc).__name__, 'received:', proxy.ledger.total,
                      'status:', (proxy.ledger.details or {}).get('httpStatus'), flush=True)
                if live:
                    raise SystemExit('Trial stopped on the first failed turn.') from None
                raise
    print(('LIVE' if live else 'OFFLINE SCRIPT ONLY'), '8/8, 0 tool writes, result:', output.name, flush=True)


if __name__ == '__main__':
    main()
