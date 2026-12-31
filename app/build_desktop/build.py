# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Build targets and release packaging. Run as app.build_desktop.build."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

from app.build_web_gallery import gallery


BUILD_DESKTOP = Path(__file__).resolve().parent
FRONTEND_INDEX = BUILD_DESKTOP.parent / 'frontend' / 'build' / 'index.html'


@dataclass(frozen=True)
class BuildContext:
    tag: str | None
    dist_dir: Path


@dataclass(frozen=True)
class Target:
    id: str
    os: str
    distribution: str
    variant: str
    assemble: Callable[[BuildContext, Target], Path | None]
    spec: str | None = None
    skip_reason: str | None = None

    @property
    def status(self):
        return 'skipped' if self.skip_reason else 'supported'


def _prepare_windows(context):
    if not context.tag or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]*', context.tag):
        raise ValueError('A filename-safe release --tag is required (e.g. v0.8.5).')
    if sysconfig.get_platform() != 'win-amd64':
        raise ValueError('Windows portable targets require an x64 Windows Python interpreter.')
    if not FRONTEND_INDEX.is_file():
        raise ValueError(f'Build the frontend first: missing {FRONTEND_INDEX}')


def _pyinstaller(target, scratch):
    command = [sys.executable, '-m', 'PyInstaller',
               '--distpath', str(scratch / 'bundle'), '--workpath', str(scratch / 'work'),
               str(BUILD_DESKTOP / 'spec' / target.spec)]
    subprocess.run(command, cwd=BUILD_DESKTOP, check=True)
    return scratch / 'bundle'


def _require_exe(path):
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f'PyInstaller did not produce the expected executable: {path}')


def _stage_cli(bundle, folder, tag):
    exe = bundle / 'iController.exe'
    _require_exe(exe)
    folder.mkdir()
    exe.rename(folder / f'iController-{tag}-CLI.exe')


def _stage_gui(bundle, folder, tag):
    app = bundle / 'iController'
    _require_exe(app / 'iController.exe')
    app.rename(folder)


def _windows_portable(context, target, stage):
    _prepare_windows(context)
    folder_name = f'icontroller-{context.tag}-portable-win-x64-{target.variant}'
    context.dist_dir.mkdir(parents=True, exist_ok=True)
    # Build and archive in a fresh directory so stale PyInstaller files cannot enter a release.
    with TemporaryDirectory(prefix='.portable-', dir=context.dist_dir) as temporary:
        scratch = Path(temporary)
        bundle = _pyinstaller(target, scratch)
        stage(bundle, scratch / folder_name, context.tag)
        archive = shutil.make_archive(str(scratch / 'package'), 'zip',
                                      root_dir=scratch, base_dir=folder_name)
        return Path(archive).replace(context.dist_dir / f'{folder_name}.zip')


def _windows_portable_cli(context, target):
    return _windows_portable(context, target, _stage_cli)


def _windows_portable_gui(context, target):
    return _windows_portable(context, target, _stage_gui)


def _reserved(context, target):
    # Replace this hook on the individual target once its platform pipeline is ready.
    return None


TARGETS = {
    target.id: target for target in (
        Target('win-x64-portable-cli', 'windows', 'portable', 'cli',
               _windows_portable_cli, spec='iControllerCLI.spec'),
        Target('win-x64-portable-gui', 'windows', 'portable', 'gui',
               _windows_portable_gui, spec='iControllerGUI.spec'),
        *(Target(f'{prefix}-{distribution}-{variant}', os_name, distribution, variant,
                 _reserved, skip_reason=reason)
          for prefix, os_name, distribution, reason in (
              ('win-x64', 'windows', 'installer', 'Windows installer assembly is not implemented.'),
              ('macos', 'macos', 'portable', 'macOS standalone packaging is not validated or implemented.'),
              ('macos', 'macos', 'installer', 'macOS app/dmg/pkg assembly is not implemented.'),
              ('linux', 'linux', 'portable', 'Linux standalone packaging is not validated or implemented.'),
              ('linux', 'linux', 'installer', 'Linux installer assembly is not implemented.'),
          ) for variant in ('cli', 'gui')),
        Target('web-gallery', 'web', 'static', 'gallery', gallery.assemble,
               skip_reason=gallery.REASON),
    )
}


def list_targets(*, os=None, distribution=None, variant=None, status=None):
    filters = {'os': os, 'distribution': distribution, 'variant': variant, 'status': status}
    return [target for target in TARGETS.values()
            if all(value is None or getattr(target, field) == value for field, value in filters.items())]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    listing = commands.add_parser('list', help='List implemented and reserved targets.')
    for field in ('os', 'distribution', 'variant', 'status'):
        listing.add_argument(f'--{field}', choices=sorted({getattr(t, field) for t in TARGETS.values()}))
    build = commands.add_parser('build', help='Assemble a single target.')
    build.add_argument('target', choices=TARGETS)
    build.add_argument('--tag', help='Release tag, used verbatim in artifact names.')
    build.add_argument('--dist-dir', type=Path, default=BUILD_DESKTOP / 'dist')
    args = parser.parse_args(argv)

    if args.command == 'list':
        for target in list_targets(os=args.os, distribution=args.distribution,
                                   variant=args.variant, status=args.status):
            line = f'{target.id}\t{target.os}\t{target.distribution}\t{target.variant}\t{target.status}'
            print(f'{line}: {target.skip_reason}' if target.skip_reason else line)
        return 0

    target = TARGETS[args.target]
    if target.skip_reason:
        print(f'SKIPPED {target.id}: {target.skip_reason}', file=sys.stderr)
        return 2
    try:
        artifact = target.assemble(BuildContext(args.tag, args.dist_dir.resolve()), target)
        if artifact is None or not artifact.is_file():
            raise ValueError('Assembly produced no artifact.')
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'FAILED {target.id}: {error}', file=sys.stderr)
        return 1
    print(artifact)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
