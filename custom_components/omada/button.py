from __future__ import annotations

import logging

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.button import (
    DOMAIN,
    ButtonEntity,
    ButtonEntityDescription
)
from homeassistant.core import callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .controller import OmadaController
from .api.controller import Controller

from .const import DOMAIN as OMADA_DOMAIN
from .omada_entity import (OmadaEntity, OmadaEntityDescription, device_device_info_fn, client_device_info_fn, unique_id_fn)

from .omada_controller_entity import (
    OmadaControllerEntity,
    OmadaControllerEntityDescription,
    device_info_fn as controller_device_info_fn,
    unique_id_fn as controller_unique_id_fn
)

AI_OPTIMIZATION_BUTTON = "ai_optimization"
WLAN_GLOBAL_OPTIMIZATION_BUTTON = "wlan_global_optimization"
RECONNECT_ALL_CLIENTS_BUTTON = "reconnect_all_clients"
REBOOT_BUTTON = "reboot"
FORCE_PROVISION_BUTTON = "force_provision"
RECONNECT_BUTTON = "reconnect"

LOGGER = logging.getLogger(__name__)

@callback
async def start_wlan_partial_optimization_fn(api: Controller) -> None:
    await api.start_rf_planning(1)

@callback
async def start_wlan_global_optimization_fn(api: Controller) -> None:
    await api.start_rf_planning(0)

@callback
async def reconnect_all_clients_fn(api: Controller) -> None:
    for client in api.clients.items.values():
        await api.clients.async_reconnect(client.mac)

@callback
async def reboot_device_fn(api: Controller, mac: str) -> None:
    await api.devices.trigger_reboot(mac)

@callback
async def force_provision_device_fn(api: Controller, mac: str) -> None:
    await api.devices.trigger_force_provision(mac)

@callback
def supports_force_provision(controller: OmadaController, mac: str) -> bool:
    # Keep this private command scoped to the controller series and device type
    # where it has been observed in the Omada UI (6.0.0.39, access points).
    return (
        (controller.api.version or "").startswith("6.0.")
        and controller.api.devices[mac].type == "ap"
    )

@callback
async def reconnect_client_fn(api: Controller, mac: str) -> None:
    await api.clients.async_reconnect(mac)


@dataclass
class OmadaButtonEntityDescriptionMixin():
    activate_fn: Callable[[OmadaController], None]


@dataclass
class OmadaButtonEntityDescription(
    OmadaEntityDescription,
    ButtonEntityDescription,
    OmadaButtonEntityDescriptionMixin
):
    """Omada Button Entity Description"""


@dataclass
class OmadaDeviceButtonEntityDescriptionMixin:
    activate_fn: Callable[[OmadaController], None]


@dataclass
class OmadaDeviceButtonEntityDescription(
    ButtonEntityDescription,
    OmadaEntityDescription,
    OmadaDeviceButtonEntityDescriptionMixin,
):
    """Omada Device Button Entity Description"""

@dataclass
class OmadaControllerButtonEntityDescriptionMixin:
    activate_fn: Callable[[OmadaController], None]


@dataclass
class OmadaControllerButtonEntityDescription(
    ButtonEntityDescription,
    OmadaControllerEntityDescription,
    OmadaControllerButtonEntityDescriptionMixin,
):
    """Omada Controller Button Entity Description"""

    pass


CONTROLLER_ENTITY_DESCRIPTIONS: dict[
    str, OmadaControllerButtonEntityDescription
] = {
    AI_OPTIMIZATION_BUTTON: OmadaControllerButtonEntityDescription(
        domain=DOMAIN,
        key=AI_OPTIMIZATION_BUTTON,
        entity_category=EntityCategory.DIAGNOSTIC,
        has_entity_name=True,
        icon="mdi:chart-box",
        available_fn=lambda controller: controller.available,
        device_info_fn=controller_device_info_fn,
        name_fn=lambda *_: "Start WLAN partial optimization",
        unique_id_fn=controller_unique_id_fn,
        activate_fn=start_wlan_partial_optimization_fn
    ),
    WLAN_GLOBAL_OPTIMIZATION_BUTTON: OmadaControllerButtonEntityDescription(
        domain=DOMAIN,
        key=WLAN_GLOBAL_OPTIMIZATION_BUTTON,
        entity_category=EntityCategory.DIAGNOSTIC,
        has_entity_name=True,
        icon="mdi:chart-box-outline",
        available_fn=lambda controller: controller.available,
        device_info_fn=controller_device_info_fn,
        name_fn=lambda *_: "Start WLAN global optimization",
        unique_id_fn=controller_unique_id_fn,
        activate_fn=start_wlan_global_optimization_fn
    ),
    RECONNECT_ALL_CLIENTS_BUTTON: OmadaControllerButtonEntityDescription(
        domain=DOMAIN,
        key=RECONNECT_ALL_CLIENTS_BUTTON,
        entity_category=EntityCategory.DIAGNOSTIC,
        has_entity_name=True,
        icon="mdi:chart-box",
        available_fn=lambda controller: controller.available,
        device_info_fn=controller_device_info_fn,
        name_fn=lambda *_: "Reconnect all clients",
        unique_id_fn=controller_unique_id_fn,
        activate_fn=reconnect_all_clients_fn
    )
}

DEVICE_ENTITY_DESCRIPTIONS: dict[
    str, OmadaDeviceButtonEntityDescription
] = {
    REBOOT_BUTTON: OmadaDeviceButtonEntityDescription(
        domain=DOMAIN,
        key=REBOOT_BUTTON,
        entity_category=EntityCategory.DIAGNOSTIC,
        has_entity_name=True,
        icon="mdi:restart",
        allowed_fn=lambda controller, _: (controller.option_device_controls and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: True,
        available_fn=lambda controller, mac: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "Reboot",
        unique_id_fn=unique_id_fn,
        activate_fn=reboot_device_fn
    ),
    FORCE_PROVISION_BUTTON: OmadaDeviceButtonEntityDescription(
        domain=DOMAIN,
        key=FORCE_PROVISION_BUTTON,
        entity_category=EntityCategory.DIAGNOSTIC,
        has_entity_name=True,
        icon="mdi:sync",
        allowed_fn=lambda controller, _: (controller.option_device_controls and
                                          controller.option_track_devices),
        supported_fn=supports_force_provision,
        available_fn=lambda controller, mac: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "Force provision",
        unique_id_fn=unique_id_fn,
        activate_fn=force_provision_device_fn
    )
}

CLIENT_ENTITY_DESCRIPTIONS: dict[str, OmadaButtonEntityDescription] = {
    RECONNECT_BUTTON: OmadaButtonEntityDescription(
        domain=DOMAIN,
        key=RECONNECT_BUTTON,
        entity_category=EntityCategory.CONFIG,
        has_entity_name=True,
        icon="mdi:network",
        allowed_fn=lambda controller, mac: controller.is_client_allowed(mac),
        supported_fn=lambda controller, mac: controller.api.known_clients[mac].wireless,
        available_fn=lambda controller, mac: controller.available,
        device_info_fn=client_device_info_fn,
        name_fn=lambda *_: "Reconnect",
        unique_id_fn=unique_id_fn,
        activate_fn=reconnect_client_fn
    )
}

async def async_setup_entry(hass, config_entry, async_add_entities):
    controller: OmadaController = hass.data[OMADA_DOMAIN][config_entry.entry_id]

    # Set up Controller Entities
    for description in CONTROLLER_ENTITY_DESCRIPTIONS.values():
        entity = OmadaControllerButtonEntity(controller, description)
        async_add_entities([entity])

    @callback
    def items_added() -> None:

        if controller.option_track_clients:
            controller.register_platform_entities(
                controller.api.clients,
                OmadaButtonEntity,
                CLIENT_ENTITY_DESCRIPTIONS,
                async_add_entities)
        if controller.option_track_devices:
            controller.register_platform_entities(
                controller.api.devices,
                OmadaDeviceButtonEntity,
                DEVICE_ENTITY_DESCRIPTIONS,
                async_add_entities)

    for signal in (controller.signal_update, controller.signal_options_update):
        config_entry.async_on_unload(
            async_dispatcher_connect(hass, signal, items_added))

    if controller.option_track_clients:
        controller.restore_cleanup_platform_entities(
            DOMAIN,
            controller.api.clients,
            controller.api.known_clients,
            controller.api.devices,
            OmadaButtonEntity,
            CLIENT_ENTITY_DESCRIPTIONS,
            config_entry,
            async_add_entities
        )

    items_added()


class OmadaButtonEntity(OmadaEntity, ButtonEntity):

    entity_description: OmadaControllerButtonEntityDescription

    def __init__(self, mac: str, controller: OmadaController, description: OmadaEntityDescription) -> None:
        super().__init__(mac, controller, description)

    async def async_press(self) -> None:
        await self.entity_description.activate_fn(self.controller.api, self._mac)


class OmadaDeviceButtonEntity(OmadaEntity, ButtonEntity):

    entity_description: OmadaControllerButtonEntityDescription

    def __init__(
            self, mac: str, controller: OmadaController, description: OmadaDeviceButtonEntityDescription
    ) -> None:

        super().__init__(mac, controller, description)

    async def async_press(self) -> None:
        await self.entity_description.activate_fn(self.controller.api, self._mac)


class OmadaControllerButtonEntity(OmadaControllerEntity, ButtonEntity):
    controller: OmadaController
    entity_description: OmadaControllerButtonEntityDescription

    def __init__(
        self, controller: OmadaController, description: OmadaControllerEntityDescription
    ) -> None:

        super().__init__(controller, description)

    async def async_press(self) -> None:
        await self.entity_description.activate_fn(self.controller.api)
