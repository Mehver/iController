# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Pure-Python tests for shared bind-host, port and IP-list validation."""

import ast
import contextlib
import io
import sys
import types
import unittest
from unittest.mock import Mock, patch


from ._paths import CORE, CORE_UI, source_path

from icontroller_core.application.validation import (
    is_valid_bind_host, is_valid_ipv4, is_valid_listen_port, parse_ip_list,
)


def stub(**values):
    return types.SimpleNamespace(**values)


def load_module(name, relative, deps):
    module = types.ModuleType(name)
    with patch.dict(sys.modules, dict(deps, **{name: module})):
        source = source_path(relative).read_text(encoding='utf-8')
        exec(compile(source, relative, 'exec'), module.__dict__)
    return module


def module_import_sources(relative):
    tree = ast.parse(source_path(relative).read_text(encoding='utf-8'))
    sources = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                sources[alias.asname or alias.name] = node.module
    return sources, tree


class ValidationRuleTests(unittest.TestCase):
    def test_validation_module_has_only_stdlib_imports(self):
        tree = ast.parse((CORE / 'icontroller_core/application/validation.py').read_text(encoding='utf-8'))
        imports = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module)
        self.assertEqual(imports, {'ipaddress'})

    def test_is_valid_ipv4_accepts_trimmed_unicast_ipv4_only(self):
        for value in ('127.0.0.1', '0.0.0.0', ' 192.168.1.50 ', '10.0.0.1'):
            with self.subTest(value=value):
                self.assertTrue(is_valid_ipv4(value))
        for value in ('localhost', '', ' ', '256.0.0.1', '1.2.3', '::1',
                      '2001:db8::1', '224.0.0.1', '239.255.255.255', ' 224.0.0.1 ',
                      'not-an-ip'):
            with self.subTest(value=value):
                self.assertFalse(is_valid_ipv4(value))

    def test_is_valid_bind_host_accepts_localhost_and_unicast_ipv4(self):
        for value in ('localhost', 'LOCALHOST', ' LocalHost ', '127.0.0.1', ' 10.0.0.2 '):
            with self.subTest(value=value):
                self.assertTrue(is_valid_bind_host(value))
        for value in ('', 'localhost.example', '224.0.0.1', '::1', 'not-an-ip'):
            with self.subTest(value=value):
                self.assertFalse(is_valid_bind_host(value))

    def test_parse_ip_list_trims_skips_blanks_and_reports_first_bad_line(self):
        text = ' 127.0.0.1 \n\n localhost \n  ::1\n'
        self.assertEqual(parse_ip_list(text), (['127.0.0.1', 'localhost', '::1'], None))
        self.assertEqual(parse_ip_list('127.0.0.1\n bad line \n999.1.1.1'),
                         (['127.0.0.1'], 'bad line'))
        self.assertEqual(parse_ip_list('LocalHost'), ([], 'LocalHost'))
        self.assertEqual(parse_ip_list(' \n\t\n'), ([], None))

    def test_is_valid_listen_port_boundaries_and_strict_int_type(self):
        for port in (1, 3030, 65534):
            with self.subTest(port=port):
                self.assertTrue(is_valid_listen_port(port))
        for port in (0, 65535, -1, 65536, True, False, '3030', 3030.0, None):
            with self.subTest(port=port):
                self.assertFalse(is_valid_listen_port(port))


class ExistingCallerTests(unittest.TestCase):
    def test_gui_and_runtime_import_shared_validation_instead_of_duplicating_rules(self):
        adapter_sources, _ = module_import_sources('icontroller_desktop/main_page.py')
        self.assertEqual(adapter_sources.get('resolve_host'), 'icontroller_presentation.main_page')
        main_sources, main_tree = module_import_sources('icontroller_presentation/main_page.py')
        self.assertEqual(main_sources.get('is_valid_ipv4'), 'icontroller_core.application.validation')
        self.assertEqual(main_sources.get('is_valid_bind_host'), 'icontroller_core.application.validation')
        main_defs = {node.name for node in main_tree.body if isinstance(node, ast.FunctionDef)}
        self.assertNotIn('is_valid_ipv4', main_defs)
        self.assertNotIn('is_valid_bind_host', main_defs)

        settings_sources, settings_tree = module_import_sources('icontroller_desktop/settings_page.py')
        for name in ('is_valid_bind_host', 'is_valid_listen_port', 'parse_ip_list'):
            self.assertEqual(settings_sources.get(name), 'icontroller_core.application.validation', name)
        settings_defs = {node.name for node in settings_tree.body if isinstance(node, ast.FunctionDef)}
        self.assertNotIn('parse_ip_list', settings_defs)
        settings_cls = next(node for node in settings_tree.body
                            if isinstance(node, ast.ClassDef) and node.name == 'SettingsPage')
        validate = next(node for node in settings_cls.body
                        if isinstance(node, ast.FunctionDef) and node.name == '_validate_reload_candidate')
        called = {node.func.id for node in ast.walk(validate)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        self.assertIn('is_valid_listen_port', called)
        reload_from_file = next(node for node in settings_cls.body
                                if isinstance(node, ast.FunctionDef) and node.name == 'reload_from_file')
        reload_called = {node.func.id for node in ast.walk(reload_from_file)
                         if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        self.assertIn('is_valid_listen_port', reload_called)

        runtime_sources, runtime_tree = module_import_sources('icontroller_core/server_runtime.py')
        self.assertEqual(runtime_sources.get('is_valid_listen_port'), 'icontroller_core.application.validation')

    def test_settings_reload_validation_uses_shared_rules_and_preserves_error_messages(self):
        tree = ast.parse((CORE_UI / 'icontroller_desktop/settings_page.py').read_text(encoding='utf-8'))
        settings_cls = next(node for node in tree.body
                            if isinstance(node, ast.ClassDef) and node.name == 'SettingsPage')
        method = next(node for node in settings_cls.body
                      if isinstance(node, ast.FunctionDef) and node.name == '_validate_reload_candidate')
        namespace = {
            'tr': lambda zh, en: en,
            'is_valid_bind_host': is_valid_bind_host,
            'is_valid_listen_port': is_valid_listen_port,
            'parse_ip_list': parse_ip_list,
        }
        exec(compile(ast.Module(body=[method], type_ignores=[]), 'settings_validation', 'exec'), namespace)
        validate = namespace['_validate_reload_candidate']

        def candidate(host='127.0.0.1', port=3030, blacklist=('127.0.0.1',), whitelist=('localhost',)):
            return {'HttpServer': {'HOST': host, 'PORT': port,
                                   'IP_BLACKLIST': list(blacklist), 'IP_WHITELIST': list(whitelist)}}

        validate(None, candidate())
        validate(None, candidate(host=' localhost ', port=1, blacklist=(), whitelist=()))
        validate(None, candidate(port=65534))

        for port in (0, 65535, True, '3030'):
            with self.subTest(port=port), self.assertRaisesRegex(
                    ValueError, r'PORT must be an integer from 1 to 65534\.'):
                validate(None, candidate(port=port))
        with self.assertRaisesRegex(ValueError, 'HOST must be localhost or a valid IPv4 address'):
            validate(None, candidate(host='224.0.0.1'))
        with self.assertRaisesRegex(ValueError, r'IP_BLACKLIST contains an invalid IP: bad'):
            validate(None, candidate(blacklist=['127.0.0.1', ' bad ']))
        with self.assertRaises(ValueError) as caught:
            validate(None, candidate(host='bad', port=False,
                                     blacklist=['bad-list'], whitelist=['bad-white']))
        self.assertEqual(str(caught.exception).splitlines(), [
            'HOST must be localhost or a valid IPv4 address',
            'PORT must be an integer from 1 to 65534.',
            'IP_BLACKLIST contains an invalid IP: bad-list',
            'IP_WHITELIST contains an invalid IP: bad-white',
        ])

    def test_cli_manual_ipv4_uses_shared_rule_and_preserves_prompts(self):
        config = stub(HttpServer=stub(HOST='0.0.0.0', PORT=3030), save=Mock())
        deps = {
            'icontroller_core.infra.files.config': stub(Config=config),
            'icontroller_core.utils.check_ip': stub(check_ip=lambda: None),
            'icontroller_core.utils.check_port': stub(check_port=lambda port: True),
        }
        module = load_module('get_address_validation_test', 'icontroller_cli/get_address.py', deps)
        sources, _ = module_import_sources('icontroller_cli/get_address.py')
        self.assertEqual(sources.get('is_valid_ipv4'), 'icontroller_core.application.validation')

        inputs = ['3', '[ 127.0.0.1 ]', '224.0.0.1', '10.0.0.5', 'n', '']
        output = io.StringIO()
        with patch('builtins.input', side_effect=inputs), contextlib.redirect_stdout(output):
            result = module.get_address()
        self.assertEqual(result, '10.0.0.5:3030')
        text = output.getvalue()
        self.assertEqual(text.count('Invalid IPv4 address. Please try again.'), 1)
        self.assertEqual(text.count('Multicast addresses are not valid for binding.'), 1)
        self.assertIn('Web server will runs on [10.0.0.5:3030].', text)
        config.save.assert_not_called()

        inputs = ['3', '[192.168.1.50]', 'n', '']
        output = io.StringIO()
        with patch('builtins.input', side_effect=inputs), contextlib.redirect_stdout(output):
            result = module.get_address()
        self.assertEqual(result, '192.168.1.50:3030')
        self.assertNotIn('Invalid IPv4 address', output.getvalue())
        self.assertNotIn('Multicast addresses are not valid for binding.', output.getvalue())


if __name__ == '__main__':
    unittest.main()
