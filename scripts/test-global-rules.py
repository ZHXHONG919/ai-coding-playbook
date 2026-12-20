#!/usr/bin/env python3
"""独立临时目录覆盖迁移、实际 Git 读取、平台交付与回滚，不加载用户启动项。"""
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import global_rules as rules


ROOT = Path(__file__).resolve().parents[1]


class RulesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / 'Playbook 测试'
        self.root.mkdir()
        self.local = rules.Installation(self.home)
        self.local.base.mkdir(parents=True)
        (self.local.base / 'sync.lock').touch()
        self.codex, self.first, self.second = self.local.dest
        self.codex.parent.mkdir()
        self.first.parent.mkdir(parents=True)
        self.local.command.parent.mkdir(parents=True)
        self.original = b'\n'.join(p.read_bytes() for p in sorted((ROOT / 'rules').glob('*.md')))
        self.codex.write_bytes(self.original)
        self.git('init', '-q', '-b', 'candidate')
        self.commit('initial')
        self.accept()
        shutil.copytree(ROOT / 'rules', self.root / 'rules')
        self.file = self.root / 'rules/04-ui-validation.md'

    def git(self, *args):
        env = {'HOME': str(self.home), 'PATH': os.environ['PATH'], 'GIT_CONFIG_NOSYSTEM': '1'}
        return subprocess.check_output(['/usr/bin/git', '-c', 'user.name=fixture',
                                        '-c', 'user.email=fixture@example.invalid', *args],
                                       cwd=self.root, env=env)

    def commit(self, msg):
        if (self.root / 'rules').exists():
            self.git('add', '--', 'rules')
        self.git('commit', '-qm', msg, '--allow-empty')

    def accept(self):
        self.git('update-ref', 'refs/heads/main', 'HEAD')

    def assert_installed(self, body):
        self.assertEqual(self.codex.read_bytes(), body)
        parts = []
        for path in [self.first, self.second]:
            text = path.read_bytes()
            self.assertTrue(text.startswith(b'---\ntrigger: always_on\n'))
            parts.append(text.split(b'\n', 5)[5])
        self.assertEqual(b''.join(parts), body)
        self.assertEqual(parts[1].splitlines()[0], '## 分支与发布'.encode())

    def prepare_skills(self):
        self.local.install(self.root)
        self.local.skills.mkdir()
        for name in ('ai-coding-playbook', 'react-vite-feature'):
            source = self.root / 'skills' / name
            source.mkdir(parents=True)
            shutil.copy2(ROOT/'skills'/name/'SKILL.md', source)
            if name == 'ai-coding-playbook':
                source = self.root / 'platforms/.build/codex' / name
                source.mkdir(parents=True)
            (self.local.skills / name).symlink_to(source)
        for name in ('AGENTS.md', 'references/stages/review.md', 'scripts/read-plan-context.py',
                     'platforms/codex/overlays/ai-coding-playbook.md',
                     'platforms/cursor/overlays/ai-coding-playbook.md'):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, path)
        self.git('add', 'skills', 'AGENTS.md', 'references', 'scripts', 'platforms/codex', 'platforms/cursor')
        self.entry = self.local.skills / 'ai-coding-playbook/SKILL.md'
        self.react = self.local.skills / 'react-vite-feature/SKILL.md'

    def test_joint_update_and_rollback(self):
        self.prepare_skills()
        original = os.readlink(self.entry.parent)
        self.local.enable_skills(self.root)
        self.assertIn('app goal 进度条', self.entry.read_text())
        self.assertIn('## 使用步骤', self.entry.read_text())
        old = self.react.read_bytes()
        source = self.root / 'skills/react-vite-feature/SKILL.md'
        source.write_bytes(old+b'new version\n')
        self.git('add', 'skills')
        self.commit('skills')
        self.local.sync()
        self.assertEqual(self.react.read_bytes(), old)
        self.accept()
        subprocess.run([self.local.command], env=dict(os.environ, HOME=str(self.home)), check=True)
        self.assertEqual(self.react.read_bytes(), source.read_bytes())
        self.assert_installed(self.original)
        source.unlink()
        self.git('add', 'skills')
        self.commit('remove')
        self.accept()
        with self.assertRaisesRegex(ValueError, '清单'):
            self.local.sync()
        self.assertEqual(self.react.read_bytes(), old+b'new version\n')
        self.local.restore()
        self.assertEqual(original, os.readlink(self.entry.parent))
        self.assertEqual(self.codex.read_bytes(), self.original)

    def test_skill_conflict_and_failed_upgrade(self):
        self.prepare_skills()
        previous = os.readlink(self.local.current)
        with patch.object(self.local, 'sync', side_effect=OSError('read-back')):
            with self.assertRaisesRegex(OSError, 'read-back'):
                self.local.enable_skills(self.root)
        self.assertEqual(os.readlink(self.local.current), previous)
        self.local.sync(check=True)
        self.react.parent.unlink()
        self.react.parent.mkdir()
        self.react.write_text('my skill')
        with self.assertRaisesRegex(ValueError, '保留现场'):
            self.local.enable_skills(self.root)
        self.assertEqual(self.react.read_text(), 'my skill')
        self.assert_installed(self.original)

    def test_skill_drift(self):
        self.prepare_skills()
        self.commit('all')
        self.accept()
        self.local.enable_skills(self.root)
        self.react.write_text('local edit')
        with self.assertRaisesRegex(ValueError, '单独修改'):
            self.local.sync()
        self.assertEqual(self.react.read_text(), 'local edit')

    def team_project(self):
        for name in ('AGENTS.md', 'skills/ai-coding-playbook/SKILL.md',
                     'skills/react-vite-feature/SKILL.md', 'references/stages/review.md',
                     'scripts/read-plan-context.py', 'platforms/codex/overlays/ai-coding-playbook.md',
                     'platforms/cursor/overlays/ai-coding-playbook.md',
                     'install.command', 'scripts/global_rules.py', 'scripts/install-rules.sh', 'scripts/playbook-events.m'):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT/name, path)
        self.git('add', 'skills', 'AGENTS.md', 'references', 'scripts', 'platforms/codex', 'platforms/cursor', 'install.command')
        self.commit('team release')
        self.accept()

    def cursor_rules(self):
        obj = json.loads(self.local.hooks.read_bytes())
        entries = obj['hooks']['sessionStart']
        self.assertEqual(entries.count(self.local.cursor_hook), 1)
        command = self.local.cursor_hook['command']
        self.assertTrue(command.startswith('/bin/cat '))
        return json.loads(subprocess.check_output(['/bin/sh', '-c', command]))['additional_context'].encode()

    def test_cursor_only_and_restore_existing_hooks(self):
        self.team_project()
        self.local.hooks.parent.mkdir()
        original = b'{"version":1,"hooks":{"sessionStart":[{"command":"other"}],"stop":[]}}'
        self.local.hooks.write_bytes(original)
        self.local.install_shared(self.root, 'cursor')
        self.local.install_shared(self.root)
        self.assertEqual(self.cursor_rules(), self.original)
        self.assertIn(b'other', self.local.hooks.read_bytes())
        self.assertFalse(self.local.personal.exists())
        self.assertFalse(self.local.skills.exists())
        self.assertFalse(self.local.config.exists())
        self.assertFalse(self.codex.is_symlink())
        self.assertFalse(self.first.exists())
        self.local.restore()
        self.assertEqual(self.local.hooks.read_bytes(), original)

    def test_cursor_migration_and_isolation(self):
        self.team_project()
        self.local.install_shared(self.root, 'both')
        self.assertFalse(self.local.hooks.exists())
        self.local.personal.write_bytes(b'codex private')
        self.local.sync()
        self.local.cursor_skills.mkdir(parents=True)
        entry = self.local.cursor_skills/'ai-coding-playbook'
        old = self.root/'platforms/.build/cursor'/entry.name
        entry.symlink_to(old)
        react = self.local.cursor_skills/'react-vite-feature'
        react.symlink_to(self.root/'skills'/react.name)
        self.local.install_shared(self.root, 'all')
        self.assertEqual(self.cursor_rules(), self.original)
        self.assertIn(b'codex private', self.codex.read_bytes())
        overlay = self.root/'platforms/cursor/overlays/ai-coding-playbook.md'
        self.assertTrue((entry/'SKILL.md').read_bytes().startswith(overlay.read_bytes()))
        self.assertNotEqual((entry/'SKILL.md').read_bytes(),
                            (self.local.skills/entry.name/'SKILL.md').read_bytes())
        self.assertEqual((react/'SKILL.md').read_bytes(), (self.root/'skills'/react.name/'SKILL.md').read_bytes())
        prior = (entry/'SKILL.md').read_bytes()
        overlay.write_bytes(overlay.read_bytes().replace(b'description: >', b'description: >\n  draft'))
        self.git('add', 'platforms')
        self.file.write_bytes(self.file.read_bytes()+b'- draft\n')
        self.commit('candidate')
        self.local.sync()
        self.assertEqual(self.cursor_rules(), self.original)
        self.assertEqual((entry/'SKILL.md').read_bytes(), prior)
        self.accept()
        self.local.sync(local_only=True)
        self.assertIn(b'- draft', self.cursor_rules())
        self.assertTrue((entry/'SKILL.md').read_bytes().startswith(overlay.read_bytes()))
        self.local.restore()
        self.assertEqual(os.readlink(entry), str(old))
        self.assertEqual(os.readlink(react), str(self.root/'skills'/react.name))
        self.assertFalse(self.local.hooks.exists())

    def test_cursor_conflict_and_failed_activation(self):
        self.team_project()
        self.local.install_shared(self.root, 'both')
        version = self.local.current.resolve()
        self.local.cursor_skills.mkdir(parents=True)
        self.local.hooks.write_text('invalid')
        with self.assertRaises(ValueError):
            self.local.install_shared(self.root, 'all')
        self.assertEqual(self.local.hooks.read_text(), 'invalid')
        self.local.hooks.unlink()
        conflict = self.local.cursor_skills/'react-vite-feature'
        conflict.mkdir()
        with self.assertRaisesRegex(ValueError, '同名'):
            self.local.install_shared(self.root, 'all')
        self.assertTrue(conflict.is_dir())
        conflict.rmdir()
        with patch.object(self.local, 'sync', side_effect=OSError('readback')):
            with self.assertRaises(OSError):
                self.local.install_shared(self.root, 'all')
        self.assertEqual(self.local.current.resolve(), version)
        self.assertFalse(self.local.hooks.exists())
        self.assertFalse(os.path.lexists(conflict))
        self.local.sync(check=True)

    def test_cursor_hook_drift_and_later_edits(self):
        self.team_project()
        self.local.install_shared(self.root)
        obj = json.loads(self.local.hooks.read_bytes())
        entries = obj['hooks']['sessionStart']
        entries.append({'command':'another'})
        entries.remove(self.local.cursor_hook)
        self.local.hooks.write_bytes(rules.formatted(obj))
        with self.assertRaisesRegex(ValueError, 'Cursor'):
            self.local.sync()
        entries.append(self.local.cursor_hook)
        self.local.hooks.write_bytes(rules.formatted(obj))
        self.local.restore()
        self.assertEqual(json.loads(self.local.hooks.read_bytes())['hooks']['sessionStart'],
                         [{'command':'another'}])

    def test_shared_clean_install_and_remove(self):
        self.team_project()
        self.codex.unlink()
        self.local.install_shared(self.root)
        self.assert_installed(self.original)
        entry = self.local.skills/'ai-coding-playbook/SKILL.md'
        self.assertIn('app goal 进度条', entry.read_text())
        self.assertIn(str(self.local.current/'playbook/skills'),self.local.config.read_text())
        self.local.install_shared(self.root)
        self.local.restore()
        for p in [*self.local.dest, self.local.command, self.local.config, entry.parent]:
            self.assertFalse(os.path.lexists(p), str(p))

    def test_shared_local_rules_and_existing_config(self):
        self.team_project()
        self.codex.write_bytes(b'# My original\n')
        other = self.first.parent/'work.md'
        other.write_text('user')
        config = b'{"theme":true, "entries":[{"path":"/user/extra"}]}'
        self.local.config.write_bytes(config)
        self.local.install_shared(self.root)
        self.assertTrue(self.codex.read_bytes().endswith(b'# My original\n'))
        self.assertEqual(self.local.personal.read_bytes(), b'# My original\n')
        self.assertNotIn(b'My original', self.first.read_bytes()+self.second.read_bytes())
        self.local.personal.write_bytes(b'personal change')
        self.local.sync()
        self.local.install_shared(self.root)
        self.assertEqual(self.codex.read_bytes().count(b'personal change'), 1)
        self.assertIn(b'/user/extra', self.local.config.read_bytes())
        self.local.restore()
        self.assertEqual(self.local.config.read_bytes(), config)
        self.assertEqual(self.codex.read_bytes(), b'# My original\n')
        self.assertEqual(self.local.personal.read_bytes(), b'personal change')
        self.assertEqual(other.read_text(), 'user')

    def test_shared_codex_only(self):
        self.team_project()
        self.local.config.write_bytes(b'leave me')
        self.local.install_shared(self.root, 'codex')
        self.local.sync(check=True)
        self.assertTrue(self.codex.is_symlink())
        self.assertEqual(self.local.config.read_bytes(), b'leave me')
        self.assertFalse(self.first.exists())
        self.local.restore()
        self.assertEqual(self.local.config.read_bytes(), b'leave me')

    def test_shared_ag_only_preserves_later_config(self):
        self.team_project()
        self.codex.write_text('local codex')
        self.local.install_shared(self.root, 'antigravity')
        self.assertFalse(self.local.skills.exists())
        self.assertFalse(self.local.personal.exists())
        self.assertEqual(self.codex.read_text(), 'local codex')
        self.assertTrue(self.first.is_symlink())
        cfg = self.local.ag_config()
        cfg['entries'].append({'path':'/new'})
        self.local.config.write_bytes(rules.formatted(cfg))
        self.local.restore()
        self.assertEqual(self.local.ag_config(), {'entries':[{'path':'/new'}]})
        self.assertEqual(self.codex.read_text(),'local codex')

    def test_shared_upgrade_without_published_main(self):
        self.prepare_skills()
        self.local.enable_skills(self.root)
        self.local.config.write_bytes(rules.formatted({'entries':[{'path':str(self.local.skills)}]}))
        previous = self.local.config.read_bytes()
        self.local.install_shared(self.root)
        self.assert_installed(self.original)
        self.assertEqual(self.local.config.read_bytes(), previous)
        self.file.write_bytes(self.file.read_bytes()+b'- draft\n')
        self.commit('candidate')
        self.local.sync()
        self.assert_installed(self.original)
        self.accept()
        self.local.sync()
        self.assertIn(b'- draft', self.second.read_bytes())
        self.local.restore()
        self.assertEqual(self.codex.read_bytes(), self.original)
        self.assertEqual(self.local.config.read_bytes(), previous)

    def test_shared_preflight_and_failed_activation(self):
        self.team_project()
        self.local.config.write_text('invalid')
        with self.assertRaises(ValueError):
            self.local.install_shared(self.root)
        self.assertEqual(self.local.config.read_text(),'invalid')
        self.local.config.write_text('{}')
        with patch.object(self.local, 'sync', side_effect=OSError('readback')):
            with self.assertRaises(OSError):
                self.local.install_shared(self.root)
        self.assertEqual(self.local.config.read_text(),'{}')
        self.assertFalse(self.local.manifest.exists())
        self.assertFalse(self.codex.is_symlink())
        self.assertEqual(self.codex.read_bytes(), self.original)
        existing = self.local.skills/'react-vite-feature'
        existing.mkdir(parents=True)
        (existing/'SKILL.md').write_text('mine')
        with self.assertRaisesRegex(ValueError, '同名'):
            self.local.install_shared(self.root)
        self.assertEqual((existing/'SKILL.md').read_text(),'mine')
        self.assertFalse(self.codex.is_symlink())

    def test_event_listener_combines_notifications(self):
        self.team_project()
        remote = self.home/'remote.git'
        self.git('clone', '--bare', '.', str(remote))
        self.git('remote', 'add', 'origin', str(remote))
        self.local.install_shared(self.root)
        self.file.write_bytes(self.file.read_bytes()+b'- wake release\n')
        skill = Path('react-vite-feature/SKILL.md')
        updated = (self.root/'skills'/skill).read_bytes()+b'\nUpdated on wake\n'
        (self.root/'skills'/skill).write_bytes(updated)
        self.git('add', 'skills')
        self.commit('wake release')
        self.git('push', 'origin', 'HEAD:main')
        runner = self.home/'test-events'
        subprocess.run(['/usr/bin/clang', '-fobjc-arc', '-framework', 'AppKit',
                        str(ROOT/'scripts/test-playbook-events.m'), '-o', str(runner)], check=True)
        recorders = []
        for name in ['wake', 'unlock']:
            script = self.home/(name+'.py')
            script.write_text('import sys\nprint("received", *sys.argv[1:])\n')
            recorders.append(script)
        result = subprocess.run([runner, *recorders, self.local.command], check=True,
                                env=dict(os.environ, HOME=str(self.home)), capture_output=True,
                                text=True, timeout=25)
        self.assertEqual(result.stdout.count('received --event wake\n'), 1, result)
        self.assertEqual(result.stdout.count('received --event unlock\n'), 1, result)
        self.assertEqual(result.stdout.count('wake+unlock'), 1, result)
        self.assertIn('wake+unlock 检查远端 main', result.stdout)
        self.assertIn(b'wake release', self.cursor_rules())
        self.assert_installed(self.cursor_rules())
        registered = Path(json.loads(self.local.config.read_text())['entries'][0]['path'])
        for folder in (self.local.skills, self.local.cursor_skills, registered):
            self.assertEqual((folder/skill).read_bytes(), updated)
        self.local.sync(check=True)

    def test_event_lock_and_success_window(self):
        self.team_project()
        self.git('remote', 'add', 'origin', str(self.root))
        self.local.install_shared(self.root)
        env = dict(os.environ, HOME=str(self.home))
        processes = [subprocess.Popen([self.local.command, '--event', event], env=env,
                                      stdout=subprocess.PIPE, text=True) for event in ('wake', 'unlock')]
        output = ''.join(p.communicate(timeout=20)[0] for p in processes)
        self.assertEqual([p.returncode for p in processes], [0, 0])
        self.assertEqual(output.count('检查远端 main'), 1)
        self.assertEqual(output.count('跳过重复事件'), 1)
        last = json.loads(self.local.manifest.read_text())['last_remote_success']
        with patch.object(self.local, 'source', wraps=self.local.source) as read:
            with patch('global_rules.time.time', return_value=last+59):
                self.local.on_event('unlock')
                read.assert_not_called()
                self.local.sync(local_only=True)
                self.assertTrue(read.call_args.kwargs['local_only'])
                self.assertEqual(json.loads(self.local.manifest.read_text())['last_remote_success'], last)
            with patch('global_rules.time.time', return_value=last+60):
                self.local.on_event('wake')
                self.assertFalse(read.call_args.kwargs['local_only'])
                self.assertEqual(read.call_count, 2)
                self.local.sync()
                self.assertEqual(read.call_count, 3)
                self.assertTrue(read.call_args.kwargs['refresh'])

    def test_event_failure_and_recovery(self):
        self.team_project()
        self.git('remote', 'add', 'origin', str(self.root))
        self.local.install_shared(self.root)
        before = self.local.manifest.read_bytes()
        self.git('remote', 'set-url', 'origin', str(self.home/'offline'))
        with self.assertRaisesRegex(ValueError, 'origin'):
            self.local.on_event('wake')
        self.assertEqual(self.local.manifest.read_bytes(), before)
        self.assert_installed(self.original)
        self.git('remote', 'set-url', 'origin', str(self.root))
        self.local.on_event('unlock')
        self.assertIn('last_remote_success', json.loads(self.local.manifest.read_text()))
        self.local.listener.write_bytes(b'modified')
        with self.assertRaisesRegex(ValueError, '独立改动'):
            self.local.sync(check=True)

    def test_event_install_and_rollback(self):
        self.team_project()
        self.local.install_shared(self.root)
        self.assertFalse(self.local.listener.exists())
        self.assertFalse(self.local.events_plist.exists())
        self.git('remote', 'add', 'origin', str(self.root))
        self.local.events_plist.write_bytes(b'independent job')
        with self.assertRaisesRegex(ValueError, '已有同名'):
            self.local.install_shared(self.root)
        self.assertEqual(self.local.events_plist.read_bytes(), b'independent job')
        self.local.events_plist.unlink()
        original = subprocess.run
        def no_compiler(argv, **opts):
            if argv[0] == '/usr/bin/clang':
                raise FileNotFoundError('clang')
            return original(argv, **opts)
        with patch('global_rules.subprocess.run', side_effect=no_compiler):
            with self.assertRaisesRegex(FileNotFoundError, 'clang'):
                self.local.install_shared(self.root)
        self.local.sync(check=True)
        with patch.object(self.local, 'sync', side_effect=OSError('readback')):
            with self.assertRaises(OSError):
                self.local.install_shared(self.root)
        self.assertFalse(self.local.listener.exists())
        self.assertFalse(self.local.events_plist.exists())
        self.local.sync(check=True)
        self.local.install_shared(self.root)
        self.assert_sync_jobs()
        self.local.restore()
        self.assertFalse(self.local.events_plist.exists())
        self.assertFalse(self.local.listener.exists())

    def assert_sync_jobs(self, local=True):
        listener = plistlib.loads(self.local.events_plist.read_bytes())
        self.assertEqual(listener['ProgramArguments'], [str(self.local.listener), str(self.local.command)])
        self.assertTrue(listener['KeepAlive'])
        self.assertTrue(os.access(self.local.listener, os.X_OK))
        for key in ('StartInterval', 'StartCalendarInterval', 'WatchPaths'):
            self.assertNotIn(key, listener)
        job = plistlib.loads(self.local.plist.read_bytes())
        self.assertIs(job['RunAtLoad'], True)
        self.assertNotIn('WatchPaths', job)
        self.assertNotIn('--local-only', job['ProgramArguments'])
        for key in ('StartInterval', 'StartCalendarInterval', 'KeepAlive'):
            self.assertNotIn(key, job)
        self.assertEqual(self.local.local_plist.exists(), local)
        if local:
            watcher = plistlib.loads(self.local.local_plist.read_bytes())
            self.assertFalse(watcher['RunAtLoad'])
            self.assertTrue(watcher['WatchPaths'])
            self.assertEqual(watcher['ProgramArguments'][-1], '--local-only')
            self.assertNotIn('StartInterval', watcher)

    def test_login_local_and_manual_are_independent(self):
        self.team_project()
        remote = self.home/'remote.git'
        self.git('clone','--bare','.',str(remote))
        self.git('remote','add','origin',str(remote))
        self.local.install_shared(self.root)
        self.assert_sync_jobs()
        watcher = plistlib.loads(self.local.local_plist.read_bytes())
        self.assertIn(str(self.root/'.git/refs/heads/main'),watcher['WatchPaths'])
        self.assertIn(str(self.local.personal),watcher['WatchPaths'])
        env = dict(os.environ, HOME=str(self.home))
        def trigger(path):
            job = plistlib.loads(path.read_bytes())
            subprocess.run(job['ProgramArguments'],env=env,check=True)
        self.file.write_bytes(self.file.read_bytes()+b'- login release\n')
        self.commit('remote update')
        self.git('push','origin','HEAD:main')
        trigger(self.local.plist)
        self.assertIn(b'login release', self.codex.read_bytes())
        self.assertIn(b'login release', self.cursor_rules())
        self.local.personal.write_bytes(b'local addition')
        trigger(self.local.local_plist)
        self.assertTrue(self.codex.read_bytes().endswith(b'local addition'))
        self.assertIn(b'login release',self.second.read_bytes())
        self.file.write_bytes(self.file.read_bytes()+b'- local release\n')
        self.commit('local update')
        self.accept()
        self.git('remote','set-url','origin',str(self.home/'unavailable'))
        trigger(self.local.local_plist)
        self.assertIn(b'local release',self.codex.read_bytes())
        self.assertIn(b'local release', self.cursor_rules())
        self.local.sync(check=True)
        self.git('remote','set-url','origin',str(remote))
        self.local.sync()
        self.assertIn(b'local release',self.second.read_bytes())
        self.file.write_bytes(self.file.read_bytes()+b'- manual release\n')
        self.commit('manual update')
        self.git('push','origin','HEAD:main')
        trigger(self.local.local_plist)
        self.assertNotIn(b'manual release',self.codex.read_bytes())
        self.local.sync()
        self.assertIn(b'manual release',self.codex.read_bytes())
        self.assertIn(b'manual release', self.cursor_rules())
        self.local.restore()
        self.assertFalse(self.local.local_plist.exists())

    def test_remote_and_local_diverge(self):
        self.team_project()
        self.git('remote','add','origin',str(self.root))
        self.local.install_shared(self.root)
        self.local.sync()
        previous = self.git('rev-parse','main').decode().strip()
        self.file.write_bytes(self.file.read_bytes()+b'- first\n')
        self.commit('first')
        self.accept()
        self.local.sync(local_only=True)
        self.git('switch','-q','-c','other',previous)
        self.file.write_bytes(self.file.read_bytes()+b'- divergent\n')
        self.commit('divergent')
        self.accept()
        with self.assertRaisesRegex(ValueError, '分叉'):
            self.local.sync(local_only=True)
        self.assertIn(b'- first',self.second.read_bytes())
        self.assertNotIn(b'- divergent',self.second.read_bytes())

    def test_upgrade_scheduled_job(self):
        import json
        self.team_project()
        self.git('remote','add','origin',str(self.root))
        self.local.install_shared(self.root)
        info = json.loads(self.local.manifest.read_bytes())
        old = plistlib.loads(self.local.plist.read_bytes())
        # 上一代安装没有事件监听器。
        self.local.listener.unlink()
        self.local.events_plist.unlink()
        for key in ('events_plist', 'listener', 'listener_source'):
            info.pop(key)
        old.update(StartInterval=300,WatchPaths=[str(self.local.personal)])
        self.local.plist.write_bytes(plistlib.dumps(old))
        info['plist']=rules.digest(self.local.plist.read_bytes())
        self.local.local_plist.unlink()
        info.pop('local_plist')
        self.local.manifest.write_bytes(rules.formatted(info))
        self.local.install_shared(self.root)
        self.local.install_shared(self.root)
        self.assert_sync_jobs()
        self.assert_installed(self.original)
        self.local.restore()
        self.assertFalse(self.local.plist.exists())
        self.assertFalse(self.local.local_plist.exists())

    def test_bundle_bootstrap_and_cli(self):
        import json, runpy, zipfile
        self.team_project()
        origin = 'https://github.com/example/playbook.git'
        self.git('remote','add','origin',origin)
        (self.root/'docs').mkdir()
        shutil.copy2(ROOT/'docs/global-rules.md',self.root/'docs')
        self.git('add','docs')
        self.commit('docs')
        self.accept()
        build = runpy.run_path(str(ROOT/'scripts/package-playbook.py'))['build']
        output = self.home/'Playbook.zip'
        build(self.root, output)
        with zipfile.ZipFile(output) as archive:
            self.assertNotIn('Playbook/.git/config', archive.namelist())
            archive.extractall(self.home)
        package = self.home/'Playbook'
        self.codex.unlink()
        env = dict(os.environ, HOME=str(self.home))
        def run(*args):
            return subprocess.run(['/usr/bin/python3',str(package/'scripts/global_rules.py'),*args],
                                  check=True, capture_output=True, env=env)
        run('--shared')
        run('--check')
        self.assert_installed(self.original)
        info = json.loads(self.local.manifest.read_bytes())
        self.assertEqual(info['portable'],origin)
        self.assertEqual(self.cursor_rules(), self.original)
        self.assert_sync_jobs()
        # 用本地 Git 替换网络传输，核实接收者从初装快照切换到新 main。
        self.file.write_bytes(self.file.read_bytes()+b'- new team release\n')
        self.commit('published')
        self.accept()
        env.update(GIT_CONFIG_COUNT='1',GIT_CONFIG_KEY_0='url.'+str(self.root)+'.insteadOf',
                   GIT_CONFIG_VALUE_0=origin)
        # 来源校验应拒绝任何 URL 替换。另用本地来源验证更新。
        blocked=subprocess.run([self.local.command],env=env,capture_output=True)
        self.assertNotEqual(blocked.returncode,0)
        self.assert_installed(self.original)
        env.pop('GIT_CONFIG_COUNT')
        self.git('-C',info['root'],'remote','set-url','origin',str(self.root))
        info['origin']=rules.digest((str(self.root)+'\n').encode())
        self.local.manifest.write_bytes(rules.formatted(info))
        subprocess.run([self.local.command],env=env,check=True)
        self.assertIn(b'new team release',self.first.read_bytes()+self.second.read_bytes())
        run('--check')
        run('--restore')
        self.assertFalse(os.path.lexists(self.codex))
        run('--shared','--target','antigravity')
        self.assert_sync_jobs(local=False)
        run('--restore')
        run('--shared', '--target', 'both')
        self.git('remote','set-url','origin','https://github.com/other/repo.git')
        with self.assertRaisesRegex(ValueError, '来源不一致'):
            self.local.install_shared(self.root, 'all')
        self.git('remote','set-url','origin',origin)
        self.local.install_shared(self.root, 'all')
        self.assertNotIn('portable', json.loads(self.local.manifest.read_bytes()))
        self.assertIn(b'new team release', self.cursor_rules())
        self.assert_sync_jobs()
        self.local.restore()

    def test_shared_new_skill_and_conflict(self):
        self.team_project()
        self.local.install_shared(self.root)
        source = self.root/'skills'/'example-skill'
        source.mkdir()
        (source/'SKILL.md').write_text('---\nname: example-skill\ndescription: local sample\n---\nbody\n')
        self.git('add','skills')
        self.file.write_bytes(self.file.read_bytes()+b'- joint update\n')
        self.commit('add skill')
        self.accept()
        path = self.local.skills/'example-skill'
        path.mkdir()
        with self.assertRaisesRegex(ValueError,'同名'):
            self.local.sync()
        self.assert_installed(self.original)
        self.assertTrue(path.is_dir())
        path.rmdir()
        self.local.sync()
        self.assertTrue(path.is_symlink())
        self.assertTrue((self.local.cursor_skills/path.name/'SKILL.md').is_file())
        self.assertEqual((source/'SKILL.md').read_bytes(), (path/'SKILL.md').read_bytes())
        self.assertIn(b'joint update', self.codex.read_bytes())
        self.local.sync(check=True)
        (source/'SKILL.md').unlink()
        self.git('add','skills')
        self.commit('removed')
        self.accept()
        with self.assertRaisesRegex(ValueError,'缺少'):
            self.local.sync()
        self.assertTrue((path/'SKILL.md').exists())
        self.local.restore()
        self.assertFalse(os.path.lexists(path))

    def test_shared_origin_opt_in(self):
        self.team_project()
        remote = self.home/'remote.git'
        self.git('clone','--bare','.',str(remote))
        self.git('remote','add','origin',str(remote))
        self.local.install_shared(self.root,follow=True)
        self.assert_sync_jobs()
        self.local.sync()
        start = self.git('rev-parse','main')
        self.file.write_bytes(self.file.read_bytes()+b'- remote release\n')
        self.commit('remote update')
        self.git('push','origin','HEAD:main')
        self.local.sync()
        self.assertIn(b'remote release',self.codex.read_bytes())
        self.assertEqual(self.git('rev-parse','main'),start)
        self.local.sync(check=True)
        self.git('remote','set-url','origin',str(self.home/'unexpected'))
        with self.assertRaisesRegex(ValueError,'origin'):
            self.local.sync()
        self.assertIn(b'remote release',self.codex.read_bytes())

    def test_migration_and_rollback(self):
        self.local.install(self.root)
        self.assert_installed(self.original)
        job = plistlib.loads(self.local.plist.read_bytes())
        self.assertIn(str(self.root / '.git/refs/heads/main'), job['WatchPaths'])
        self.assertEqual(job['ProgramArguments'][-1], str(self.local.command))
        self.local.install(self.root)
        self.local.restore()
        self.assertFalse(self.codex.is_symlink())
        self.assertEqual(self.codex.read_bytes(), self.original)
        for p in [self.first, self.second, self.local.command, self.local.plist]:
            self.assertFalse(os.path.lexists(p))

    def test_approved_changes_and_candidate_isolation(self):
        self.local.install(self.root)
        self.commit('baseline')
        self.accept()
        marker = b'- new text' * 32 + b'\n'
        self.file.write_bytes(self.file.read_bytes() + marker)
        self.commit('candidate')
        self.local.sync()
        self.assert_installed(self.original)
        self.accept()
        with self.assertRaisesRegex(ValueError, '不一致'):
            self.local.sync(check=True)
        self.assert_installed(self.original)
        env = dict(os.environ, HOME=str(self.home))
        subprocess.run([self.local.command], env=env, check=True)
        self.assert_installed(self.original.replace('\n## 输出表达'.encode(), marker + '\n## 输出表达'.encode()))
        self.local.sync(check=True)

    def test_new_machine_without_bootstrap(self):
        self.codex.unlink()
        with self.assertRaisesRegex(ValueError, '首次接入'):
            self.local.install(self.root)
        self.commit('accepted rules')
        self.accept()
        self.local.install(self.root)
        self.assert_installed(self.original)
        self.local.restore()
        self.assertFalse(os.path.lexists(self.codex))

    def test_preserve_conflicts(self):
        self.second.write_bytes(b'independent')
        with self.assertRaisesRegex(ValueError, '独立内容'):
            self.local.install(self.root)
        self.assertEqual(self.second.read_bytes(), b'independent')
        self.assertFalse(self.codex.is_symlink())
        self.second.unlink()
        self.local.install(self.root)
        self.first.write_bytes(b'edit')
        with self.assertRaisesRegex(ValueError, '单独修改'):
            self.local.sync()
        self.assertEqual(self.first.read_bytes(), b'edit')
        self.assertEqual(self.codex.read_bytes(), self.original)

    def test_replaced_entry_blocks_update(self):
        self.local.install(self.root)
        self.second.unlink()
        self.second.write_bytes(b'independent platform file')
        self.file.write_bytes(self.file.read_bytes() + b'- changed\n')
        self.commit('new version')
        self.accept()
        with self.assertRaisesRegex(ValueError, '入口有独立改动'):
            self.local.sync()
        self.assertEqual(self.second.read_bytes(), b'independent platform file')
        self.assertEqual(self.codex.read_bytes(), self.original)

    def test_legacy_command_and_files_are_restored(self):
        original = b'original local command'
        self.local.command.write_bytes(original)
        self.local.command.chmod(0o700)
        before = rules.working_rules(self.root)
        for path in self.local.dest:
            path.write_bytes(before[path.name])
        with self.assertRaisesRegex(ValueError, '独立内容'):
            self.local.install(self.root)
        with patch.object(rules, 'LEGACY', rules.digest(original)):
            self.local.install(self.root)
        self.local.restore()
        self.assertEqual(self.local.command.read_bytes(), original)
        self.assertTrue(os.access(self.local.command, os.X_OK))
        for path in self.local.dest:
            self.assertFalse(path.is_symlink())
            self.assertEqual(path.read_bytes(), before[path.name])

    def test_incomplete_source_and_limits(self):
        self.local.install(self.root)
        self.file.unlink()
        self.commit('incomplete')
        self.accept()
        with self.assertRaisesRegex(ValueError, '缺失'):
            self.local.sync()
        self.assert_installed(self.original)
        files = {p.name: p.read_bytes() for p in (ROOT / 'rules').glob('*.md')}
        for value in [b'', b'@[a](b)\n', b'\xff\n', files[self.file.name] + b'x'*32769 + b'\n']:
            with self.assertRaises(ValueError):
                rules.render({**files, self.file.name: value})
        small = {name: ('## '+title+'\n- text\n').encode() for name,title in rules.PARTS.items()}
        small[self.file.name] += b'x'*24000 + b'\n'
        with self.assertRaisesRegex(ValueError, '24000'):
            rules.render(small)

    def test_failed_install_restores_originals(self):
        with patch.object(self.local, 'sync', side_effect=OSError('read-back')):
            with self.assertRaisesRegex(OSError, 'read-back'):
                self.local.install(self.root)
        self.assertFalse(self.codex.is_symlink())
        self.assertEqual(self.codex.read_bytes(), self.original)
        self.assertFalse(os.path.lexists(self.second))

    def test_failed_activation_restores_previous_version(self):
        self.local.install(self.root)
        self.file.write_bytes(self.file.read_bytes()+b'- extra\n')
        self.commit('changed')
        self.accept()
        check = self.local.verify
        def fail_on_new(info):
            if self.codex.read_bytes() != self.original:
                raise OSError('failed activation')
            return check(info)
        with patch.object(self.local, 'verify', side_effect=fail_on_new):
            with self.assertRaisesRegex(OSError, 'failed activation'):
                self.local.sync()
        self.assert_installed(self.original)
        self.local.sync()
        self.assertIn(b'- extra', self.codex.read_bytes())


if __name__ == '__main__':
    unittest.main()
