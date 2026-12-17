import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.const import CONF_ID, ENTITY_CATEGORY_DIAGNOSTIC
from esphome.components.esp32 import add_idf_component, add_idf_sdkconfig_option
from esphome.components import sensor, text_sensor

# ESPHome 2026.9.0 added esp_http_server to the ESP-IDF components that are
# excluded from the build by default. include_builtin_idf_component only exists
# from ESPHome 2026.2.0 on, so keep the import optional.
try:
    from esphome.components.esp32 import include_builtin_idf_component
except ImportError:
    include_builtin_idf_component = None

# idf_version only exists from ESPHome 2026.4.0 on; older versions default to ESP-IDF 5.
try:
    from esphome.components.esp32 import idf_version
except ImportError:
    idf_version = None

DEPENDENCIES = ["network"]
AUTO_LOAD = ["sensor", "text_sensor"]
CODEOWNERS = []

usb_bridge_ns = cg.esphome_ns.namespace("usb_bridge")
UsbBridgeComponent = usb_bridge_ns.class_("UsbBridgeComponent", cg.Component)

CONF_DEVICES_SENSOR = "devices_connected"
CONF_FIRMWARE_SENSOR = "firmware"
CONF_CONFIG_URL_SENSOR = "config_url"
CONF_IP_ADDRESS_SENSOR = "ip_address"

# Per-device sensors (up to 8 slots)
MAX_DEVICE_SLOTS = 8
CONF_DEVICE_NAME = "device_name"
CONF_DEVICE_PORT = "device_port"
CONF_DEVICE_STATUS = "device_status"
CONF_DEVICE_BAUD = "device_baud"

DEVICE_SENSOR_SCHEMA = cv.Schema(
    {
        cv.Required(CONF_DEVICE_NAME): text_sensor.text_sensor_schema(
            icon="mdi:usb",
        ),
        cv.Required(CONF_DEVICE_PORT): text_sensor.text_sensor_schema(
            icon="mdi:lan-connect",
        ),
        cv.Required(CONF_DEVICE_STATUS): text_sensor.text_sensor_schema(
            icon="mdi:lan-check",
        ),
        cv.Optional(CONF_DEVICE_BAUD): text_sensor.text_sensor_schema(
            icon="mdi:speedometer",
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
        ),
    }
)

CONF_DEVICES = "devices"

CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(UsbBridgeComponent),
        cv.Optional(CONF_DEVICES_SENSOR): sensor.sensor_schema(
            icon="mdi:usb",
            accuracy_decimals=0,
            state_class="measurement",
        ),
        cv.Optional(CONF_FIRMWARE_SENSOR): text_sensor.text_sensor_schema(
            icon="mdi:chip",
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
        ),
        cv.Optional(CONF_CONFIG_URL_SENSOR): text_sensor.text_sensor_schema(
            icon="mdi:web",
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
        ),
        cv.Optional(CONF_IP_ADDRESS_SENSOR): text_sensor.text_sensor_schema(
            icon="mdi:ip-network",
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
        ),
        cv.Optional(CONF_DEVICES): cv.All(
            cv.ensure_list(DEVICE_SENSOR_SCHEMA),
            cv.Length(max=MAX_DEVICE_SLOTS),
        ),
    }
).extend(cv.COMPONENT_SCHEMA)

async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)

    # Create sensors via codegen (proper ESPHome way)
    if CONF_DEVICES_SENSOR in config:
        sens = await sensor.new_sensor(config[CONF_DEVICES_SENSOR])
        cg.add(var.set_devices_sensor(sens))

    if CONF_FIRMWARE_SENSOR in config:
        sens = await text_sensor.new_text_sensor(config[CONF_FIRMWARE_SENSOR])
        cg.add(var.set_firmware_sensor(sens))

    if CONF_CONFIG_URL_SENSOR in config:
        sens = await text_sensor.new_text_sensor(config[CONF_CONFIG_URL_SENSOR])
        cg.add(var.set_config_url_sensor(sens))

    if CONF_IP_ADDRESS_SENSOR in config:
        sens = await text_sensor.new_text_sensor(config[CONF_IP_ADDRESS_SENSOR])
        cg.add(var.set_ip_address_sensor(sens))

    # Per-device sensor slots
    if CONF_DEVICES in config:
        for i, dev_conf in enumerate(config[CONF_DEVICES]):
            name_sens = await text_sensor.new_text_sensor(dev_conf[CONF_DEVICE_NAME])
            cg.add(var.set_device_name_sensor(i, name_sens))
            port_sens = await text_sensor.new_text_sensor(dev_conf[CONF_DEVICE_PORT])
            cg.add(var.set_device_port_sensor(i, port_sens))
            status_sens = await text_sensor.new_text_sensor(dev_conf[CONF_DEVICE_STATUS])
            cg.add(var.set_device_status_sensor(i, status_sens))
            if CONF_DEVICE_BAUD in dev_conf:
                baud_sens = await text_sensor.new_text_sensor(dev_conf[CONF_DEVICE_BAUD])
                cg.add(var.set_device_baud_sensor(i, baud_sens))

    # Tell ESPHome API that our config UI is on port 80
    # so HA shows the "Visit" button on the device page.
    # The API response uses: #ifdef USE_WEBSERVER → resp.webserver_port = USE_WEBSERVER_PORT
    cg.add_define("USE_WEBSERVER")
    cg.add_define("USE_WEBSERVER_PORT", 80)

    # USB host on ESP32-S3
    # ESP-IDF 6.0 moved the USB host stack out of the IDF into a managed component.
    if idf_version is not None and idf_version() >= cv.Version(6, 0, 0):
        add_idf_component(name="espressif/usb", ref="1.6.1")
        # IDF 6 default is 30 ms: devices behind a hub that aren't ready after the
        # first port reset fail enumeration for good. 100 ms matches ESPHome's usb_host.
        add_idf_sdkconfig_option("CONFIG_USB_HOST_EXT_PORT_RESET_RECOVERY_DELAY_MS", 100)
    add_idf_sdkconfig_option("CONFIG_USB_OTG_SUPPORTED", True)
    add_idf_sdkconfig_option("CONFIG_USB_HOST_CONTROL_TRANSFER_MAX_SIZE", 1024)

    # HTTP server for config web UI (port 81)
    # Without this, web_ui.h dies on ESPHome 2026.9.0+ with
    # "fatal error: esp_http_server.h: No such file or directory" because the
    # component is neither built nor listed in the REQUIRES of "src".
    if include_builtin_idf_component is not None:
        include_builtin_idf_component("esp_http_server")
    add_idf_sdkconfig_option("CONFIG_HTTPD_MAX_REQ_HDR_LEN", 1024)
    # Default lwIP socket count is low; TCP listeners + httpd + HA polling can hit ENFILE (errno 23) on accept().
    add_idf_sdkconfig_option("CONFIG_LWIP_MAX_SOCKETS", 20)

    # Enable native hub support
    add_idf_sdkconfig_option("CONFIG_USB_HOST_HUBS_SUPPORTED", True)
    add_idf_sdkconfig_option("CONFIG_USB_HOST_HUB_MULTI_LEVEL", True)
    # Required: enum_filter_cb field only exists in usb_host_config_t when enabled.
    # Without this, the struct layout is wrong and usb_host_install() silently fails.
    add_idf_sdkconfig_option("CONFIG_USB_HOST_ENABLE_ENUM_FILTER_CALLBACK", True)

    # PSRAM can cause USB host interrupts to be missed (ESP-IDF #9519).
    add_idf_sdkconfig_option("CONFIG_SPIRAM", False)
    add_idf_sdkconfig_option("CONFIG_ESP32S3_SPIRAM_SUPPORT", False)
