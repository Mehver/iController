# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import logging
import os
import tempfile

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

import tomli_w
import yaml

_MODE_UNSET = object()


def _deprecate_legacy_config(path):
    if not os.path.isfile(path):
        return
    base = path + '.deprecated'
    suffix = 0
    try:
        while True:
            destination = base if suffix == 0 else f'{base}.{suffix}'
            try:
                # A hard link reserves the name atomically without overwriting it.
                os.link(path, destination)
                break
            except FileExistsError:
                suffix += 1
        os.unlink(path)
    except OSError as error:
        logging.warning('Could not deprecate legacy configuration %s: %s', path, error)


class _BrightnessMode(type):
    @property
    def MODE(cls):
        return cls._committed[1]

    @MODE.setter
    def MODE(cls, mode):
        mode = cls.validate_mode(mode)
        generation, previous = cls._committed
        if mode != previous:
            cls._committed = (generation + 1, mode)


class Config:
    # 默认配置 default values
    class Brightness(metaclass=_BrightnessMode):
        _committed = (0, 0)  # One publication: change generation, MODE integer.

        @classmethod
        def committed(cls):
            return cls._committed

        @staticmethod
        def validate_mode(mode):
            if type(mode) is not int or mode not in (0, 1, 2):
                raise ValueError('Brightness.MODE must be an integer: 0, 1 or 2.')
            return mode

    class Control:
        TPad_SENSITIVITY = 1
        MWheel_SENSITIVITY = 1
        MWheel_CONSTANT = 0

    class HttpServer:
        HOST = "127.0.0.1"
        PORT = 3030
        IP_CHECK_MODE = "blacklist"
        IP_BLACKLIST = []
        IP_WHITELIST = ["127.0.0.1"]

    class Log:
        SERVER_ACTION_LOG = True
        SERVER_IPS_LOG = True
        SERVER_CONNECTION_LOG = False
        KEYBOARD_TEXT_LOG = False

    class Gui:
        # GUI 面板专用配置（CLI 模式忽略）
        LANGUAGE_FOLLOW_SYSTEM = True
        LANGUAGE = "zh"  # zh / en（不跟随系统时生效）
        THEME_FOLLOW_SYSTEM = True
        THEME = "light"  # light / dark（不跟随系统时生效）

    @staticmethod
    def try_get_value(data, config_class, config_value):
        try:
            setattr(config_class, config_value, data[config_class.__name__][config_value])
            return True
        except KeyError:
            return False

    @staticmethod
    def init():
        config_path = "./config.toml"
        legacy_path = "./config.yaml"
        candidate_mode = 0
        # 检查配置文件是否存在
        # check if the configuration file exists
        if os.path.exists(config_path) or os.path.exists(legacy_path):
            migrating = not os.path.exists(config_path)
            if migrating:
                with open(legacy_path, 'r', encoding='utf-8') as file:
                    loaded = yaml.safe_load(file)
            else:
                with open(config_path, 'rb') as file:
                    loaded = tomllib.load(file)
            if not isinstance(loaded, dict):
                raise ValueError('Configuration must be a mapping.')
            brightness = loaded.get('Brightness', {})
            if not isinstance(brightness, dict):
                raise ValueError('Brightness must be a mapping.')
            candidate_mode = Config.Brightness.validate_mode(brightness.get('MODE', 0))
            # 读取配置文件，如果有新增的配置项，就触发更新
            # read the configuration file, if there are new configuration items, trigger an update
            results = [
                'MODE' in brightness,
                Config.try_get_value(loaded, Config.Control, 'TPad_SENSITIVITY'),
                Config.try_get_value(loaded, Config.Control, 'MWheel_SENSITIVITY'),
                Config.try_get_value(loaded, Config.Control, 'MWheel_CONSTANT'),
                Config.try_get_value(loaded, Config.HttpServer, 'HOST'),
                Config.try_get_value(loaded, Config.HttpServer, 'PORT'),
                Config.try_get_value(loaded, Config.HttpServer, 'IP_CHECK_MODE'),
                Config.try_get_value(loaded, Config.HttpServer, 'IP_BLACKLIST'),
                Config.try_get_value(loaded, Config.HttpServer, 'IP_WHITELIST'),
                Config.try_get_value(loaded, Config.Log, 'SERVER_ACTION_LOG'),
                Config.try_get_value(loaded, Config.Log, 'SERVER_IPS_LOG'),
                Config.try_get_value(loaded, Config.Log, 'SERVER_CONNECTION_LOG'),
                Config.try_get_value(loaded, Config.Log, 'KEYBOARD_TEXT_LOG'),
                Config.try_get_value(loaded, Config.Gui, 'LANGUAGE_FOLLOW_SYSTEM'),
                Config.try_get_value(loaded, Config.Gui, 'LANGUAGE'),
                Config.try_get_value(loaded, Config.Gui, 'THEME_FOLLOW_SYSTEM'),
                Config.try_get_value(loaded, Config.Gui, 'THEME')
            ]
            # 检查results列表中是否有任何一个False，如果有，就执行更新
            if migrating or not all(results):
                Config.save(brightness_mode=candidate_mode)
            else:
                Config.Brightness.MODE = candidate_mode
            _deprecate_legacy_config(legacy_path)

        else:
            # 文件不存在，则用默认值初始化，并保存这些默认值
            # if the file does not exist, initialize with default values and save these default values
            Config.save(brightness_mode=candidate_mode)

    @staticmethod
    def save(*, brightness_mode=_MODE_UNSET):
        config_path = "./config.toml"
        mode = Config.Brightness.validate_mode(Config.Brightness.MODE if brightness_mode is _MODE_UNSET else brightness_mode)
        data = {
            'Brightness': {'MODE': mode},
            'Control': {
                'TPad_SENSITIVITY': Config.Control.TPad_SENSITIVITY,
                'MWheel_SENSITIVITY': Config.Control.MWheel_SENSITIVITY,
                'MWheel_CONSTANT': Config.Control.MWheel_CONSTANT
            },
            'HttpServer': {
                'HOST': Config.HttpServer.HOST,
                'PORT': Config.HttpServer.PORT,
                'IP_CHECK_MODE': Config.HttpServer.IP_CHECK_MODE,
                'IP_BLACKLIST': Config.HttpServer.IP_BLACKLIST,
                'IP_WHITELIST': Config.HttpServer.IP_WHITELIST
            },
            'Log': {
                'SERVER_ACTION_LOG': Config.Log.SERVER_ACTION_LOG,
                'SERVER_IPS_LOG': Config.Log.SERVER_IPS_LOG,
                'SERVER_CONNECTION_LOG': Config.Log.SERVER_CONNECTION_LOG,
                'KEYBOARD_TEXT_LOG': Config.Log.KEYBOARD_TEXT_LOG
            },
            'Gui': {
                'LANGUAGE_FOLLOW_SYSTEM': Config.Gui.LANGUAGE_FOLLOW_SYSTEM,
                'LANGUAGE': Config.Gui.LANGUAGE,
                'THEME_FOLLOW_SYSTEM': Config.Gui.THEME_FOLLOW_SYSTEM,
                'THEME': Config.Gui.THEME
            }
        }
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(mode='wb', dir='.', prefix='.config-', suffix='.tmp', delete=False) as file:
                temp_path = file.name
                tomli_w.dump(data, file)
            os.replace(temp_path, config_path)
        finally:
            if temp_path is not None and os.path.exists(temp_path):
                os.unlink(temp_path)
        Config.Brightness.MODE = mode  # Publish only after successful write/close.
