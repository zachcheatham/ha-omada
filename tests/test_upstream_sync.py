"""Focused offline checks; execute actual source functions with isolated dependencies.

These do not simulate an Omada controller or claim full HA lifecycle coverage.
"""
from __future__ import annotations

import ast
import __future__
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "omada"


def load_function(path, name, **globals_):
    """Compile the selected source function without importing HA/network modules."""
    tree = ast.parse((ROOT / path).read_text())
    matches = [
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == name
    ]
    assert len(matches) == 1
    node = matches[0]
    node.decorator_list = []
    module = ast.Module(body=[node], type_ignores=[])
    namespace = dict(globals_)
    exec(compile(module, str(ROOT / path), "exec", flags=__future__.annotations.compiler_flag), namespace)
    return namespace[name]



class RequestRoutingTests(unittest.IsolatedAsyncioTestCase):
    async def check_route(self, version, endpoint, openapi):
        request = load_function("api/controller.py", "_client_request")
        controller = SimpleNamespace(
            version=version,
            _site_request=AsyncMock(return_value={"route": "private"}),
            _openapi_site_request=AsyncMock(return_value={"route": "openapi"}),
        )
        params, payload = {"page": 1}, {"mac": "synthetic"}
        result = await request(
            controller, "POST", endpoint, params=params, json=payload
        )
        chosen = controller._openapi_site_request if openapi else controller._site_request
        other = controller._site_request if openapi else controller._openapi_site_request
        chosen.assert_awaited_once_with("POST", endpoint, params=params, json=payload)
        other.assert_not_awaited()
        self.assertEqual(result["route"], "openapi" if openapi else "private")

    async def test_v6_client_reads_use_openapi(self):
        await self.check_route("6.0.0", "/clients", True)

    async def test_v6_commands_stay_on_private_api(self):
        await self.check_route("6.0.0", "/cmd/clients/reconnect", False)

    async def test_later_v6_commands_stay_on_private_api(self):
        await self.check_route("6.1.0", "/cmd/clients/reconnect", False)

    async def test_v5_client_reads_keep_private_api(self):
        await self.check_route("5.15.0", "/clients", False)

    async def test_force_provision_endpoint_preserved(self):
        provision = load_function("api/devices.py", "trigger_force_provision")
        devices = SimpleNamespace(_request=AsyncMock())
        await provision(devices, "synthetic-device")
        devices._request.assert_awaited_once_with(
            "POST", "/cmd/devices/synthetic-device/forceProvision",
            json={"mac": "synthetic-device"},
        )


class CompatibilityTests(unittest.TestCase):
    def test_client_device_info_uses_name(self):
        device_info = load_function(
            "omada_entity.py", "client_device_info_fn",
            DeviceInfo=dict, CONNECTION_NETWORK_MAC="mac",
        )
        result = device_info(
            SimpleNamespace(known_clients={
                "synthetic-device": SimpleNamespace(name="Example client")
            }), "synthetic-device",
        )
        self.assertEqual(result["name"], "Example client")
        self.assertNotIn("default_name", result)

    def test_scanner_entity_import_uses_public_module(self):
        tree = ast.parse((ROOT / "device_tracker.py").read_text())
        imports = [
            node.module for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            and any(alias.name == "ScannerEntity" for alias in node.names)
        ]
        self.assertEqual(imports, ["homeassistant.components.device_tracker"])

    def test_force_provision_button_is_still_registered(self):
        tree = ast.parse((ROOT / "button.py").read_text())
        self.assertTrue(any(
            isinstance(node, ast.Dict)
            and any(isinstance(key, ast.Name) and key.id == "FORCE_PROVISION_BUTTON"
                    for key in node.keys)
            for node in ast.walk(tree)
        ))


if __name__ == "__main__":
    unittest.main()
