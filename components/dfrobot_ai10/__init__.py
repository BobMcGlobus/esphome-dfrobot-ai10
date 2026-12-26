import esphome.codegen as cg
import esphome.config_validation as cv
from esphome import automation
from esphome.components import uart
from esphome.const import CONF_ID, CONF_TRIGGER_ID

CODEOWNERS = ["@BobMcGlobus"]
DEPENDENCIES = ["uart"]

dfrobot_ai10_ns = cg.esphome_ns.namespace("dfrobot_ai10")
DFRobotAI10Component = dfrobot_ai10_ns.class_(
    "DFRobotAI10Component", cg.Component, uart.UARTDevice
)

# config key -> (trigger class name, [(type, variable name)])
TRIGGERS = {
    "on_recognized": ("RecognizedTrigger", [(cg.std_string, "name"), (cg.uint16, "uid")]),
    "on_rejected": ("RejectedTrigger", [(cg.std_string, "reason")]),
    "on_qr_scanned": ("QRScannedTrigger", [(cg.std_string, "qr_data")]),
    "on_enroll_progress": ("EnrollProgressTrigger", [(cg.std_string, "hint")]),
    "on_enrolled": ("EnrolledTrigger", [(cg.std_string, "name"), (cg.uint16, "uid")]),
    "on_enroll_failed": ("EnrollFailedTrigger", [(cg.std_string, "reason")]),
    "on_users_updated": ("UsersUpdatedTrigger", []),
}


def _trigger_schema(class_name, args):
    trigger = dfrobot_ai10_ns.class_(
        class_name, automation.Trigger.template(*[arg[0] for arg in args])
    )
    return automation.validate_automation(
        {cv.GenerateID(CONF_TRIGGER_ID): cv.declare_id(trigger)}
    )


CONFIG_SCHEMA = (
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(DFRobotAI10Component),
            **{
                cv.Optional(key): _trigger_schema(class_name, args)
                for key, (class_name, args) in TRIGGERS.items()
            },
        }
    )
    .extend(uart.UART_DEVICE_SCHEMA)
    .extend(cv.COMPONENT_SCHEMA)
)

FINAL_VALIDATE_SCHEMA = uart.final_validate_device_schema(
    "dfrobot_ai10", baud_rate=115200, require_tx=True, require_rx=True
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await uart.register_uart_device(var, config)

    for key, (_, args) in TRIGGERS.items():
        for conf in config.get(key, []):
            trigger = cg.new_Pvariable(conf[CONF_TRIGGER_ID], var)
            await automation.build_automation(trigger, args, conf)
