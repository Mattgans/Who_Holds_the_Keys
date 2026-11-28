
import colorsys
import streamlit as st
from matter.controller import MatterController


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Who Holds the Keys",
    layout="wide",
)

st.title("Who Holds the Keys")
st.caption("Synthetic Matter Smart Home Testbed")


# ==================================================
# DEVICE CONFIGURATION
# ==================================================

DEVICES = {
    "Color-changing light": {
        "node_id": 1,
        "endpoint_id": 1,
        "implemented": True,
    },
    "Smart plug": {
        "node_id": 2,
        "endpoint_id": 1,
        "implemented": True,
    },
    "Thermostat": {
        "node_id": 3,
        "endpoint_id": 1,
        "implemented": False,
    },
    "Door lock": {
        "node_id": 4,
        "endpoint_id": 1,
        "implemented": False,
    },
    "Speaker": {
        "node_id": 5,
        "endpoint_id": 1,
        "implemented": False,
    },
    "Camera": {
        "node_id": 6,
        "endpoint_id": 1,
        "implemented": False,
    },
    "Window contact sensor": {
        "node_id": 7,
        "endpoint_id": 1,
        "implemented": False,
    },
}


def get_controller(device_name):
    config = DEVICES[device_name]

    return MatterController(
        node_id=config["node_id"],
        endpoint_id=config["endpoint_id"],
    )


# ==================================================
# SHARED POWER CONTROLS
# ==================================================

def render_power_controls(controller, prefix):
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button(
            "Turn On",
            key=f"{prefix}_on",
            use_container_width=True,
        ):
            controller.turn_on()

    with col2:
        if st.button(
            "Turn Off",
            key=f"{prefix}_off",
            use_container_width=True,
        ):
            controller.turn_off()

    with col3:
        st.button(
            "Refresh",
            key=f"{prefix}_refresh",
            use_container_width=True,
        )


# ==================================================
# DEVICE 1: COLOR-CHANGING LIGHT
# ==================================================

def render_bulb(is_on, hue, saturation, brightness):
    if is_on:
        r, g, b = colorsys.hsv_to_rgb(
            hue / 254,
            saturation / 254,
            brightness / 254,
        )

        color = (
            f"rgb({int(r * 255)}, "
            f"{int(g * 255)}, "
            f"{int(b * 255)})"
        )

        glow = f"0 0 50px {color}"

    else:
        color = "#626773"
        glow = "none"

    st.markdown(
        f"""
        <div style="
            background-color: #20242b;
            border-radius: 15px;
            padding: 35px;
            text-align: center;
        ">
            <div style="
                width: 120px;
                height: 120px;
                background-color: {color};
                border-radius: 50%;
                margin: auto;
                box-shadow: {glow};
            "></div>

            <div style="
                width: 50px;
                height: 35px;
                background-color: #9ca3af;
                border-radius: 0 0 10px 10px;
                margin: auto;
            "></div>

            <h3 style="color: white;">
                {"ON" if is_on else "OFF"}
            </h3>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_color_light():
    controller = get_controller("Color-changing light")

    st.subheader("Living Room Light")
    st.caption("Color-changing light | Node 1 | Endpoint 1")

    # Power controls
    render_power_controls(controller, "light")

    # Color presets
    st.markdown("#### Color presets")

    colors = {
        "Red": (0, 254),
        "Yellow": (42, 254),
        "Green": (85, 254),
        "Cyan": (127, 254),
        "Blue": (170, 254),
        "Purple": (191, 254),
        "White": (0, 0),
    }

    columns = st.columns(len(colors))

    for column, (name, values) in zip(
        columns, colors.items()
    ):
        with column:
            if st.button(
                name,
                key=f"light_color_{name}",
                use_container_width=True,
            ):
                controller.set_color(*values)

    # Read actual Matter device state
    state = controller.get_light_state()

    # Custom color controls
    with st.form("custom_color_form"):
        st.markdown("#### Custom color")

        hue = st.slider(
            "Hue",
            min_value=0,
            max_value=254,
            value=state["hue"],
        )

        saturation = st.slider(
            "Saturation",
            min_value=0,
            max_value=254,
            value=state["saturation"],
        )

        if st.form_submit_button("Apply Color"):
            controller.set_color(hue, saturation)
            st.rerun()

    # Brightness controls
    with st.form("brightness_form"):
        st.markdown("#### Brightness")

        brightness = st.slider(
            "Brightness (%)",
            min_value=1,
            max_value=100,
            value=max(
                1,
                round(state["brightness"] / 254 * 100),
            ),
        )

        if st.form_submit_button("Apply Brightness"):
            controller.set_brightness(
                round(brightness / 100 * 254)
            )
            st.rerun()

    # Bulb visualization
    render_bulb(
        state["on"],
        state["hue"],
        state["saturation"],
        state["brightness"],
    )

    # Device telemetry
    st.markdown("#### Device telemetry")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Power",
        "ON" if state["on"] else "OFF",
    )

    col2.metric(
        "Brightness",
        f'{round(state["brightness"] / 254 * 100)}%',
    )

    col3.metric(
        "Hue",
        state["hue"],
    )

    col4.metric(
        "Saturation",
        state["saturation"],
    )

    with st.expander("Raw Matter Attributes"):
        st.json(state)


# ==================================================
# DEVICE 2: SMART PLUG
# ==================================================


def render_plug_visual(is_on):
    color = "#22c55e" if is_on else "#808080"
    glow = f"0 0 20px {color}" if is_on else "none"
    status = "ON" if is_on else "OFF"

    st.html(
        f"""
        <div style="
            background-color: #20242b;
            border-radius: 15px;
            padding: 35px;
            text-align: center;
        ">
            <div style="
                width: 140px;
                height: 190px;
                background: #eceef0;
                border-radius: 20px;
                margin: auto;
                padding: 20px;
                box-sizing: border-box;
            ">
                <div style="
                    width: 100px;
                    height: 100px;
                    background: #d1d5db;
                    border-radius: 50%;
                    margin: auto;
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    gap: 20px;
                ">
                    <div style="
                        width: 10px;
                        height: 30px;
                        background: #333333;
                        border-radius: 3px;
                    "></div>
                    <div style="
                        width: 10px;
                        height: 30px;
                        background: #333333;
                        border-radius: 3px;
                    "></div>
                </div>
                <div style="
                    width: 12px;
                    height: 12px;
                    background: {color};
                    box-shadow: {glow};
                    border-radius: 50%;
                    margin: 15px auto;
                "></div>
                <div style="
                    color: #626773;
                    font-size: 10px;
                    font-weight: bold;
                ">
                    SMART PLUG
                </div>
            </div>
            <h3 style="color: white;">
                {status}
            </h3>
        </div>
        """
    )



def render_smart_plug():
    controller = get_controller("Smart plug")

    st.subheader("Smart Plug")
    st.caption("On/Off Plug-in Unit | Node 2 | Endpoint 1")

    # Power controls
    render_power_controls(controller, "plug")

    # Read actual Matter device state
    is_on = controller.get_state()

    # Smart plug visualization
    render_plug_visual(is_on)

    # Device telemetry
    st.markdown("#### Device telemetry")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Power",
        "ON" if is_on else "OFF",
    )

    col2.metric("Node ID", 2)
    col3.metric("Endpoint ID", 1)

    with st.expander("Raw Matter Attributes"):
        st.json({
            "device": "Smart Plug",
            "device_type": "On/Off Plug-in Unit",
            "protocol": "Matter",
            "node_id": 2,
            "endpoint_id": 1,
            "on": is_on,
        })


# ==================================================
# DEVICE 3: THERMOSTAT
# ==================================================

def render_thermostat():
    st.subheader("Thermostat")
    st.info("This device has not been implemented yet.")


# ==================================================
# DEVICE 4: DOOR LOCK
# ==================================================

def render_door_lock():
    st.subheader("Door Lock")
    st.info("This device has not been implemented yet.")


# ==================================================
# DEVICE 5: SPEAKER
# ==================================================

def render_speaker():
    st.subheader("Speaker")
    st.info("This device has not been implemented yet.")


# ==================================================
# DEVICE 6: CAMERA
# ==================================================

def render_camera():
    st.subheader("Camera")
    st.info("This device has not been implemented yet.")


# ==================================================
# DEVICE 7: WINDOW CONTACT SENSOR
# ==================================================

def render_window_sensor():
    st.subheader("Window Contact Sensor")
    st.info("This device has not been implemented yet.")


# ==================================================
# DEVICE ROUTING
# ==================================================

DEVICE_RENDERERS = {
    "Color-changing light": render_color_light,
    "Smart plug": render_smart_plug,
    "Thermostat": render_thermostat,
    "Door lock": render_door_lock,
    "Speaker": render_speaker,
    "Camera": render_camera,
    "Window contact sensor": render_window_sensor,
}


# ==================================================
# SIDEBAR NAVIGATION
# ==================================================

st.sidebar.title("Smart Home Devices")

device = st.sidebar.radio(
    "Select a device",
    list(DEVICES.keys()),
)

st.sidebar.divider()

implemented_count = sum(
    config["implemented"]
    for config in DEVICES.values()
)

total_count = len(DEVICES)

st.sidebar.markdown("### Implementation Progress")

st.sidebar.progress(
    implemented_count / total_count
)

st.sidebar.caption(
    f"{implemented_count} of {total_count} devices implemented"
)

for name, config in DEVICES.items():
    if config["implemented"]:
        st.sidebar.markdown(f":green[●] {name}")
    else:
        st.sidebar.markdown(f":gray[○] {name}")


# ==================================================
# RENDER SELECTED DEVICE
# ==================================================

try:
    DEVICE_RENDERERS[device]()

except Exception as error:
    st.error(
        f"Unable to communicate with {device}."
    )

    with st.expander("Error details"):
        st.code(str(error))


# ==================================================
# FOOTER
# ==================================================

st.divider()
st.caption(
    "Who Holds the Keys | Synthetic Matter Security Testbed"
)
