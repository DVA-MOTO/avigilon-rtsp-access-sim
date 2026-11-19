# Avigilon Unity Video & Alta Video Integration Guide

## 1. Network & Time Synchronization Prerequisites
- **Clock Alignment (Critical)**: Configure Windows Time (`w32time`) on the simulator host, the Avigilon Unity Video server / Alta Cloud Connector, and the Mercury MP1501 / OP-CR-SDC panels to sync with the same **NTP server**. This ensures access control badge timestamps align within milliseconds of recorded video frames.
- **LAN IP Address**: Use the host machine's LAN IPv4 address shown in the stream card's RTSP URL (do not use `127.0.0.1` when connecting from a separate VMS server).

## 2. Connecting to Avigilon Unity Video (On-Premises)
### Method A: ONVIF Profile S Auto-Discovery
1. Open **Avigilon Unity Client** -> **Site Setup** -> **Connect/Disconnect Devices**.
2. If UDP port `3702` is free on the simulator host, Unity discovers **`AvigilonSim RTSP-Access-Bridge`** automatically.
3. Click **Connect**, select **ONVIF**, and leave credentials blank (or enter any non-empty placeholder if required by client UI). Each enabled stream slug appears as a distinct camera profile.

### Method B: Generic RTSP Registration (Works on Any Port, e.g. 8555)
1. In **Unity Client** -> **Connect/Disconnect Devices**, click **Find Device**.
2. Set **Device Type** to **Generic RTSP**.
3. Enter the exact **Stream URI** copied from the Simulator Web UI (for example: `rtsp://192.168.1.50:8555/cam1`).
4. Set **Transport Protocol** to **TCP** (recommended for zero packet loss) and click **Connect**.

### Linking the Simulated Camera to the Door in Unity Access / ACM
1. In **Avigilon Unity Access (ACM)** or **Unity Video Door Configuration**, associate the newly added RTSP camera with the door controlled by your **Mercury MP1501** or **Avigilon OP-CR-SDC** reader.
2. Trigger a test swipe from the Simulator Web UI (**Fire Card Now** or via timeline playback) and verify the **Access Granted / Denied** event bookmarks directly onto the recorded video timeline.

## 3. Connecting to Avigilon Alta Video (Cloud)
1. Open the **Avigilon Alta Cloud Connector** local management console on the same LAN as the simulator.
2. Navigate to **Cameras** -> **Add Camera** -> **Manual / Generic RTSP**.
3. Paste the simulator's LAN RTSP URL (`rtsp://<HOST_IP>:<RTSP_PORT>/<slug>`) and select **H.264 / TCP**.
4. Once online in **Alta Video**, link the camera to the corresponding **Avigilon Alta / Openpath OP-CR-SDC** entry in Alta Access Control so badge events correlate with cloud video clips.