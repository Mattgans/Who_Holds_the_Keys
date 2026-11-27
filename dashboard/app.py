
import colorsys
import streamlit as st
from matter.controller import MatterController

st.set_page_config(
    page_title="Who Holds the Keys",
    layout="wide",
)

st.title("Who Holds the Keys")
st.caption("Synthetic Matter Smart Home Testbed")

# Initialize Matter device
controller = MatterController(node_id=1, endpoint_id=1)


def render_bulb(is_on, hue, saturation, brightness):
    if is_on:
        r, g, b = colorsys.hsv_to_rgb(
            hue / 254,
            saturation / 254,
            brightness / 254,
        )

        color = f"rgb({int(r*255)}, {int(g*255)}, {int(b*255)})"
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
    st.subheader("Living Room Light")
    st.caption("Color-changing light | Node 1 | Endpoint 1")

    # Power controls
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("Turn On", key="light_on",
                     use_container_width=True):
            controller.turn_on()

    with col2:
        if st.button("Turn Off", key="light_off",
                     use_container_width=True):
            controller.turn_off()

    with col3:
        st.button("Refresh", key="light_refresh",
                  use_container_width=True)

    # Preset color controls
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

    for column, (name, values) in zip(columns, colors.items()):
        with column:
            if st.button(
                name,
                key=f"light_color_{name}",
                use_container_width=True,
            ):
                controller.set_color(*values)

    # Retrieve actual device state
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

    # Visualize confirmed Matter state
    render_bulb(
        state["on"],
        state["hue"],
        state["saturation"],
        state["brightness"],
    )

    # Device telemetry
    st.markdown("#### Device telemetry")

    col1, col2, col3 = st.columns(3)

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

    with st.expander("Raw Matter Attributes"):
        st.json(state)


# Sidebar device navigation
st.sidebar.title("Smart Home Devices")

device = st.sidebar.radio(
    "Select a device",
    [
        "Color-changing light",
        "Smart plug",
        "Thermostat",
        "Door lock",
        "Speaker",
        "Camera",
        "Window contact sensor",
    ],
)

try:
    if device == "Color-changing light":
        render_color_light()
    else:
        st.subheader(device)
        st.info("This device has not been implemented yet.")

except Exception as error:
    st.error("Unable to communicate with the Matter device.")

    with st.expander("Error details"):
        st.code(str(error))
