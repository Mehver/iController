# SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import asyncio
import struct
import threading
from unittest.mock import Mock


def test_brightness_factory_runs_outside_event_loop(monkeypatch, control_host):
    controller = Mock()
    factory_started = threading.Event()
    heartbeat = threading.Event()
    factory_observations = []
    worker_thread_ids = []

    def get_value():
        worker_thread_ids.append(threading.get_ident())
        return 61

    controller.get_current_brightness.side_effect = get_value

    def blocking_factory():
        worker_thread_ids.append(threading.get_ident())
        factory_started.set()
        factory_observations.append(heartbeat.wait(timeout=0.5))
        return controller

    monkeypatch.setattr(control_host.server, "get_brightness_controller", blocking_factory)
    app = control_host.make_app()
    assert worker_thread_ids == []

    async def exercise_route():
        event_loop_thread = threading.get_ident()

        response = asyncio.create_task(control_host.request(app, "brightness/get"))
        while not factory_started.is_set() and not response.done():
            await asyncio.sleep(0)
        heartbeat.set()
        status, payload = await response
        assert status == 200
        return event_loop_thread, payload

    event_loop_thread, payload = asyncio.run(exercise_route())

    assert factory_observations == [True]
    assert payload["brightness"] == 61
    # The controller factory and getter are both reached by the same sync helper.
    assert controller.get_current_brightness.call_count == 1
    assert len(set(worker_thread_ids)) == 1
    assert worker_thread_ids[0] != event_loop_thread


def test_default_touchpad_resolves_before_submitting_and_does_not_await_movement(monkeypatch, control_host):
    started = threading.Event()
    may_finish = threading.Event()
    controller = Mock()
    resolution_threads, movement_threads, finished_after_response = [], [], []

    def provider():
        resolution_threads.append(threading.current_thread())
        return controller

    def get_screen_size():
        movement_threads.append(threading.current_thread())
        started.set()
        finished_after_response.append(may_finish.wait(timeout=2))
        return 1000, 500

    controller.get_screen_size.side_effect = get_screen_size
    monkeypatch.setattr(control_host.server, 'get_input_controller', provider)
    app = control_host.make_app()
    assert not resolution_threads

    async def exercise():
        return await control_host.request(app, 'touchpad', 'POST', struct.pack('<ff', 0, 0),
                                          'application/octet-stream')

    try:
        result = asyncio.run(exercise())
        assert result == (200, {'status': 'success', 'message': 'Touchpad request is being processed.'})
        assert resolution_threads == [threading.current_thread()]
    finally:
        may_finish.set()
    assert started.wait(timeout=2)
    assert len(movement_threads) == 1 and movement_threads[0] is not threading.current_thread()
    movement_threads[0].join(timeout=2)
    assert not movement_threads[0].is_alive()
    assert finished_after_response == [True]
    controller.get_screen_size.assert_called_once_with()
    controller.move_relative.assert_not_called()
