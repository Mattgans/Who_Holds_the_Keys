
import colorsys
import html
import os
from pathlib import Path
import stat
import streamlit as st
from matter.camera_live import PREVIEW_FPS, latest_camera_frame
from matter.controller import MatterController

DEVICE_REFRESH_SECONDS = 3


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
        "implemented": True,
    },
    "Door lock": {
        "node_id": 4,
        "endpoint_id": 1,
        "implemented": True,
    },
    "Speaker": {
        "node_id": 5,
        "endpoint_id": 1,
        "implemented": True,
    },
    "Camera": {
        "node_id": 6,
        "endpoint_id": 1,
        "implemented": True,
    },
    "Window contact sensor": {
        "node_id": 7,
        "endpoint_id": 1,
        "implemented": True,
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
            width="stretch",
        ):
            controller.turn_on()

    with col2:
        if st.button(
            "Turn Off",
            key=f"{prefix}_off",
            width="stretch",
        ):
            controller.turn_off()

    with col3:
        st.button(
            "Refresh",
            key=f"{prefix}_refresh",
            width="stretch",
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

    st.html(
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
        """
    )


def render_color_light():
    controller = get_controller("Color-changing light")

    st.subheader("Living Room Light")
    st.caption("Color-changing light | Node 1 | Endpoint 1")

    render_power_controls(controller, "light")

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
                width="stretch",
            ):
                controller.set_color(*values)

    state = controller.get_light_state()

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

    render_bulb(
        state["on"],
        state["hue"],
        state["saturation"],
        state["brightness"],
    )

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

    col3.metric("Hue", state["hue"])
    col4.metric("Saturation", state["saturation"])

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

    render_power_controls(controller, "plug")

    is_on = controller.get_state()

    render_plug_visual(is_on)

    st.markdown("#### Device telemetry")

    col1, col2, col3 = st.columns(3)

    col1.metric("Power", "ON" if is_on else "OFF")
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

def convert_temperature(temperature, unit):
    if unit == "F":
        return temperature * 9 / 5 + 32

    return temperature


def to_celsius(temperature, unit):
    if unit == "F":
        return (temperature - 32) * 5 / 9

    return temperature


def format_temperature(temperature, unit):
    converted = convert_temperature(temperature, unit)
    return f"{converted:.1f}°{unit}"


def render_thermostat_visual(state, unit):
    mode = state["mode"]

    colors = {
        "Off": "#9ca3af",
        "Heat": "#f97316",
        "Cool": "#60a5fa",
        "Auto": "#34d399",
    }

    color = colors.get(mode, "#9ca3af")

    temperature = format_temperature(
        state["temperature"], unit
    )

    heating = format_temperature(
        state["heating_setpoint"], unit
    )

    cooling = format_temperature(
        state["cooling_setpoint"], unit
    )

    safe_mode = html.escape(mode.upper())

    st.html(
        f"""
        <div style="
            background-color: #20242b;
            border-radius: 15px;
            padding: 35px;
            text-align: center;
        ">
            <div style="
                width: 270px;
                height: 270px;
                max-width: 100%;
                border-radius: 50%;
                background: #17191d;
                border: 12px solid #484e57;
                box-shadow: 0 0 25px {color}55;
                margin: auto;
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                box-sizing: border-box;
            ">
                <div style="
                    color: #9ca3af;
                    font-size: 12px;
                    letter-spacing: 1px;
                ">
                    ROOM TEMPERATURE
                </div>

                <div style="
                    color: white;
                    font-size: 54px;
                    font-weight: 500;
                    line-height: 1.4;
                ">
                    {temperature}
                </div>

                <div style="
                    color: {color};
                    font-size: 18px;
                    font-weight: bold;
                ">
                    {safe_mode}
                </div>

                <div style="
                    color: #d1d5db;
                    font-size: 12px;
                    margin-top: 12px;
                ">
                    Heat {heating} | Cool {cooling}
                </div>
            </div>
        </div>
        """
    )


def render_thermostat():
    controller = get_controller("Thermostat")

    st.subheader("Thermostat")
    st.caption("Virtual Thermostat | Node 3 | Endpoint 1")

    col1, col2 = st.columns(2)

    with col1:
        unit = st.radio(
            "Temperature unit",
            ["F", "C"],
            format_func=lambda value: f"°{value}",
            horizontal=True,
            key="thermostat_unit",
        )

    with col2:
        st.button(
            "Refresh",
            key="thermostat_refresh",
            width="stretch",
        )

    # Read actual Matter attributes
    state = controller.get_thermostat_state()
    limits = state["limits"]

    render_thermostat_visual(state, unit)

    # Operating mode
    st.markdown("#### Operating mode")

    modes = ["Off", "Heat", "Cool", "Auto"]

    mode_columns = st.columns(len(modes))

    for column, mode in zip(mode_columns, modes):
        with column:
            if st.button(
                mode,
                key=f"thermostat_mode_{mode}",
                type=(
                    "primary"
                    if state["mode"] == mode
                    else "secondary"
                ),
                width="stretch",
            ):
                controller.set_thermostat_mode(mode)
                st.rerun()

    # Temperature controls
    st.markdown("#### Temperature controls")

    heat_min = limits["min_heat"]

    heat_max = min(
        limits["max_heat"],
        state["cooling_setpoint"] - limits["deadband"],
    )

    cool_min = max(
        limits["min_cool"],
        state["heating_setpoint"] + limits["deadband"],
    )

    cool_max = limits["max_cool"]

    heating_column, cooling_column = st.columns(2)

    # Heating target
    with heating_column:
        with st.form("heating_setpoint_form"):
            st.markdown("**Heating target**")

            if heat_min <= heat_max:
                minimum = round(
                    convert_temperature(heat_min, unit), 2
                )

                maximum = round(
                    convert_temperature(heat_max, unit), 2
                )

                current = round(
                    convert_temperature(
                        state["heating_setpoint"], unit
                    ),
                    2,
                )

                heating = st.number_input(
                    f"Heating temperature (°{unit})",
                    min_value=minimum,
                    max_value=maximum,
                    value=min(max(current, minimum), maximum),
                    step=0.5,
                    format="%.2f",
                    key=f"heating_{unit}_{current}",
                )

                if st.form_submit_button(
                    "Apply Heating Target"
                ):
                    try:
                        controller.set_heating_setpoint(
                            round(to_celsius(heating, unit), 2)
                        )
                        st.rerun()

                    except ValueError as error:
                        st.warning(str(error))

            else:
                st.warning("No valid heating target available.")
                st.form_submit_button(
                    "Apply Heating Target",
                    disabled=True,
                )

    # Cooling target
    with cooling_column:
        with st.form("cooling_setpoint_form"):
            st.markdown("**Cooling target**")

            if cool_min <= cool_max:
                minimum = round(
                    convert_temperature(cool_min, unit), 2
                )

                maximum = round(
                    convert_temperature(cool_max, unit), 2
                )

                current = round(
                    convert_temperature(
                        state["cooling_setpoint"], unit
                    ),
                    2,
                )

                cooling = st.number_input(
                    f"Cooling temperature (°{unit})",
                    min_value=minimum,
                    max_value=maximum,
                    value=min(max(current, minimum), maximum),
                    step=0.5,
                    format="%.2f",
                    key=f"cooling_{unit}_{current}",
                )

                if st.form_submit_button(
                    "Apply Cooling Target"
                ):
                    try:
                        controller.set_cooling_setpoint(
                            round(to_celsius(cooling, unit), 2)
                        )
                        st.rerun()

                    except ValueError as error:
                        st.warning(str(error))

            else:
                st.warning("No valid cooling target available.")
                st.form_submit_button(
                    "Apply Cooling Target",
                    disabled=True,
                )

    # Device telemetry
    st.markdown("#### Device telemetry")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Room Temperature",
        format_temperature(state["temperature"], unit),
    )

    col2.metric(
        "Heating Target",
        format_temperature(
            state["heating_setpoint"], unit
        ),
    )

    col3.metric(
        "Cooling Target",
        format_temperature(
            state["cooling_setpoint"], unit
        ),
    )

    col4.metric(
        "System Mode",
        state["mode"],
    )

    # Device constraints
    with st.expander("Temperature Limits"):
        st.write({
            "Minimum heating": format_temperature(
                limits["min_heat"], unit
            ),
            "Maximum heating": format_temperature(
                limits["max_heat"], unit
            ),
            "Minimum cooling": format_temperature(
                limits["min_cool"], unit
            ),
            "Maximum cooling": format_temperature(
                limits["max_cool"], unit
            ),
            "Minimum deadband": (
                f'{limits["deadband"] * 1.8:.1f}°F'
                if unit == "F"
                else f'{limits["deadband"]:.1f}°C'
            ),
        })

    with st.expander("Raw Matter Attributes"):
        st.json(state)

    st.caption(
        "Room temperature is read from the Matter device. "
        "Changing a target temperature does not necessarily "
        "change the simulated room temperature."
    )


# ==================================================
# DEVICE 4: DOOR LOCK
# ==================================================

def render_door_lock_visual(lock_state: int | None):
    indicator_colors: dict[int | None, str] = {
        0: "#fbbf24",  # Not fully locked
        1: "#4ade80",  # Locked
        2: "#fb923c",  # Unlocked
        3: "#fbbf24",  # Unlatched
    }
    indicator = indicator_colors.get(lock_state, "#94a3b8")

    swing_angle = 58 if lock_state == 2 else 0

    panel_style = (
        "position: absolute; left: 10%; right: 23%; border: 2px solid #191d23;"
        "border-radius: 4px; box-shadow: 0 1px #ffffff26, inset 0 2px 6px #0007;"
    )

    st.html(f"""
        <div aria-hidden="true" style="display: grid; place-items: center;
            padding: 26px 16px 20px; border-radius: 16px;
            background: radial-gradient(ellipse at 50% 10%, #ece5db, #c6bba9);">
            <div style="box-sizing: border-box; position: relative;
                width: min(100%, 186px); aspect-ratio: 186 / 286;
                border: 9px solid #e9e1d4; border-bottom-width: 5px;
                border-radius: 5px 5px 2px 2px;
                background: linear-gradient(165deg, #202a33, #46535b 77%, #977c61 78%, #5a4635);
                box-shadow: 0 11px 22px #36261955, inset 0 0 8px #111820;
                perspective: 430px;">
                <div style="position: absolute; inset: 0; border-radius: 2px;
                    background: linear-gradient(105deg, #35424c, #253039 65%, #202730);
                    box-shadow: inset 0 0 0 2px #111820;
                    transform-origin: left center; transform: rotateY({swing_angle}deg);">
                    <div style="{panel_style} top: 7%; height: 36%;
                        background: linear-gradient(145deg, #7191a0, #2c4655);
                        box-shadow: 0 0 0 3px #38454f, inset 0 2px 6px #0007;
                        display: grid; grid-template-columns: 1fr 1fr; gap: 3px;">
                        <div style="background: linear-gradient(150deg, #ffffff35, transparent 70%);"></div>
                        <div style="border-left: 3px solid #26313a;
                            background: linear-gradient(150deg, #ffffff35, transparent 70%);"></div>
                    </div>
                    <div style="{panel_style} top: 49%; height: 17%;"></div>
                    <div style="{panel_style} top: 72%; height: 21%;"></div>
                    <div style="position: absolute; top: 44%; right: 5%;
                        width: 12%; height: 15%; border-radius: 5px;
                        display: grid; place-items: center; border: 1px solid #707a80;
                        background: linear-gradient(135deg, #3f464d, #14191e);">
                        <div style="width: 6px; height: 6px; border-radius: 50%;
                            background: {indicator}; box-shadow: 0 0 7px {indicator};"></div>
                    </div>
                    <div style="position: absolute; top: 62%; right: 5%;
                        width: 19%; height: 5px; border-radius: 4px;
                        background: linear-gradient(#eee0c4, #af9160);
                        box-shadow: 0 2px 3px #14191e;"></div>
                </div>
            </div>
        </div>
    """)


def render_door_lock():
    st.subheader("Front Door Lock")
    controller = get_controller("Door lock")
    lock, unlock, refresh = st.columns(3)
    expected_state = None

    if lock.button("Lock", key="door_lock_lock"):
        controller.lock_door()
        expected_state = 1
    if unlock.button("Unlock", key="door_lock_unlock"):
        controller.unlock_door()
        expected_state = 2
    refresh.button("Refresh", key="door_lock_refresh")

    state = controller.get_door_lock_state()
    if expected_state is not None and state["lock_state"] != expected_state:
        st.warning("Matter readback did not confirm the requested lock state.")

    render_door_lock_visual(state["lock_state"])

    status, node, endpoint = st.columns(3)
    status.metric("Lock state", state["status"])
    node.metric("Node ID", state["node_id"])
    endpoint.metric("Endpoint ID", state["endpoint_id"])

    with st.expander("Raw Matter Attributes"):
        st.json({"LockState": state["lock_state"]})


# ==================================================
# DEVICE 5: SPEAKER
# ==================================================

def render_speaker():
    st.subheader("Speaker")
    st.caption("Matter speaker | Node 5 | Endpoint 1")
    controller = get_controller("Speaker")
    on, off, refresh = st.columns(3)
    if on.button("Turn on", key="speaker_on", width="stretch"):
        controller.turn_on()
    if off.button("Turn off", key="speaker_off", width="stretch"):
        controller.turn_off()
    refresh.button("Refresh", key="speaker_refresh", width="stretch")

    is_on = controller.get_state()
    level = controller.get_speaker_volume()
    minimum, maximum = controller.get_speaker_volume_limits()

    with st.container(border=True):
        power, volume = st.columns(2)
        power.metric("Power", "On" if is_on else "Off")
        volume_readback = volume.empty()

        if minimum < maximum:
            with st.form("speaker_volume_form"):
                target = st.slider(
                    "Volume level", min_value=minimum, max_value=maximum,
                    value=min(maximum, max(minimum, level)), disabled=not is_on,
                )
                if st.form_submit_button("Apply volume", disabled=not is_on):
                    controller.set_speaker_volume(target)
                    level = controller.get_speaker_volume()
                    if level != target:
                        st.warning("Matter readback did not confirm the requested volume.")

        volume_readback.metric("Volume level", f"{level} / {maximum}")

    if st.button("Play test chime", key="speaker_test_chime"):
        chime = MatterController(node_id=controller.node_id, endpoint_id=2)
        try:
            chime.play_test_chime()
        except RuntimeError as error:
            if "UNSUPPORTED_ENDPOINT" not in str(error):
                raise
            st.warning("Restart the speaker simulator with both device flags, including `--device chime:2`.")
        else:
            if is_on:
                st.success("The simulator accepted the chime command.")
            else:
                st.info("The simulator accepted the chime command. The speaker is off.")

    with st.expander("Raw Matter Attributes"):
        st.json({"OnOff": is_on, "CurrentLevel": level, "MinLevel": minimum, "MaxLevel": maximum})


# ==================================================
# DEVICE 6: CAMERA
# ==================================================

@st.fragment(run_every=1 / PREVIEW_FPS)
def render_camera_live_feed():
    frame = latest_camera_frame()
    if frame:
        st.image(frame, width=640, alt="Live video from the Matter camera")
    else:
        st.info("Waiting for video. Start live view in the camera controller.")


def render_camera():
    st.subheader("Camera")
    st.caption("Matter camera | Node 6 | Endpoint 1")
    mode = st.segmented_control("Camera view", ["Live view", "Snapshot"], default="Live view")
    if mode == "Live view":
        render_camera_live_feed()
        return
    if st.button("Capture snapshot", key="camera_snapshot"):
        controller = get_controller("Camera")
        with st.spinner("Capturing snapshot…"):
            image = controller.capture_camera_snapshot()
        st.image(image, width=640, alt="Snapshot from the Matter camera")


# ==================================================
# DEVICE 7: WINDOW CONTACT SENSOR
# ==================================================

def simulate_window_contact(is_closed: bool):
    pipe = Path.home() / "matter-storage" / "window-contact-sensor" / "sim.pipe"
    state = "true" if is_closed else "false"
    event = f'{{"Name":"SetBooleanState","EndpointId":1,"NewState":{state}}}\n'
    fd = os.open(pipe, os.O_WRONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "wb") as destination:
        if not stat.S_ISFIFO(os.fstat(destination.fileno()).st_mode):
            raise OSError("Window simulator path is not a named pipe")
        destination.write(event.encode("utf-8"))


def request_window_position():
    st.session_state["window_contact_requested"] = st.session_state["window_contact_slider"]


def render_window_sensor():
    st.subheader("Window contact sensor")
    st.caption("Matter contact sensor | Node 7 | Endpoint 1")
    st.button("Refresh", key="window_contact_refresh")

    controller = get_controller("Window contact sensor")
    requested = st.session_state.pop("window_contact_requested", None)
    if requested is not None:
        try:
            simulate_window_contact(requested == "Closed")
        except OSError:
            st.warning("Simulator pipe unavailable. Check the window sensor launch command in Terminal 11.")
            requested = None

    is_closed = controller.get_window_contact_closed()
    if requested is not None:
        for _ in range(2):
            if is_closed == (requested == "Closed"):
                break
            is_closed = controller.get_window_contact_closed()
        if is_closed != (requested == "Closed"):
            st.warning("Matter readback has not confirmed the requested window position.")

    position = "Closed" if is_closed else "Open"
    st.session_state["window_contact_slider"] = position
    st.select_slider(
        "Simulate window position", ["Closed", "Open"],
        key="window_contact_slider", on_change=request_window_position,
    )
    st.metric("Window", position)

    slide_offset = 0 if is_closed else -46
    indicator = "#4ade80" if is_closed else "#fb923c"
    st.html(f"""
        <div aria-hidden="true" style="display: grid; place-items: center;
            padding: 26px; border-radius: 16px; background: #e7e2d9;">
            <div style="box-sizing: border-box; position: relative;
                width: min(100%, 240px); aspect-ratio: 4 / 3; overflow: hidden;
                border: 9px solid #f8f4eb; border-bottom-width: 13px;
                background: linear-gradient(#8bb6ce, #dfeaf0 66%, #75a382 67%, #426e55);
                box-shadow: 0 6px 14px #322a2440;">
                <div style="position: absolute; inset: 0; border: 5px solid #2d3f4c;
                    background: linear-gradient(145deg, #cae9f39c, #4a789b80);
                    transform: translateX({slide_offset}%);
                    display: grid; grid-template-columns: 1fr 1fr;">
                    <div style="border-right: 3px solid #2d3f4c;"></div>
                    <div></div>
                </div>
                <div style="position: absolute; right: 3%; top: 12%; width: 14px;
                    height: 28px; border-radius: 4px; background: #26343f;
                    display: grid; place-items: center;">
                    <div style="width: 6px; height: 6px; border-radius: 50%;
                        background: {indicator};"></div>
                </div>
            </div>
        </div>
    """)

    with st.expander("Raw Matter Attributes"):
        st.json({"StateValue": is_closed})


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


def render_device(device):
    try:
        DEVICE_RENDERERS[device]()
    except Exception as error:
        st.error(f"Unable to communicate with {device}.")
        with st.expander("Error details"):
            st.code(str(error))


@st.fragment(run_every=DEVICE_REFRESH_SECONDS)
def render_live_device(device):
    render_device(device)


# ==================================================
# SIDEBAR NAVIGATION
# ==================================================

st.sidebar.title("Smart Home Devices")

device_names = list(DEVICES)
requested_device = st.query_params.get("device")
selected_index = (
    device_names.index(requested_device)
    if requested_device in device_names
    else 0
)
device = st.sidebar.radio(
    "Select a device",
    device_names,
    index=selected_index,
)
auto_refresh = st.sidebar.toggle(
    "Auto-refresh device state",
    value=True,
    key="auto_refresh_device_state",
    help="Read the selected device every three seconds. Camera Live view refreshes separately.",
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

if auto_refresh and device != "Camera":
    render_live_device(device)
else:
    render_device(device)


# ==================================================
# FOOTER
# ==================================================

st.divider()
st.caption(
    "Who Holds the Keys | Synthetic Matter Security Testbed"
)
