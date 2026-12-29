from __future__ import annotations

import ipaddress
import logging

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Any, Mapping

from homeassistant.components.sensor import (DOMAIN, SensorDeviceClass, SensorEntity,
                                             SensorEntityDescription, SensorStateClass)
from homeassistant.const import (UnitOfInformation, UnitOfDataRate, UnitOfPower,
                                 SIGNAL_STRENGTH_DECIBELS,
                                 SIGNAL_STRENGTH_DECIBELS_MILLIWATT, PERCENTAGE)
from homeassistant.core import callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .controller import OmadaController

from .const import (DOMAIN as OMADA_DOMAIN, CLIENTS)
from .omada_controller_entity import (OmadaControllerEntity, OmadaControllerEntityDescription,
                                      device_info_fn as controller_device_info_fn,
                                      unique_id_fn as controller_unique_id_fn)
from .omada_entity import (OmadaEntity, OmadaEntityDescription, device_device_info_fn,
                           client_device_info_fn, unique_id_fn)

DOWNLOAD_SENSOR = "downloaded"
UPLOAD_SENSOR = "uploaded"
UPTIME_SENSOR = "uptime"
RX_SENSOR = "rx"
TX_SENSOR = "tx"
RSSI_SENSOR = "rssi"
SNR_SENSOR = "snr"
CPU_USAGE_SENSOR = "cpu_usage"
MEMORY_USAGE_SENSOR = "memory_usage"
POE_REMAINING = "poe_remaining"
CLIENTS_SENSOR = "clients"
CLIENTS_2G_SENSOR = "2ghz_clients"
CLIENTS_5G_SENSOR = "5ghz_clients"
CLIENTS_6G_SENSOR = "6ghz_clients"
GUESTS_SENSOR = "guests"
USERS_SENSOR = "users"
TX_UTILIZATION_2G_SENSOR = "2ghz_tx_utilization"
TX_UTILIZATION_5G_SENSOR = "5ghz_tx_utilization"
TX_UTILIZATION_6G_SENSOR = "6ghz_tx_utilization"
RX_UTILIZATION_2G_SENSOR = "2ghz_rx_utilization"
RX_UTILIZATION_5G_SENSOR = "5ghz_rx_utilization"
RX_UTILIZATION_6G_SENSOR = "6ghz_rx_utilization"
INTER_UTILIZATION_2G_SENSOR = "2ghz_interference_utilization"
INTER_UTILIZATION_5G_SENSOR = "5ghz_interference_utilization"
INTER_UTILIZATION_6G_SENSOR = "6ghz_interference_utilization"

LOGGER = logging.getLogger(__name__)


@callback
def controller_clients_value_fn(controller: OmadaController) -> int:
    """Retrieve the number of clients"""
    return controller.api.clients.__len__() if controller.api.clients else 0


@callback
def controller_clients_extra_attributes_fn(controller: OmadaController) -> Mapping[str, Any]:
    """Retrieve the extra attributes for the clients"""
    attributes = {}
    if controller.api.clients:
        # Convert list of clients to list of dicts with minimal attributes
        clients = [{"mac": c.mac, "name": c.name, "ip": c.ip} for c in controller.api.clients.items.values()]
        attributes["clients"] = sorted(clients, key=lambda x: ipaddress.ip_address(x["ip"] if x["ip"] else "0.0.0.0"))
    return attributes


@callback
def client_download_value_fn(controller: OmadaController, mac: str) -> float | None:
    """Retrieve client total download value and convert to MB"""

    known_bandwidth = controller.api.known_clients[mac].download
    if known_bandwidth is None:
        return None
    if mac in controller.api.clients:
        traffic_down = controller.api.clients[mac].traffic_down
        if traffic_down is not None:
            known_bandwidth += traffic_down

    return round(known_bandwidth / 1048576, 2)


@callback
def client_upload_value_fn(controller: OmadaController, mac: str) -> float | None:
    """Retrieve client total upload value and convert to MB"""

    known_bandwidth = controller.api.known_clients[mac].upload
    if known_bandwidth is None:
        return None
    if mac in controller.api.clients:
        traffic_up = controller.api.clients[mac].traffic_up
        if traffic_up is not None:
            known_bandwidth += traffic_up

    return round(known_bandwidth / 1048576, 2)


@callback
def client_rx_value_fn(controller: OmadaController, mac: str) -> float:
    """Retrieve client current rx rate and convert to MB/s"""
    if mac in controller.api.clients:
        return round(controller.api.clients[mac].rx_rate / 1048576, 3)
    else:
        return 0


@callback
def client_tx_value_fn(controller: OmadaController, mac: str) -> float:
    """Retrieve client current tx rate and convert to MB/s"""
    if mac in controller.api.clients:
        return round(controller.api.clients[mac].tx_rate / 1048576, 3)
    else:
        return 0

@callback
def client_rssi_value_fn(controller: OmadaController, mac: str) -> float | None:
    """Retrieve client current RSSI"""
    if mac in controller.api.clients and controller.api.clients[mac].rssi is not None:
        return round(controller.api.clients[mac].rssi)
    else:
        return None

@callback
def client_snr_value_fn(controller: OmadaController, mac: str) -> float | None:
    """Retrieve client current SNR"""
    if mac in controller.api.clients and controller.api.clients[mac].snr is not None:
        return round(controller.api.clients[mac].snr)
    else:
        return None

@callback
def client_uptime_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve client uptime seconds"""
    if mac in controller.api.clients:
        return controller.api.clients[mac].uptime
    else:
        return None


@callback
def device_download_value_fn(controller: OmadaController, mac: str) -> float | None:
    """Retrieve device total download value and convert to MB"""
    value = controller.api.devices[mac].download
    return round(value / 1048576, 2) if value is not None else None


@callback
def device_upload_value_fn(controller: OmadaController, mac: str) -> float | None:
    """Retrieve device total upload value and convert to MB"""
    value = controller.api.devices[mac].upload
    return round(value / 1048576, 2) if value is not None else None


@callback
def device_rx_value_fn(controller: OmadaController, mac: str) -> float:
    """Retrieve device current rx rate and convert to MB/s"""
    if controller.api.devices[mac].type == "gateway":
        # Gateway rx_rate comes in kB/s
        return round(controller.api.devices[mac].rx_rate / 1024, 3)
    else:
        # Default device tx_rate comes in B/s
        return round(controller.api.devices[mac].rx_rate / 1048576, 3)


@callback
def device_tx_value_fn(controller: OmadaController, mac: str) -> float:
    """Retrieve device current tx rate and convert to MB/s"""
    if controller.api.devices[mac].type == "gateway":
        # Gateway tx_rate comes in kB/s
        return round(controller.api.devices[mac].tx_rate / 1024, 3)
    else:
        # Default device tx_rate comes in B/s
        return round(controller.api.devices[mac].tx_rate / 1048576, 3)


@callback
def device_cpu_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device current cpu usage"""
    return controller.api.devices[mac].cpu


@callback
def device_memory_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device current memory usage"""
    return controller.api.devices[mac].memory


@callback
def device_poe_remaining_value_fn(controller: OmadaController, mac: str) -> float | None:
    """Retrieve device current remaining poe power"""
    value = controller.api.devices[mac].poe_remaining
    return round(value, 2) if value is not None else None


@callback
def device_uptime_value_fn(controller: OmadaController, mac: str) -> datetime:
    """Retrieve device uptime seconds"""
    return controller.api.devices[mac].uptime


@callback
def device_clients_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device client count"""
    return controller.api.devices[mac].clients


@callback
def device_clients_2g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 2g client count"""
    return controller.api.devices[mac].clients_2ghz


@callback
def device_clients_5g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 5g client count"""
    return controller.api.devices[mac].clients_5ghz


@callback
def device_clients_6g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device client count"""
    return controller.api.devices[mac].clients_6ghz


@callback
def device_guests_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device guest count"""
    return controller.api.devices[mac].guests


@callback
def device_users_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device user count"""
    return controller.api.devices[mac].users


@callback
def device_tx_utilization_2g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 2GHz TX utilization"""
    return controller.api.devices[mac].tx_utilization_2ghz


@callback
def device_tx_utilization_5g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 5GHz TX utilization"""
    return controller.api.devices[mac].tx_utilization_5ghz


@callback
def device_tx_utilization_6g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 6GHz TX utilization"""
    return controller.api.devices[mac].tx_utilization_6ghz


@callback
def device_rx_utilization_2g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 2GHz RX utilization"""
    return controller.api.devices[mac].rx_utilization_2ghz


@callback
def device_rx_utilization_5g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 5GHz RX utilization"""
    return controller.api.devices[mac].rx_utilization_5ghz


@callback
def device_rx_utilization_6g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 6GHz RX utilization"""
    return controller.api.devices[mac].rx_utilization_6ghz


@callback
def device_inter_utilization_2g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 2GHz RX utilization"""
    return controller.api.devices[mac].interference_utilization_2ghz


@callback
def device_inter_utilization_5g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 5GHz RX utilization"""
    return controller.api.devices[mac].interference_utilization_5ghz


@callback
def device_inter_utilization_6g_value_fn(controller: OmadaController, mac: str) -> int:
    """Retrieve device 6GHz RX utilization"""
    return controller.api.devices[mac].interference_utilization_6ghz


@dataclass
class OmadaControllerSensorEntityDescriptionMixin:
    value_fn: Callable[[OmadaController], Any | None]
    extra_attributes_fn: Callable[[OmadaController], Mapping[str, Any] | None]


@dataclass
class OmadaControllerSensorEntityDescription(
    SensorEntityDescription,
    OmadaControllerEntityDescription,
    OmadaControllerSensorEntityDescriptionMixin,
):
    """Omada Controller Sensor Entity Description"""

    should_update_fn: Callable[[
        Any, Any], bool] | None = lambda prev_value, next_value: prev_value != next_value
    value_format_fn: Callable[[Any], Any] | None = None


@dataclass
class OmadaSensorEntityDescriptionMixin():
    value_fn: Callable[[OmadaController, str], float | int | None]


@dataclass
class OmadaSensorEntityDescription(
    SensorEntityDescription,
    OmadaEntityDescription,
    OmadaSensorEntityDescriptionMixin
):
    """Omada Sensor Entity Description"""

    should_update_fn: Callable[[
        Any, Any], bool] | None = lambda prev_value, next_value: prev_value != next_value
    value_format_fn: Callable[[Any], Any] | None = None


CONTROLLER_ENTITY_DESCRIPTIONS: Dict[str, OmadaControllerSensorEntityDescription] = {
    CLIENTS_SENSOR: OmadaControllerSensorEntityDescription(
        domain=DOMAIN,
        key=CLIENTS_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=CLIENTS,
        has_entity_name=True,
        available_fn=lambda controller: controller.available,
        device_info_fn=controller_device_info_fn,
        name_fn=lambda *_: "Clients",
        unique_id_fn=controller_unique_id_fn,
        value_fn=controller_clients_value_fn,
        extra_attributes_fn=controller_clients_extra_attributes_fn
    ),
}

CLIENT_ENTITY_DESCRIPTIONS: Dict[str, OmadaSensorEntityDescription] = {
    DOWNLOAD_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=DOWNLOAD_SENSOR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfInformation.MEGABYTES,
        has_entity_name=True,
        icon="mdi:download",
        allowed_fn=lambda controller, mac: (controller.option_client_bandwidth_sensors and
                                            controller.option_track_clients and
                                            controller.is_client_allowed(mac)),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=client_device_info_fn,
        name_fn=lambda *_: "Downloaded",
        unique_id_fn=unique_id_fn,
        value_fn=client_download_value_fn
    ),
    UPLOAD_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=UPLOAD_SENSOR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfInformation.MEGABYTES,
        has_entity_name=True,
        icon="mdi:upload",
        allowed_fn=lambda controller, mac: (controller.option_client_bandwidth_sensors and
                                            controller.option_track_clients and
                                            controller.is_client_allowed(mac)),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=client_device_info_fn,
        name_fn=lambda *_: "Uploaded",
        unique_id_fn=unique_id_fn,
        value_fn=client_upload_value_fn
    ),
    RX_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=RX_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfDataRate.MEGABYTES_PER_SECOND,
        has_entity_name=True,
        icon="mdi:download",
        allowed_fn=lambda controller, mac: (controller.option_client_bandwidth_sensors and
                                            controller.option_track_clients and
                                            controller.is_client_allowed(mac)),
        supported_fn=lambda controller, mac: controller.api.known_clients[mac].wireless,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=client_device_info_fn,
        name_fn=lambda *_: "RX activity",
        unique_id_fn=unique_id_fn,
        value_fn=client_rx_value_fn
    ),
    TX_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=TX_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfDataRate.MEGABYTES_PER_SECOND,
        has_entity_name=True,
        icon="mdi:upload",
        allowed_fn=lambda controller, mac: (controller.option_client_bandwidth_sensors and
                                            controller.option_track_clients and
                                            controller.is_client_allowed(mac)),
        supported_fn=lambda controller, mac: controller.api.known_clients[mac].wireless,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=client_device_info_fn,
        name_fn=lambda *_: "TX activity",
        unique_id_fn=unique_id_fn,
        value_fn=client_tx_value_fn
    ),
    RSSI_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=RSSI_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        has_entity_name=True,
        icon="mdi:signal",
        allowed_fn=lambda controller, mac: (controller.option_client_bandwidth_sensors and
                                            controller.option_track_clients and
                                            controller.is_client_allowed(mac)),
        supported_fn=lambda controller, mac: controller.api.known_clients[mac].wireless,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=client_device_info_fn,
        name_fn=lambda *_: "RSSI",
        unique_id_fn=unique_id_fn,
        value_fn=client_rssi_value_fn
    ),
    SNR_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=SNR_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS,
        has_entity_name=True,
        icon="mdi:signal",
        allowed_fn=lambda controller, mac: (controller.option_client_bandwidth_sensors and
                                            controller.option_track_clients and
                                            controller.is_client_allowed(mac)),
        supported_fn=lambda controller, mac: controller.api.known_clients[mac].wireless,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=client_device_info_fn,
        name_fn=lambda *_: "SNR",
        unique_id_fn=unique_id_fn,
        value_fn=client_snr_value_fn
    ),
    UPTIME_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=UPTIME_SENSOR,
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.TIMESTAMP,
        has_entity_name=True,
        allowed_fn=lambda controller, mac: (controller.option_client_uptime_sensor and
                                            controller.option_track_clients and
                                            controller.is_client_allowed(mac)),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=client_device_info_fn,
        name_fn=lambda *_: "Uptime",
        unique_id_fn=unique_id_fn,
        value_fn=client_uptime_value_fn,
        should_update_fn=lambda prev_value, next_value: ((prev_value == None or next_value == None) and
                                                         (prev_value != next_value)) or
                                                        (prev_value != None and next_value != None and
                                                         next_value < prev_value),
        value_format_fn=lambda value: value != None and dt_util.now() -
        timedelta(seconds=value) or None
    ),
}

DEVICE_ENTITY_DESCRIPTIONS: Dict[str, OmadaSensorEntityDescription] = {
    DOWNLOAD_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=DOWNLOAD_SENSOR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfInformation.MEGABYTES,
        has_entity_name=True,
        icon="mdi:download",
        allowed_fn=lambda controller, _: (controller.option_device_bandwidth_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "Downloaded",
        unique_id_fn=unique_id_fn,
        value_fn=device_download_value_fn
    ),
    UPLOAD_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=UPLOAD_SENSOR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfInformation.MEGABYTES,
        has_entity_name=True,
        icon="mdi:upload",
        allowed_fn=lambda controller, _: (controller.option_device_bandwidth_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "Uploaded",
        unique_id_fn=unique_id_fn,
        value_fn=device_upload_value_fn
    ),
    RX_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=RX_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfDataRate.MEGABYTES_PER_SECOND,
        has_entity_name=True,
        icon="mdi:download",
        allowed_fn=lambda controller, _: (controller.option_device_bandwidth_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "RX activity",
        unique_id_fn=unique_id_fn,
        value_fn=device_rx_value_fn
    ),
    TX_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=TX_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfDataRate.MEGABYTES_PER_SECOND,
        has_entity_name=True,
        icon="mdi:upload",
        allowed_fn=lambda controller, _: (controller.option_device_bandwidth_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "TX activity",
        unique_id_fn=unique_id_fn,
        value_fn=device_tx_value_fn
    ),
    CPU_USAGE_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=CPU_USAGE_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:chip",
        allowed_fn=lambda controller, _: (controller.option_device_statistics_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "CPU usage",
        unique_id_fn=unique_id_fn,
        value_fn=device_cpu_value_fn
    ),
    MEMORY_USAGE_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=MEMORY_USAGE_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:memory",
        allowed_fn=lambda controller, _: (controller.option_device_statistics_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "Memory usage",
        unique_id_fn=unique_id_fn,
        value_fn=device_memory_value_fn
    ),
    POE_REMAINING: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=POE_REMAINING,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfPower.WATT,
        has_entity_name=True,
        icon="mdi:lightning-bolt",
        allowed_fn=lambda controller, _: (controller.option_device_statistics_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].poe_support,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "PoE power remaining",
        unique_id_fn=unique_id_fn,
        value_fn=device_poe_remaining_value_fn
    ),
    UPTIME_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=UPTIME_SENSOR,
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.TIMESTAMP,
        has_entity_name=True,
        allowed_fn=lambda controller, _: (controller.option_device_statistics_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "Uptime",
        unique_id_fn=unique_id_fn,
        value_fn=device_uptime_value_fn,
        should_update_fn=lambda prev_value, next_value: ((prev_value == None or next_value == None) and
                                                         (prev_value != next_value)) or
        (prev_value != None and next_value != None and
         next_value < prev_value),
        value_format_fn=lambda value: value != None and dt_util.now() -
        timedelta(seconds=value) or None
    ),
    CLIENTS_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=CLIENTS_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=CLIENTS,
        has_entity_name=True,
        icon="mdi:devices",
        allowed_fn=lambda controller, _: (controller.option_device_clients_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "Clients",
        unique_id_fn=unique_id_fn,
        value_fn=device_clients_value_fn
    ),
    CLIENTS_2G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=CLIENTS_2G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=CLIENTS,
        has_entity_name=True,
        icon="mdi:devices",
        allowed_fn=lambda controller, _: (controller.option_device_clients_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_2ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "2.4GHz clients",
        unique_id_fn=unique_id_fn,
        value_fn=device_clients_2g_value_fn
    ),
    CLIENTS_5G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=CLIENTS_5G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=CLIENTS,
        has_entity_name=True,
        icon="mdi:devices",
        allowed_fn=lambda controller, _: (controller.option_device_clients_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_5ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "5GHz clients",
        unique_id_fn=unique_id_fn,
        value_fn=device_clients_5g_value_fn
    ),
    CLIENTS_6G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=CLIENTS_6G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=CLIENTS,
        has_entity_name=True,
        icon="mdi:devices",
        allowed_fn=lambda controller, _: (controller.option_device_clients_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_6ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "6GHz clients",
        unique_id_fn=unique_id_fn,
        value_fn=device_clients_6g_value_fn
    ),
    GUESTS_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=GUESTS_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=CLIENTS,
        has_entity_name=True,
        icon="mdi:devices",
        allowed_fn=lambda controller, _: (controller.option_device_clients_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].type == "ap",
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "Guests",
        unique_id_fn=unique_id_fn,
        value_fn=device_guests_value_fn
    ),
    USERS_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=USERS_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=CLIENTS,
        has_entity_name=True,
        icon="mdi:devices",
        allowed_fn=lambda controller, _: (controller.option_device_clients_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].type == "ap",
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "Users",
        unique_id_fn=unique_id_fn,
        value_fn=device_users_value_fn
    ),
    TX_UTILIZATION_2G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=TX_UTILIZATION_2G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:signal-variant",
        allowed_fn=lambda controller, _: (controller.option_device_radio_utilization_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "2.4GHz TX utilization",
        unique_id_fn=unique_id_fn,
        value_fn=device_tx_utilization_2g_value_fn
    ),
    TX_UTILIZATION_5G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=TX_UTILIZATION_5G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:signal-variant",
        allowed_fn=lambda controller, _: (controller.option_device_radio_utilization_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_5ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "5GHz TX utilization",
        unique_id_fn=unique_id_fn,
        value_fn=device_tx_utilization_5g_value_fn
    ),
    TX_UTILIZATION_6G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=TX_UTILIZATION_6G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:signal-variant",
        allowed_fn=lambda controller, _: (controller.option_device_radio_utilization_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_6ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "6GHz TX utilization",
        unique_id_fn=unique_id_fn,
        value_fn=device_tx_utilization_6g_value_fn
    ),
    RX_UTILIZATION_2G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=RX_UTILIZATION_2G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:signal-variant",
        allowed_fn=lambda controller, _: (controller.option_device_radio_utilization_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_2ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "2.4GHz RX utilization",
        unique_id_fn=unique_id_fn,
        value_fn=device_rx_utilization_2g_value_fn
    ),
    RX_UTILIZATION_5G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=RX_UTILIZATION_5G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:signal-variant",
        allowed_fn=lambda controller, _: (controller.option_device_radio_utilization_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_5ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "5GHz RX utilization",
        unique_id_fn=unique_id_fn,
        value_fn=device_rx_utilization_5g_value_fn
    ),
    RX_UTILIZATION_6G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=RX_UTILIZATION_6G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:signal-variant",
        allowed_fn=lambda controller, _: (controller.option_device_radio_utilization_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_6ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "6GHz RX utilization",
        unique_id_fn=unique_id_fn,
        value_fn=device_rx_utilization_6g_value_fn
    ),
    INTER_UTILIZATION_2G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=INTER_UTILIZATION_2G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:signal-variant",
        allowed_fn=lambda controller, _: (controller.option_device_radio_utilization_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda *_: True,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "2.4GHz interference",
        unique_id_fn=unique_id_fn,
        value_fn=device_inter_utilization_2g_value_fn
    ),
    INTER_UTILIZATION_5G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=INTER_UTILIZATION_5G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:signal-variant",
        allowed_fn=lambda controller, _: (controller.option_device_radio_utilization_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_5ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "5GHz interference",
        unique_id_fn=unique_id_fn,
        value_fn=device_inter_utilization_5g_value_fn
    ),
    INTER_UTILIZATION_6G_SENSOR: OmadaSensorEntityDescription(
        domain=DOMAIN,
        key=INTER_UTILIZATION_6G_SENSOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        has_entity_name=True,
        icon="mdi:signal-variant",
        allowed_fn=lambda controller, _: (controller.option_device_radio_utilization_sensors and
                                          controller.option_track_devices),
        supported_fn=lambda controller, mac: controller.api.devices[mac].radio_enabled_6ghz,
        available_fn=lambda controller, _: controller.available,
        device_info_fn=device_device_info_fn,
        name_fn=lambda *_: "6GHz interference",
        unique_id_fn=unique_id_fn,
        value_fn=device_inter_utilization_6g_value_fn
    )
}


async def async_setup_entry(hass, config_entry, async_add_entities):
    controller: OmadaController = hass.data[OMADA_DOMAIN][config_entry.entry_id]

    # Add controller sensors
    for description in CONTROLLER_ENTITY_DESCRIPTIONS.values():
        entity = OmadaControllerSensorEntity(controller, description)
        async_add_entities([entity])

    @callback
    def items_added() -> None:

        if controller.option_track_clients:
            controller.register_platform_entities(
                controller.api.clients,
                OmadaSensorEntity,
                CLIENT_ENTITY_DESCRIPTIONS,
                async_add_entities)

        if controller.option_track_devices:
            controller.register_platform_entities(
                controller.api.devices,
                OmadaSensorEntity,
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
            OmadaSensorEntity,
            CLIENT_ENTITY_DESCRIPTIONS,
            config_entry,
            async_add_entities
        )

    items_added()


class OmadaControllerSensorEntity(OmadaControllerEntity, SensorEntity):
    controller: OmadaController
    entity_description: OmadaControllerSensorEntityDescription
    _internal_value: Any | None = None

    def __init__(
        self, controller: OmadaController, description: OmadaControllerEntityDescription
    ) -> None:

        super().__init__(controller, description)

        self.update_value(force_update=True)

    def update_value(self, force_update=False) -> bool:
        """Update value. Returns true if state should update."""
        prev_value = None
        if self.entity_description.value_format_fn is not None:
            prev_value = self._internal_value
        else:
            prev_value = self._attr_native_value

        next_value = self.entity_description.value_fn(self.controller)

        if force_update or self.entity_description.should_update_fn(prev_value, next_value):
            if self.entity_description.value_format_fn != None:
                self._internal_value = next_value
                next_value = self.entity_description.value_format_fn(
                    next_value)

            self._attr_native_value = next_value

            return True

        return False

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        if self.entity_description.extra_attributes_fn is not None:
            return self.entity_description.extra_attributes_fn(self.controller)

        return None

    @callback
    async def async_update(self):
        if self.update_value():
            await super().async_update()


class OmadaSensorEntity(OmadaEntity, SensorEntity):

    entity_description: OmadaSensorEntityDescription
    _internal_value: Any | None = None

    def __init__(self, mac: str, controller: OmadaController, description: OmadaEntityDescription) -> None:

        super().__init__(mac, controller, description)

        self.update_value(force_update=True)

    @property
    def available(self) -> bool:
        return (
            self.entity_description.available_fn(self.controller, self._mac)
            and self._attr_native_value is not None
        )

    def update_value(self, force_update=False) -> bool:
        """Update value. Returns true if state should update."""
        prev_value = None
        if self.entity_description.value_format_fn is not None:
            prev_value = self._internal_value
        else:
            prev_value = self._attr_native_value

        next_value = self.entity_description.value_fn(
            self.controller, self._mac)

        if force_update or self.entity_description.should_update_fn(prev_value, next_value):
            if self.entity_description.value_format_fn != None:
                self._internal_value = next_value
                next_value = self.entity_description.value_format_fn(
                    next_value)

            self._attr_native_value = next_value

            return True

        return False

    @callback
    async def async_update(self):
        if self.update_value():
            await super().async_update()
