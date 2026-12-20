#!/usr/bin/env python3
"""从明确选择的仓库版本构建独立安装包，不复制用户配置或 Git 元数据。"""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from global_rules import SCRIPT, git, main_rules, require, runtime, version_key, working_rules


def build(root, output, candidate=False):
    docs = ({**working_rules(root), **runtime(root)} if candidate else main_rules(root, skills=True))
    require(docs, '请先将已采用规则合入本地 main，或明确使用 --candidate 打包当前候选')
    origin = git(root, 'remote', 'get-url', 'origin').decode().strip()
    require(re.fullmatch(r'https://github\.com/[\w.-]+/[\w.-]+', origin), '请使用不含凭据的 GitHub HTTPS 来源')
    files = ('install.command', 'scripts/install-rules.sh', 'scripts/global_rules.py', 'scripts/playbook-events.m', 'docs/global-rules.md')
    if not candidate:
        for path in files:
            require((root/path).read_bytes() == git(root,'show','refs/heads/main:'+path),
                    '安装程序和本地 main 不一致')
    with ZipFile(output,'x',compression=ZIP_DEFLATED) as package:
        for path in files:
            package.write(root/path, 'Playbook/'+path)
        package.writestr('Playbook/release.json',
                         json.dumps(dict(version=version_key(docs), origin=origin)))
        for name, data in sorted(docs.items()):
            package.writestr('Playbook/release/'+name, data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--candidate',action='store_true')
    args = parser.parse_args()
    build(SCRIPT.parents[1],args.output,args.candidate)
