# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from ._paths import APP, BUILD_DESKTOP

# The build CLI is a repository-root module, independent of the runtime source roots.
with patch.object(sys, 'path', [str(APP.parent), *sys.path]):
    from app.build_desktop import build
    from app.build_web_gallery import gallery


class TargetMatrixTests(unittest.TestCase):
    def test_matrix_and_filters(self):
        targets = build.list_targets()
        self.assertEqual(len(targets), 13)
        for os_name in ('windows', 'macos', 'linux'):
            self.assertEqual({(t.distribution, t.variant) for t in build.list_targets(os=os_name)}, {
                ('portable', 'cli'), ('portable', 'gui'), ('installer', 'cli'), ('installer', 'gui'),
            })
        self.assertEqual([t.id for t in build.list_targets(status='supported')], [
            'win-x64-portable-cli', 'win-x64-portable-gui',
        ])
        self.assertEqual([t.id for t in build.list_targets(os='macos', distribution='installer',
                                                           variant='gui', status='skipped')], [
            'macos-installer-gui',
        ])
        stdout = StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(build.main(['list', '--os', 'web']), 0)
        self.assertIn('web-gallery\tweb\tstatic\tgallery\tskipped', stdout.getvalue())
        self.assertIs(build.TARGETS['web-gallery'].assemble, gallery.assemble)

    def test_reservations_report_skip_and_do_not_build(self):
        with TemporaryDirectory() as directory, patch.object(build.subprocess, 'run') as command:
            dist = Path(directory) / 'unused-dist'
            for target in build.list_targets(status='skipped'):
                with self.subTest(target=target.id):
                    stderr = StringIO()
                    hook = Mock(side_effect=AssertionError('reserved hook was executed'))
                    with (patch.dict(build.TARGETS, {target.id: replace(target, assemble=hook)}),
                          redirect_stderr(stderr)):
                        self.assertEqual(build.main(['build', target.id, '--dist-dir', str(dist)]), 2)
                    hook.assert_not_called()
                    self.assertIn(f'SKIPPED {target.id}: {target.skip_reason}', stderr.getvalue())
                    self.assertFalse(dist.exists())
            command.assert_not_called()


class WindowsPortableTests(unittest.TestCase):
    def test_packaging_command_and_zip_layout(self):
        for variant, spec_name, hook_name in (
            ('cli', 'iControllerCLI.spec', 'host_cli.py'),
            ('gui', 'iControllerGUI.spec', 'host_gui.py'),
        ):
            with self.subTest(variant=variant), TemporaryDirectory() as directory:
                target = build.TARGETS[f'win-x64-portable-{variant}']
                root = Path(directory)
                frontend = root / 'index.html'
                frontend.write_text('test frontend', encoding='utf-8')
                dist = root / 'dist'
                tag = 'v1.2.3'
                folder = f'icontroller-{tag}-portable-win-x64-{variant}'
                spec_path = BUILD_DESKTOP / 'spec' / spec_name
                self.assertEqual(target.spec, spec_name)
                self.assertIn(f"runtime_hooks=[str(BUILD_DESKTOP / 'hooks' / '{hook_name}')]",
                              spec_path.read_text(encoding='utf-8'))

                def fake_pyinstaller(command, *, cwd, check):
                    scratch = Path(command[4]).parent
                    self.assertEqual(scratch.parent, dist)
                    bundle = scratch / 'bundle'
                    self.assertEqual(command, [sys.executable, '-m', 'PyInstaller',
                                               '--distpath', str(bundle), '--workpath', str(scratch / 'work'),
                                               str(spec_path)])
                    self.assertEqual(cwd, BUILD_DESKTOP)
                    self.assertTrue(check)
                    if variant == 'cli':
                        bundle.mkdir()
                        (bundle / 'iController.exe').write_bytes(b'cli exe')
                    else:
                        assets = bundle / 'iController' / '_internal' / 'icontroller_desktop' / 'assets'
                        assets.mkdir(parents=True)
                        (assets / '256a.ico').write_bytes(b'icon')
                        (bundle / 'iController' / 'iController.exe').write_bytes(b'gui exe')

                stdout = StringIO()
                with (patch.object(build, 'FRONTEND_INDEX', frontend),
                      patch.object(build.sysconfig, 'get_platform', return_value='win-amd64'),
                      patch.object(build.subprocess, 'run', side_effect=fake_pyinstaller) as run,
                      redirect_stdout(stdout)):
                    self.assertEqual(build.main(['build', target.id, '--tag', tag, '--dist-dir', str(dist)]), 0)
                    run.assert_called_once()

                artifact = dist / f'{folder}.zip'
                self.assertEqual(stdout.getvalue().strip(), str(artifact))
                self.assertEqual(list(dist.iterdir()), [artifact])
                with ZipFile(artifact) as archive:
                    files = {entry.filename: archive.read(entry) for entry in archive.infolist()
                             if not entry.is_dir()}
                    if variant == 'cli':
                        self.assertEqual(files, {f'{folder}/iController-{tag}-CLI.exe': b'cli exe'})
                    else:
                        self.assertEqual(files, {
                            f'{folder}/iController.exe': b'gui exe',
                            f'{folder}/_internal/icontroller_desktop/assets/256a.ico': b'icon',
                        })

    def test_wrong_host_and_missing_frontend_fail_before_running_pyinstaller(self):
        for platform, reason in [('linux-x86_64', 'x64 Windows'),
                                 ('win-amd64', 'Build the frontend first')]:
            with self.subTest(platform=platform), TemporaryDirectory() as directory:
                root = Path(directory)
                dist = root / 'dist'
                stderr = StringIO()
                with (patch.object(build, 'FRONTEND_INDEX', root / 'missing.html'),
                      patch.object(build.sysconfig, 'get_platform', return_value=platform),
                      patch.object(build.subprocess, 'run') as command, redirect_stderr(stderr)):
                    self.assertEqual(build.main(['build', 'win-x64-portable-cli', '--tag', 'v1',
                                                 '--dist-dir', str(dist)]), 1)
                command.assert_not_called()
                self.assertIn(reason, stderr.getvalue())
                self.assertFalse(dist.exists())

    def test_missing_pyinstaller_output_is_not_packaged(self):
        with TemporaryDirectory() as directory:
            dist = Path(directory) / 'dist'
            stderr = StringIO()
            with (patch.object(build, '_prepare_windows'), patch.object(build.subprocess, 'run'),
                  redirect_stderr(stderr)):
                self.assertEqual(build.main(['build', 'win-x64-portable-gui', '--tag', 'v1',
                                             '--dist-dir', str(dist)]), 1)
            self.assertIn('expected executable', stderr.getvalue())
            self.assertEqual(list(dist.iterdir()), [])


class ReleaseWorkflowTests(unittest.TestCase):
    def test_release_workflow_builds_only_supported_windows_portables(self):
        workflow = (APP.parent / '.github/workflows/build-for-release.yml').read_text(encoding='utf-8')
        jobs = re.findall(r'^  ([\w-]+):\n(.*?)(?=^  [\w-]+:\n|\Z)',
                          workflow.split('\njobs:\n', 1)[1], re.MULTILINE | re.DOTALL)
        self.assertEqual({name for name, _ in jobs}, {
            'update-version-number', 'build-windows-x64-cli', 'build-windows-x64-gui',
        })
        calls = dict(jobs)
        self.assertRegex(workflow.split('\njobs:\n', 1)[0],
                         r'(?m)^permissions:\n  contents: write\s*$')
        for job in calls.values():
            self.assertNotRegex(job, r'(?m)^    permissions:')
        supported = [target.id for target in build.list_targets(status='supported')]
        self.assertEqual(re.findall(r'app\.build_desktop\.build build ([\w-]+)', workflow), supported)
        for variant in ('cli', 'gui'):
            job = calls[f'build-windows-x64-{variant}']
            self.assertIn('runs-on: windows-2025', job)
            self.assertIn('pnpm run build', job)
            self.assertIn(f'app.build_desktop.build build win-x64-portable-{variant} --tag "$env:RELEASE_TAG"', job)
            self.assertIn('RELEASE_TAG: ${{ github.event.release.tag_name }}', job)
            self.assertIn('files: app/build_desktop/dist/icontroller-${{ github.event.release.tag_name }}'
                          f'-portable-win-x64-{variant}.zip', job)
        self.assertNotIn('Compress-Archive', workflow)
