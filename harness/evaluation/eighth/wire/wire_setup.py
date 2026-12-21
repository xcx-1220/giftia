"""Offline-only preparation of an ephemeral, project-pinned DSH installation."""
from contextlib import contextmanager
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parents[2]
sys.path[:0] = [str(HARNESS.parent), str(HARNESS)]

from stage1 import HOST, NODE_VERSION, Lab

@contextmanager
def clean(root):
    # No key lookup, local config, home path, toolchain override or proxy inheritance.
    env = {k: os.environ[k] for k in ('SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATHEXT', 'LANG', 'PATH')
           if k in os.environ}
    pinned = HARNESS / '.stage1' / 'toolchain' / 'node-v24.11.1-win-x64'
    if os.name == 'nt' and (pinned / 'node.exe').is_file():
        env['PATH'] = str(pinned) + os.pathsep + env.get('PATH', '')
    env.update(HOME=str(root), USERPROFILE=str(root), TEMP=str(root), TMP=str(root),
               DEEPSEEK_API_KEY='isolated-no-direct-client', PYTHONDONTWRITEBYTECODE='1')
    with patch.object(os, 'environ', env):
        yield

def prepare(root, relay_port, callback_port, token):
    version_check = subprocess.check_output
    def version(args, **kwargs):
        return version_check(args, env=os.environ, **kwargs)
    with patch.object(subprocess, 'check_output', version):
        lab = Lab(root, upstream=(f'http://{HOST}:{relay_port}', token))
    preload = (HERE / 'loopback.cjs').as_posix()
    lab.env.update(
        NODE_OPTIONS=f'--require="{preload}"', SYNTHETIC_PORTS=f'{relay_port},{callback_port}',
        npm_config_offline='true', npm_config_store_dir=str(lab.profile/'.pnpm-store'),
        npm_config_loglevel='error', npm_config_audit='false', npm_config_fund='false',
        npm_config_ignore_scripts='true', npm_config_fetch_retries='0',
        npm_config_cache=str(root/'npm-cache'), npm_config_registry=f'http://{HOST}:{relay_port}/disabled',
        LOCALAPPDATA=str(root/'local'), APPDATA=str(root/'roaming'), XDG_CONFIG_HOME=str(root/'config'),
        XDG_DATA_HOME=str(root/'local'), XDG_CACHE_HOME=str(root/'cache'), NO_COLOR='1', CI='1')
    lab.prepare()
    # Only the checked-in local bundle. No registry installation or new dependency.
    lab.pack()
    lab.install()
    return lab

if __name__ == '__main__':
    with TemporaryDirectory(dir=HERE) as d, clean(Path(d)):
        lab = prepare(Path(d), 1, 2, 'stand-in-local')
        print('Prepared isolated Harness', NODE_VERSION, lab.tarball.is_file())
