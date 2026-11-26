
import streamlit as st

from matter.controller import MatterController

st.set_page_config(
    page_title="Who Holds the Keys",
    page_icon="🏠",
    layout="wide",
)

st.title("Who Holds the Keys")
st.caption("Synthetic Matter Smart Home Testbed")

try:
    controller = MatterController()

    st.subheader("Living Room Light")
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Turn On", use_container_width=True):
            controller.turn_on()

    with col2:
        if st.button("Turn Off", use_container_width=True):
            controller.turn_off()

    st.button("Refresh State")

    is_on = controller.get_state()

    color = "#FFD54F" if is_on else "#808080"
    glow = "#FFD54F66" if is_on else "transparent"

    st.markdown(
        f"""
        <div style="text-align:center;padding:40px;">
            <div style="
                width:120px;
                height:120px;
                border-radius:50%;
                background:{color};
                box-shadow:0 0 60px {glow};
                margin:auto;
            "></div>
            <div style="
                width:50px;
                height:35px;
                background:#555;
                margin:auto;
                border-radius:0 0 10px 10px;
            "></div>
            <h2>{"ON" if is_on else "OFF"}</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.json({
        "device": "Living Room Light",
        "protocol": "Matter",
        "node_id": 1,
        "endpoint_id": 1,
        "on_off": is_on,
    })

except Exception as error:
    st.error(str(error))
