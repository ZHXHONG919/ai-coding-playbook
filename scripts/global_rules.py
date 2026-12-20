#!/usr/bin/env python3
"""从已采用的 Playbook 规则生成三个平台的全局指令，仅依赖 Python 标准库。"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
import time
from tempfile import TemporaryDirectory, mkdtemp

PARTS = {
    '01-development.md': '研发协作',
    '02-data.md': '开发与数据',
    '03-git-release.md': '分支与发布',
    '04-ui-validation.md': '界面操作与交付',
    '05-communication.md': '输出表达',
}
TITLES = ('研发协作、工作流、数据库和本地验证', '分支与发布、界面操作、交付与输出表达')
LABEL = 'com.local.ai-coding-playbook.global-rules'
LEGACY = 'c23bd54cba2c939fac388806d1eef8e3f917ae87bb389ebac074353ec4acae51'
SCRIPT = Path(__file__).resolve()
EVENT_WINDOW = 60


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def render(files):
    require(set(files) == set(PARTS), '规则文件缺失或未登记，请核对 rules/ 目录')
    parts = []
    for name, title in PARTS.items():
        data = files[name]
        headings = [line for line in data.decode('utf-8').splitlines() if line.startswith('## ')]
        require(headings == ['## ' + title] and b'\n- ' in data and data.endswith(b'\n'),
                f'{name} 章节、正文或结尾换行不完整')
        require(b'@[' not in data, f'{name} 包含反重力会展开的文件引用')
        parts.append(data)
    raw = b'\n'.join(parts)
    result = {'AGENTS.md': raw}
    groups = [b'\n'.join(parts[:2]) + b'\n', b'\n'.join(parts[2:])]
    for i, (body, title) in enumerate(zip(groups, TITLES), 1):
        header = (f'---\ntrigger: always_on\ndescription: {title}\n---\n'
                  f'<!-- sync-codex-antigravity {digest(body)} -->\n')
        document = header.encode() + body
        require(len(document) <= 24000, f'反重力第 {i} 份规则超过 24000 字节，未写入')
        result[f'codex-personal-0{i}.md'] = document
    return result


def working_rules(root):
    files = {}
    for path in (root / 'rules').glob('*.md'):
        require(not path.is_symlink(), f'源文件不能是链接：{path}')
        files[path.name] = path.read_bytes()
    return render(files)


def git(root, *args):
    return subprocess.check_output(['/usr/bin/git', '-C', str(root), *args], timeout=15)


# 只收录运行工作流需要的材料，不打包业务项目、Git 元数据和本机配置。
RUNTIME = ('AGENTS.md', 'README.md', 'references', 'templates', 'skills', 'profiles',
           'workflows', 'agents', 'docs/examples', 'docs/global-rules.md', 'docs/codex-usage.md',
           'docs/cursor-usage.md', 'docs/conversation-usage.md', 'docs/adoption-guide.md',
           'platforms/codex/overlays', 'platforms/cursor/overlays',
           'scripts/read-plan-context.py', 'scripts/goal-v3.rb', 'scripts/check-goal.rb')
OVERLAYS = 'platforms/codex/overlays/'


def runtime(root, tree=None):
    # 迁移时只收录仓库跟踪的工作流文件及本次新增的说明。日常更新固定使用同一棵主干树。
    if tree is None:
        paths = git(root, 'ls-files', '-z', '--', *RUNTIME).decode().split('\0')
        if 'docs/global-rules.md' not in paths and (root / 'docs/global-rules.md').exists():
            paths.append('docs/global-rules.md')
        files = {}
        for name in filter(None, paths):
            path = root / name
            require(path.resolve() == path, f'工作流源不能是链接：{name}')
            files[name] = path.read_bytes()
    else:
        objects = {}
        for row in git(root, 'ls-tree', '-rz', tree, '--', *RUNTIME).split(b'\0'):
            if not row:
                continue
            meta, name = row.decode().split('\t', 1)
            mode, kind, obj = meta.split()
            require(kind == 'blob' and mode in ('100644', '100755') and
                    not Path(name).is_absolute() and '..' not in Path(name).parts,
                    f'不支持的工作流文件：{name}')
            objects[name] = obj
        data = subprocess.check_output(['/usr/bin/git', '-C', str(root), 'cat-file', '--batch'],
                                       input=''.join(o+'\n' for o in objects.values()).encode(), timeout=30)
        files = {}
        pos = 0
        for name, obj in objects.items():
            end = data.index(b'\n', pos)
            actual, kind, size = data[pos:end].decode().split()
            pos = end + 1
            require(actual == obj and kind == 'blob' and pos + int(size) < len(data), '读取工作流失败')
            files[name] = data[pos:pos+int(size)]
            pos += int(size) + 1
    for name in ('AGENTS.md', 'skills/ai-coding-playbook/SKILL.md', OVERLAYS+'ai-coding-playbook.md',
                 'references/stages/review.md', 'scripts/read-plan-context.py'):
        require(files.get(name), f'工作流缺失：{name}')
    cursor = 'platforms/cursor/overlays/'
    require(files.get(cursor+'ai-coding-playbook.md'), '缺少 Cursor 入口描述')
    for name in skill_names(files):
        key = f'skills/{name}/SKILL.md'
        header, sep, body = files[key].partition(b'\n---\n')
        for prefix, destination in ((OVERLAYS, key), (cursor, 'cursor/' + key)):
            header_data = files.pop(prefix+name+'.md', header+sep)
            require(sep and body.strip() and header_data.startswith(b'---\n') and header_data.endswith(sep)
                    and f'name: {name}'.encode() in header_data.splitlines() and b'\ndescription:' in header_data,
                    f'Skill 名称、描述或正文异常：{name}')
            files[destination] = header_data + body
    # Cursor 使用独立的触发描述，技能内引用的脚本和参考文件也必须随版本切换。
    for path, data in list(files.items()):
        if path.startswith('skills/'):
            files.setdefault('cursor/' + path, data)
    return {'playbook/' + name: data for name, data in files.items()}


def skill_names(files):
    return sorted(Path(name).parent.name for name in files
                  if Path(name).match('skills/*/SKILL.md')
                  and str(Path(name).parent.parent) in ('skills', 'playbook/skills'))


def version_key(docs):
    if 'playbook/AGENTS.md' not in docs:
        return digest(b''.join(docs[name] for name in sorted(docs)))
    return digest(json.dumps({k: digest(v) for k, v in docs.items()}, sort_keys=True).encode())


def read_version(folder):
    docs = {}
    for path in folder.rglob('*'):
        require(not path.is_symlink(), f'快照中发现独立链接：{path}')
        if path.is_file() and '__pycache__' not in path.parts:
            docs[str(path.relative_to(folder))] = path.read_bytes()
    return docs


def replace_file(path, data, mode):
    with TemporaryDirectory(dir=path.parent) as d:
        tmp = Path(d) / path.name
        tmp.write_bytes(data)
        tmp.chmod(mode)
        os.replace(tmp, path)


def newer_main(root, current, candidate):
    """本地与远端先后到达时只前进，历史分叉时保留当前版本。"""
    if not current or candidate == current:
        return candidate
    common = git(root, 'merge-base', current, candidate).decode().strip()
    require(common in (current, candidate), '本地与远端 main 历史分叉，保留已采用版本')
    return candidate if common == current else current


def main_rules(root, skills=False, ref='refs/heads/main'):
    # 固定同一棵树，避免分支切换或并发更新导致混用两版。绝不执行检出目录中的脚本。
    tree = git(root, 'rev-parse', '--verify', ref + '^{tree}').decode().strip()
    listing = git(root, 'ls-tree', '-z', tree, '--', 'rules')
    if not listing:
        return None
    files = {}
    for row in git(root, 'ls-tree', '-z', tree + ':rules').split(b'\0'):
        if not row:
            continue
        meta, name = row.decode().split('\t', 1)
        if name.endswith('.md'):
            mode, kind, obj = meta.split()
            require(mode == '100644' and kind == 'blob' and name in PARTS,
                    f'不支持的规则文件：{name}')
            files[name] = git(root, 'cat-file', 'blob', obj)
    docs = render(files)
    if skills:
        docs.update(runtime(root, tree))
    return docs


def atomic_link(path, target):
    with TemporaryDirectory(dir=path.parent) as d:
        tmp = Path(d) / 'link'
        tmp.symlink_to(target)
        os.replace(tmp, path)


def snapshot(base, docs):
    # 任一文件被单独编辑时，整个快照的摘要都会改变。
    key = version_key(docs)
    target = base / key
    if not target.exists():
        with TemporaryDirectory(dir=base) as d:
            for name, data in docs.items():
                path = Path(d) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                if name.startswith('playbook/scripts/'):
                    path.chmod(0o700)
            os.rename(d, target)
    require(not target.is_symlink() and read_version(target) == docs, '历史快照已被修改，保留现场')
    return target


def formatted(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()


class Changes:
    """记录本次触及的文件，部分失败时只还原本次写入的内容。"""
    def __init__(self):
        self.pending = {}
        self.applied = []

    @staticmethod
    def read(path):
        if path.is_symlink():
            return os.readlink(path)
        if path.exists():
            return path.read_bytes(), path.stat().st_mode & 0o777
        return None

    @staticmethod
    def write(path, state):
        path.parent.mkdir(parents=True, exist_ok=True)
        if state is None:
            path.unlink()
        elif isinstance(state, str):
            atomic_link(path, state)
        else:
            replace_file(path, *state)

    def file(self, path, data, mode=0o600):
        self.pending[path] = self.read(path), (data, mode)

    def link(self, path, dest):
        self.pending[path] = self.read(path), str(dest)

    def apply(self):
        for path, (old, new) in self.pending.items():
            require(self.read(path) == old, f'操作期间文件发生变化：{path}')
            if old != new:
                self.write(path, new)
                self.applied.append(path)

    def rollback(self):
        for path in reversed(self.applied):
            old, new = self.pending[path]
            if self.read(path) == new:
                self.write(path, old)


TARGETS = {
    'codex': ('codex',),
    'antigravity': ('antigravity',),
    'cursor': ('cursor',),
    'both': ('codex', 'antigravity'),
    'all': ('codex', 'antigravity', 'cursor'),
}


class Installation:
    def __init__(self, home):
        self.base = home / '.local/share/ai-coding-playbook/global-rules'
        self.skills = home / '.codex/skills'
        self.cursor_skills = home / '.cursor/skills'
        self.hooks = home / '.cursor/hooks.json'
        self.cursor_hook = {'command': '/bin/cat ' + shlex.quote(str(self.base / 'current/cursor-context.json'))}
        self.current = self.base / 'current'
        self.backup = self.base / 'original'
        self.manifest = self.base / 'installation.json'
        self.command = home / '.local/bin/sync-codex-antigravity'
        self.plist = home / 'Library/LaunchAgents' / (LABEL + '.plist')
        self.local_plist = self.plist.with_name(LABEL + '.local.plist')
        self.events_plist = self.plist.with_name(LABEL + '.events.plist')
        self.listener = self.base / 'playbook-events'
        ag = home / '.gemini/config/rules'
        self.dest = [home / '.codex/AGENTS.md', ag / 'codex-personal-01.md',
                     ag / 'codex-personal-02.md']

        self.all_rules = self.dest
        self.config = home / '.gemini/config/skills.json'
        self.personal = home / '.config/ai-coding-playbook/codex.md'

    def select(self, target):
        self.clients = TARGETS[target]
        self.dest = [p for p in self.all_rules
                     if ('codex' if p.name == 'AGENTS.md' else 'antigravity') in self.clients]

    def cursor_config(self, installed):
        require(not self.hooks.is_symlink(), 'Cursor hooks.json 是独立链接，保留原配置')
        obj = json.loads(self.hooks.read_bytes()) if self.hooks.exists() else {'version': 1}
        require(isinstance(obj, dict) and obj.get('version') == 1
                and isinstance(obj.setdefault('hooks', {}), dict), 'Cursor hooks.json 格式异常')
        entries = obj['hooks'].setdefault('sessionStart', [])
        require(isinstance(entries, list) and all(isinstance(x, dict) for x in entries),
                'Cursor sessionStart 格式异常')
        owned = [x for x in entries if 'ai-coding-playbook/global-rules/current/cursor-context.json' in str(x.get('command', ''))]
        require(owned == ([self.cursor_hook] if installed else []),
                'Cursor 会话入口缺失、重复或冲突，保留原配置')
        return obj, entries

    def link_groups(self):
        if 'codex' in self.clients:
            yield 'codex', self.skills, 'skill_links', self.current / 'playbook/skills'
        if 'cursor' in self.clients:
            yield 'cursor', self.cursor_skills, 'cursor_links', self.current / 'playbook/cursor/skills'

    def ag_config(self):
        require(not self.config.is_symlink(), '反重力配置是独立链接，未覆盖')
        obj = json.loads(self.config.read_bytes()) if self.config.exists() else {}
        require(isinstance(obj, dict) and isinstance(obj.setdefault('entries', []), list)
                and all(isinstance(x, dict) and isinstance(x.get('path'), str)
                        for x in obj['entries']), '反重力技能配置格式异常，保留原文件')
        return obj

    def registration(self, info, names):
        obj = self.ag_config()
        shared = str(self.current / 'playbook/skills')
        allowed = [shared]
        if 'codex' in self.clients:
            allowed.append(str(self.skills))
        if 'registration' in info:
            require(info['registration'] in allowed, '反重力登记路径异常')
            allowed = [info['registration']]
        for entry in obj['entries']:
            if entry['path'] in allowed:
                require(isinstance(entry.get('exclude', []), list)
                        and not set(names).intersection(entry.get('exclude', [])),
                        '反重力配置排除了待安装的技能，保留原配置')
                return entry['path'], None
        obj['entries'].append({'path': shared, 'exclude': []})
        return shared, formatted(obj)

    def generated(self, info, source, extra=None):
        docs = dict(source)
        if 'cursor' in self.clients:
            require(all(f'playbook/cursor/skills/{name}/SKILL.md' in docs for name in skill_names(docs)),
                    '安装包缺少 Cursor Skill，请使用新版安装包')
            docs['cursor-context.json'] = formatted({'additional_context': docs['AGENTS.md'].decode()})
        if 'codex' in self.clients:
            if extra is None:
                require(self.personal.is_file() and not self.personal.is_symlink(),
                        '本机 Codex 补充规则丢失或变为链接，保留原版本')
                extra = self.personal.read_bytes()
            extra.decode('utf-8')
            if extra and extra != docs['AGENTS.md']:
                docs['AGENTS.md'] += b'\n' + extra
        return docs

    def seed(self, info):
        require(info.get('seed'), '主干未包含共享规则，保留原安装')
        seed = self.base / info['seed']
        docs = read_version(seed)
        require(not seed.is_symlink() and version_key(docs) == seed.name, '初始快照校验失败')
        return docs

    def source(self, info, refresh=False, local_only=False):
        root = Path(info['root'])
        # 登录、解锁、唤醒和手动同步可访问远端。本地变化只比较已采用版本与本地 main。
        ref = info.get('applied', info.get('start'))
        if info.get('origin') and refresh and not local_only:
            require(digest(git(root, 'remote', 'get-url', 'origin')) == info['origin'],
                    'origin 已变更，保留上次版本')
            remote = 'refs/ai-coding-playbook/main'
            subprocess.run(['/usr/bin/git', '-C', str(root), 'fetch', '--no-tags',
                            '--no-write-fetch-head', '--no-recurse-submodules', '--refmap=', 'origin',
                            'refs/heads/main:' + remote], check=True, timeout=60,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT='0'))
            candidate = git(root, 'rev-parse', remote).decode().strip()
            last_remote = info.get('last_remote')
            if last_remote and last_remote != candidate:
                git(root, 'merge-base', '--is-ancestor', last_remote, candidate)
            info['last_remote'] = candidate
            ref = newer_main(root, ref, candidate)
        if not info.get('portable'):
            local = git(root, 'rev-parse', '--verify', 'refs/heads/main').decode().strip()
            ref = newer_main(root, ref, local)
        if not ref:
            return self.seed(info)
        docs = main_rules(root, skills=True, ref=ref)
        if docs is None:
            return self.seed(info)
        if refresh:
            info['applied'] = ref
            info.pop('seed', None)
        return docs

    def install_events(self, info, changes, job):
        # 仅从用户主动执行的安装入口构建。自动同步不运行拉取到的程序。
        if 'events_plist' not in info:
            for path in (self.events_plist, self.listener):
                require(not os.path.lexists(path), f'已有同名事件监听文件，保留现场：{path}')
        source = SCRIPT.with_name('playbook-events.m')
        source_key = digest(source.read_bytes())
        if info.get('listener_source') != source_key:
            with TemporaryDirectory(dir=self.base) as tmp:
                binary = Path(tmp) / self.listener.name
                subprocess.run(['/usr/bin/clang', '-fobjc-arc', '-framework', 'AppKit',
                                str(source), '-o', str(binary)], check=True, timeout=90)
                data = binary.read_bytes()
            info.update(listener=digest(data), listener_source=source_key)
            changes.file(self.listener, data, 0o700)
        # 监听程序升级时同步改变 plist，安装脚本据此重新加载进程。
        event_job = dict(job, Label=LABEL + '.events', KeepAlive=True,
                         ProgramArguments=[str(self.listener), str(self.command)],
                         EnvironmentVariables={'PLAYBOOK_LISTENER_VERSION': info['listener']})
        plist = plistlib.dumps(event_job)
        info['events_plist'] = digest(plist)
        changes.file(self.events_plist, plist)

    def install_shared(self, root, target=None, follow=False):
        previous = json.loads(self.manifest.read_text()) if self.manifest.exists() else None
        package = None
        if (root / 'release.json').is_file() and not (root / '.git').exists():
            metadata = json.loads((root / 'release.json').read_text())
            url = metadata['origin']
            require(re.fullmatch(r'https://github\.com/[\w.-]+/[\w.-]+', url), '安装包来源异常')
            package = read_version(root / 'release')
            require(version_key(package) == metadata['version'] and skill_names(package)
                    and 'AGENTS.md' in package, '安装包缺失或内容不一致')
            root = self.base / 'source.git'
        from_bundle = previous and previous.get('portable') and not package
        if previous:
            if from_bundle:
                origin = git(root, 'remote', 'get-url', 'origin')
                require(origin.decode().strip() == previous['portable'] and digest(origin) == previous['origin'],
                        '本地仓库与已安装包的来源不一致，保留原安装')
            else:
                require(previous['root'] == str(root), '已绑定其他仓库，请核对安装来源')
            self.select(previous.get('target', 'both'))
            before = self.verify(previous)
            self.verify_backup(previous)
            require(not target or target == 'all' or target == previous.get('target', 'both'),
                    '已安装到其他目标，切换前请先卸载以恢复原入口')
        else:
            require(not self.backup.exists() and not os.path.lexists(self.current),
                    '已有未登记的安装或备份，保留现场')
        old_clients = self.clients if previous else ()
        target = target or (previous.get('target', 'both') if previous else 'all')
        self.select(target)
        info = dict(previous or {}, root=str(root), target=target, format=3)
        if from_bundle:
            info.pop('portable')
            info.pop('seed', None)
        if package:
            require(not previous or info.get('portable') == url, '安装包来源变化，保留原安装')
            info['portable'] = url
        if not info.get('origin') and (package or follow or b'origin' in git(root, 'remote').splitlines()):
            if package:
                if not root.exists():
                    git(self.base, 'init', '--bare', '--quiet', str(root))
                    git(root, 'remote', 'add', 'origin', url)
                require(git(root, 'remote', 'get-url', 'origin').decode().strip() == url,
                        '安装包与更新来源不一致')
            else:
                info['start'] = git(root, 'rev-parse', 'refs/heads/main').decode().strip()
            info['origin'] = digest(git(root, 'remote', 'get-url', 'origin'))
        if package and (not info.get('applied') or info.get('seed')):
            source = package
            info['seed'] = snapshot(self.base, source).name
        elif previous and previous.get('format') == 3:
            source = self.source(info)
            if from_bundle:
                local = git(root, 'rev-parse', 'refs/heads/main').decode().strip()
                info['applied'] = newer_main(root, info.get('applied'), local)
        else:
            source = main_rules(root, skills=True)
            if source is None:
                require(previous and previous.get('bootstrap') == self.current.resolve().name,
                        '首次安装需要本地 main 包含共享规则')
                source = {**working_rules(root), **runtime(root)}
                require(all(source[k] == v for k, v in before.items() if '/' not in k),
                        '迁移时必须完整保留已生效的原规则')
                info['seed'] = snapshot(self.base, source).name
        names = skill_names(source)
        info.setdefault('skill_links', {})
        changes = Changes()
        backup = {}
        if not previous:
            require(not os.path.lexists(self.plist), '保留已有同名启动项')
            info['original'] = {}
        new_paths = [p for p in self.dest if
                     ('codex' if p.name == 'AGENTS.md' else 'antigravity') not in old_clients]
        for p in new_paths + ([] if previous else [self.command]):
            require(not p.is_symlink(), f'保留已有链接：{p}')
            if p.exists():
                data = p.read_bytes()
                require(p.name == 'AGENTS.md' or (p == self.command and digest(data) == LEGACY)
                        or data == source.get(p.name), f'已有独立内容，未覆盖：{p}')
                backup[p] = data
                info['original'][p.name] = digest(data)
        if 'cursor' in self.clients and 'cursor' not in old_clients:
            obj, entries = self.cursor_config(False)
            if self.hooks.exists():
                backup[self.hooks] = self.hooks.read_bytes()
                info['original'][self.hooks.name] = digest(backup[self.hooks])
            entries.append(self.cursor_hook)
            data = formatted(obj)
            info['added_hook'] = digest(data)
            changes.file(self.hooks, data)
        extra = b''
        if 'codex' in self.clients:
            override = self.skills.parent / 'AGENTS.override.md'
            require(not override.exists() or not override.read_bytes().strip(),
                    '已有 AGENTS.override.md 会覆盖全局规则，未修改')
            require(not self.personal.is_symlink(), '本机补充规则是链接，保留现场')
            old = backup.get(self.all_rules[0], b'')
            shared = source['AGENTS.md']
            extra = old[len(shared):] if old.startswith(shared) else old
            if self.personal.exists():
                local = self.personal.read_bytes()
                require(not extra or extra == local, '两份本机规则不同，保留原文，请先核对')
                extra = local
            else:
                changes.file(self.personal, extra)
        for client, folder, key, dest in self.link_groups():
            links = info.setdefault(key, {})
            require(set(links).issubset(names), 'Skill 清单已改变，请先核对原安装')
            for name in names:
                link = folder / name
                if name not in links:
                    expected = root / (f'platforms/.build/{client}' if name == 'ai-coding-playbook'
                                       else 'skills') / name
                    if os.path.lexists(link):
                        require(link.is_symlink() and os.readlink(link) == str(expected),
                                f'同名独立技能，保留现场：{link}')
                        links[name] = str(expected)
                    else:
                        links[name] = None
                changes.link(link, dest / name)
        info['names'] = names
        docs = self.generated(info, source, extra)
        version = snapshot(self.base, docs)
        changes.link(self.current, version)
        for path in self.dest:
            changes.link(path, self.current / path.name)
        if 'antigravity' in self.clients:
            for name in names:
                require(not os.path.lexists(self.config.parent / 'skills' / name),
                        f'反重力已有同名技能，保留现场：{name}')
            info['registration'], data = self.registration(info, names)
            if data is not None:
                if self.config.exists():
                    backup[self.config] = self.config.read_bytes()
                    info['original'][self.config.name] = digest(backup[self.config])
                info['added_config'] = digest(data)
                changes.file(self.config, data)
        watch = []
        if not package:
            common = (root / Path(git(root, 'rev-parse', '--git-common-dir').decode().strip())).resolve()
            watch = [str(common / p) for p in ('refs/heads', 'refs/heads/main', 'packed-refs')]
        if 'codex' in self.clients:
            watch.extend([str(self.personal), str(self.personal.parent)])
        job = dict(Label=LABEL, RunAtLoad=True, ProgramArguments=['/usr/bin/python3', str(self.command)],
                   StandardOutPath=str(self.base / 'sync.log'), StandardErrorPath=str(self.base / 'sync.log'))
        if info.get('origin'):
            self.install_events(info, changes, job)
        if watch and info.get('origin'):
            require('local_plist' in info or not os.path.lexists(self.local_plist),
                    '已有同名本机规则启动项，保留原文件')
            watcher = dict(job, Label=LABEL + '.local', RunAtLoad=False, WatchPaths=watch,
                           ProgramArguments=[*job['ProgramArguments'], '--local-only'])
            local_plist = plistlib.dumps(watcher)
            info['local_plist'] = digest(local_plist)
            changes.file(self.local_plist, local_plist)
        elif watch:
            job['WatchPaths'] = watch
        plist = plistlib.dumps(job)
        script = SCRIPT.read_bytes()
        info.update(script=digest(script), plist=digest(plist))
        changes.file(self.command, script, 0o700)
        changes.file(self.plist, plist)
        changes.file(self.manifest, formatted(info))
        # 在任何入口切换前，先保存并复核原件。失败时恢复接管前状态。
        saved = []
        try:
            self.backup.mkdir(exist_ok=True)
            for path, data in backup.items():
                copy = self.backup / path.name
                require(not os.path.lexists(copy), f'不覆盖已有备份：{copy}')
                shutil.copy2(path, copy)
                saved.append(copy)
                require(copy.read_bytes() == data == path.read_bytes(), '备份期间原件发生变化')
            self.verify_backup(info)
            changes.apply()
            self.sync(check=True)
        except Exception:
            changes.rollback()
            for path in saved:
                path.unlink()
            if not previous and self.backup.exists() and not any(self.backup.iterdir()):
                self.backup.rmdir()
            raise
        print('共享全局规则安装完成', target, len(names), '个 Skill')

    def sync_shared(self, info, check, local_only=False):
        self.select(info['target'])
        before = self.verify(info)
        self.verify_backup(info)
        source = self.source(info, refresh=not check, local_only=local_only)
        docs = self.generated(info, source)
        names = skill_names(docs)
        require(set(info['names']).issubset(names), '主干缺少已安装的 Skill，保留原版并核对删除或改名')
        if check:
            require(docs == before and names == info['names'], '本机内容与采用版本不一致')
        else:
            self.verify(info)
            changes = Changes()
            if before != docs:
                changes.link(self.current, snapshot(self.base, docs))
            for name in sorted(set(names) - set(info['names'])):
                if 'antigravity' in self.clients:
                    require(not os.path.lexists(self.config.parent / 'skills' / name),
                            f'反重力已有同名技能，保留现场：{name}')
                for _, folder, key, dest in self.link_groups():
                    link = folder / name
                    require(not os.path.lexists(link), f'已有同名技能，保留现场：{link}')
                    changes.link(link, dest / name)
                    info[key][name] = None
            info['names'] = names
            if info.get('origin') and not local_only:
                # 与采用版本一并落盘。切换失败时原子回滚，下次解锁仍可检查。
                info['last_remote_success'] = time.time()
            changes.file(self.manifest, formatted(info))
            try:
                changes.apply()
                require(self.verify(info) == docs, '切换后读回不一致')
            except Exception:
                changes.rollback()
                raise
        print('已核对', info['target'], len(info['names']), '个 Skill，规则正文',
              len(source['AGENTS.md']), '字节，来源',
              ('安装包初始版本' if info.get('portable') else '迁移快照') if info.get('seed')
              else ('origin/main' if info.get('last_remote') == info.get('applied') and info.get('last_remote') else '本地 main'))

    def restore_shared(self, info, check):
        self.select(info['target'])
        self.verify(info)
        self.verify_backup(info)
        changes = Changes()
        for _, folder, key, _ in self.link_groups():
            for name, source in info[key].items():
                link = folder / name
                changes.pending[link] = changes.read(link), source
        if 'cursor' in self.clients:
            old = changes.read(self.hooks)
            if digest(old[0]) == info['added_hook']:
                new = changes.read(self.backup / self.hooks.name)
            else:
                obj, entries = self.cursor_config(True)
                entries.remove(self.cursor_hook)
                new = (formatted(obj), old[1])
            changes.pending[self.hooks] = old, new
        if 'events_plist' in info:
            for path in (self.events_plist, self.listener):
                changes.pending[path] = changes.read(path), None
        if 'local_plist' in info:
            changes.pending[self.local_plist] = changes.read(self.local_plist), None
        for path in self.dest + [self.command, self.plist]:
            state = changes.read(self.backup / path.name) if path.name in info['original'] else None
            changes.pending[path] = changes.read(path), state
        if info.get('added_config'):
            old = changes.read(self.config)
            if digest(old[0]) == info['added_config']:
                new = changes.read(self.backup / self.config.name)
            else:
                obj = self.ag_config()
                owned = {'path': info['registration'], 'exclude': []}
                require(obj['entries'].count(owned) == 1, '反重力受管条目已修改，保留现场')
                obj['entries'].remove(owned)
                new = (formatted(obj), old[1])
            changes.pending[self.config] = old, new
        if not check:
            try:
                changes.apply()
                archive = Path(mkdtemp(prefix='rollback-', dir=self.base.parent))
                self.base.rename(archive)
            except Exception:
                changes.rollback()
                raise
            print('已恢复接管前的入口，补充规则仍保存在本机，历史快照保存在', archive)

    def install(self, root):
        docs = working_rules(root)
        if self.manifest.exists():
            info = json.loads(self.manifest.read_text())
            require(info['root'] == str(root), '已绑定其他仓库，请先检查')
            self.sync(check=True)
            return
        require(not self.plist.exists() and not self.plist.is_symlink(), '已有同名启动项，保留原文件')
        paths = self.dest + [self.command]
        originals = {}
        for path in paths:
            require(not path.is_symlink(), f'保留已有链接：{path}')
            if path.exists():
                data = path.read_bytes()
                ok = digest(data) == LEGACY if path == self.command else data == docs[path.name]
                require(ok, f'已有独立内容，未覆盖：{path}')
                originals[path.name] = digest(data)
        adopted = main_rules(root)
        require(adopted == docs if adopted else 'AGENTS.md' in originals,
                '首次接入须与本地主干规则一致，迁移前须与现有 Codex 原文一致')
        common = Path(git(root, 'rev-parse', '--git-common-dir').decode().strip())
        common = (root / common).resolve()
        job = dict(Label=LABEL, RunAtLoad=True,
                   ProgramArguments=['/usr/bin/python3', str(self.command)],
                   WatchPaths=[str(common / p) for p in ('refs/heads', 'refs/heads/main', 'packed-refs')],
                   StandardOutPath=str(self.base / 'sync.log'),
                   StandardErrorPath=str(self.base / 'sync.log'))
        plist = plistlib.dumps(job)
        script = SCRIPT.read_bytes()
        version = snapshot(self.base, docs)
        self.plist.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=self.base) as stage:
            for path in paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.name in originals:
                    copied = Path(stage) / path.name
                    shutil.copy2(path, copied)
                    require(digest(copied.read_bytes()) == originals[path.name], '备份期间原文件发生变化')
            os.rename(stage, self.backup)
        info = dict(root=str(root), original=originals, script=digest(script),
                    plist=digest(plist), bootstrap=version.name if adopted is None else None)
        self.manifest.write_text(json.dumps(info, ensure_ascii=False))
        try:
            atomic_link(self.current, version)
            for path in self.dest:
                atomic_link(path, self.current / path.name)
            with TemporaryDirectory(dir=self.command.parent) as d:
                tmp = Path(d) / self.command.name
                tmp.write_bytes(script)
                tmp.chmod(0o700)
                os.replace(tmp, self.command)
            self.plist.write_bytes(plist)
            self.sync(check=True)
        except Exception:
            self.restore_files(info)
            raise

    def enable_skills(self, root):
        info = json.loads(self.manifest.read_text())
        require(info['root'] == str(root), '安装绑定到其他仓库')
        before = self.verify(info)
        self.verify_backup(info)
        docs = main_rules(root, skills=True)
        migrating = docs is None
        if docs is None:
            require(info['bootstrap'] == self.current.resolve().name, '仅首次迁移可使用工作区')
            docs = {**working_rules(root), **runtime(root)}
            require(all(docs[k] == v for k, v in before.items() if '/' not in k),
                    '迁移不得更改原有全局规则')
        names = skill_names(docs)
        originals = info.get('skill_links', {})
        require(not originals or sorted(originals) == names, 'Skill 清单已改变，需要核对安装范围')
        if not originals:
            for name in names:
                path = self.skills / name
                expected = root / ('platforms/.build/codex' if name == 'ai-coding-playbook' else 'skills') / name
                require(path.is_symlink() and os.readlink(path) == str(expected),
                        f'仅接管本仓库已安装的 Skill 链接，保留现场：{path}')
                originals[name] = str(expected)
        version = snapshot(self.base, docs)
        old_script = self.command.read_bytes()
        old_info = self.manifest.read_bytes()
        old_version = os.readlink(self.current)
        script = SCRIPT.read_bytes()
        new_info = dict(info, skill_links=originals, script=digest(script),
                        bootstrap=version.name if migrating else None)
        changed = {}
        self.verify(info)
        try:
            atomic_link(self.current, version)
            if 'skill_links' not in info:
                for name, source in originals.items():
                    path = self.skills / name
                    require(os.readlink(path) == source, f'链接已变化：{path}')
                    atomic_link(path, self.current / 'playbook/skills' / name)
                    changed[path] = source
            replace_file(self.command, script, 0o700)
            replace_file(self.manifest, json.dumps(new_info, ensure_ascii=False).encode(), 0o600)
            self.sync(check=True)
        except Exception:
            for path, source in changed.items():
                atomic_link(path, source)
            atomic_link(self.current, old_version)
            replace_file(self.command, old_script, 0o700)
            replace_file(self.manifest, old_info, 0o600)
            raise
        print('已接入', len(names), '个 Skill 和配套工作流')

    def verify(self, info):
        if info.get('format') == 3:
            self.select(info['target'])
            if 'cursor' in self.clients:
                self.cursor_config(True)
            for _, folder, key, dest in self.link_groups():
                require(sorted(info[key]) == info['names'], f'Skill 登记不全：{folder}')
                for name in info[key]:
                    link = folder / name
                    require(link.is_symlink() and os.readlink(link) == str(dest / name),
                            f'Skill 入口有独立改动：{link}')
            if 'codex' in self.clients:
                override = self.skills.parent / 'AGENTS.override.md'
                require(not override.exists() or not override.read_bytes().strip(),
                        'AGENTS.override.md 正在覆盖共享规则')
            if 'registration' in info:
                path, update = self.registration(info, info['names'])
                require(update is None and path == info['registration'], '反重力技能登记已改变')
        installed = [(self.command, 'script'), (self.plist, 'plist')]
        if 'local_plist' in info:
            installed.append((self.local_plist, 'local_plist'))
        if 'events_plist' in info:
            installed.extend([(self.events_plist, 'events_plist'), (self.listener, 'listener')])
            require(os.access(self.listener, os.X_OK), '事件监听器无法执行，请核对权限')
        for path, key in installed:
            require(not path.is_symlink() and digest(path.read_bytes()) == info[key],
                    f'本机安装文件有独立改动：{path}')
        for path in self.dest:
            require(path.is_symlink() and os.readlink(path) == str(self.current / path.name),
                    f'全局入口有独立改动，未覆盖：{path}')
        current = Path(os.readlink(self.current))
        for name in (() if info.get('format') == 3 else info.get('skill_links', {})):
            link = self.skills / name
            require(link.is_symlink() and os.readlink(link) == str(self.current / 'playbook/skills' / name),
                    f'Skill 入口有独立改动：{link}')
        require(current.parent == self.base and not current.is_symlink(), '快照目录异常')
        docs = read_version(current)
        require(current.name == version_key(docs),
                '检测到全局规则被单独修改，保留现场，请先对比原文')
        return docs

    def on_event(self, event):
        # CLI 已取得与登录、手动和本地更新共用的 sync.lock，排队事件重新读最新结果。
        info = json.loads(self.manifest.read_text())
        require('events_plist' in info and info.get('origin'), '尚未启用事件同步')
        elapsed = time.time() - info.get('last_remote_success', 0)
        print(time.strftime('%Y-%m-%d %H:%M:%S'), event, end=' ', flush=True)
        if 0 <= elapsed < EVENT_WINDOW:
            print('近期已成功检查，跳过重复事件')
            return
        print('检查远端 main', flush=True)
        self.sync_shared(info, check=False)

    def sync(self, check=False, local_only=False):
        info = json.loads(self.manifest.read_text())
        if info.get('format') == 3:
            return self.sync_shared(info, check, local_only)
        before = self.verify(info)
        skills = info.get('skill_links')
        docs = main_rules(Path(info['root']), skills=bool(skills))
        if docs is None:
            require(Path(os.readlink(self.current)).name == info['bootstrap'],
                    '本地 main 缺少规则，保留上次版本')
            print('已核对迁移快照，本地 main 尚未包含 rules/', len(skills or {}), '个受管 Skill')
            return
        if skills:
            names = skill_names(docs)
            require(names == sorted(skills), 'Skill 清单已改变，保留原版并核对安装范围')
        if docs != before:
            require(not check, '全局规则与本地主干不一致')
            previous = os.readlink(self.current)
            target = snapshot(self.base, docs)
            self.verify(info)
            atomic_link(self.current, target)
            try:
                require(self.verify(info) == docs, '切换后读回不一致')
            except Exception:
                atomic_link(self.current, previous)
                raise
            print('已切换两个平台的规则')
        print('本地 main 与两个平台一致，正文', len(docs['AGENTS.md']), '字节')

    def verify_backup(self, info):
        for name, expected in info['original'].items():
            require(digest((self.backup / name).read_bytes()) == expected, '原始备份校验失败')

    def restore_files(self, info):
        self.verify_backup(info)
        for name, source in info.get('skill_links', {}).items():
            atomic_link(self.skills / name, source)
        for path in self.dest + [self.command, self.plist]:
            if path.name in info['original']:
                with TemporaryDirectory(dir=path.parent) as d:
                    tmp = Path(d) / path.name
                    shutil.copy2(self.backup / path.name, tmp)
                    os.replace(tmp, path)
            else:
                path.unlink(missing_ok=True)
        archive = Path(mkdtemp(prefix='rollback-', dir=self.base.parent))
        self.base.rename(archive)
        print('已还原，历史快照保存在', archive)

    def restore(self, check=False):
        info = json.loads(self.manifest.read_text())
        if info.get('format') == 3:
            return self.restore_shared(info, check)
        self.verify(info)
        if check:
            self.verify_backup(info)
        else:
            self.restore_files(info)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--validate', action='store_true', help='仅检查工作区源文件')
    options.add_argument('--with-skills', action='store_true', help='接入本仓库已安装的 Skill')
    options.add_argument('--install', action='store_true', help='由 install-rules.sh 调用')
    options.add_argument('--verify-install', action='store_true', help='还原前检查本机安装和备份')
    options.add_argument('--restore', action='store_true', help='由 install-rules.sh 调用')
    options.add_argument('--event', choices=('wake', 'unlock', 'wake+unlock'), help='由会话事件监听器调用')
    options.add_argument('--local-only', action='store_true', help='同步本地 main 和补充规则，不访问远端')
    options.add_argument('--check', action='store_true', help='只读校验当前采用版本与已接入平台')
    options.add_argument('--shared', action='store_true', help='一键安装共享规则和工作流')
    parser.add_argument('--target', choices=tuple(TARGETS))
    parser.add_argument('--follow-origin', action='store_true')
    args = parser.parse_args()
    require(args.shared or not (args.target or args.follow_origin), '安装参数仅限一键安装时使用')
    root = SCRIPT.parent.parent
    if args.validate:
        docs = working_rules(root)
        print('规则源检查通过，正文', len(docs['AGENTS.md']), '字节')
        return
    os.umask(0o077)
    local = Installation(Path.home())
    if args.install or args.shared:
        local.base.mkdir(parents=True, exist_ok=True)
        (local.base / 'sync.lock').touch(exist_ok=True)
    with (local.base / 'sync.lock').open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.shared:
            local.install_shared(root, args.target, args.follow_origin)
        elif args.install or args.with_skills:
            local.install_shared(root)
        elif args.event:
            local.on_event(args.event)
        elif args.restore or args.verify_install:
            local.restore(args.verify_install)
        else:
            local.sync(args.check, args.local_only)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f'规则同步失败：{exc}')
