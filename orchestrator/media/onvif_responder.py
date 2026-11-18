from __future__ import annotations

import asyncio
import contextlib
import logging
import re
import socket
import struct
from uuid import NAMESPACE_DNS, uuid4, uuid5

from fastapi import APIRouter, Request, Response

from orchestrator.storage.repositories import SimulatorRepository

logger = logging.getLogger(__name__)

WS_DISCOVERY_MCAST = "239.255.255.250"
WS_DISCOVERY_PORT = 3702


def detect_lan_ip() -> str:
    """Resolve the primary non-loopback IPv4 address used to reach the LAN."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return str(s.getsockname()[0])
    except OSError:
        return "127.0.0.1"


class _WsDiscoveryProtocol(asyncio.DatagramProtocol):
    """Responds to ONVIF WS-Discovery Probe multicast packets for Avigilon Unity auto-discovery."""

    def __init__(self, get_xaddr_fn) -> None:
        self._get_xaddr = get_xaddr_fn
        self._transport: asyncio.DatagramTransport | None = None
        self._endpoint_uuid = f"urn:uuid:{uuid5(NAMESPACE_DNS, 'avigilon-rtsp-access-simulator')}"

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self._transport = transport  # type: ignore[assignment]

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        if self._transport is None:
            return
        text = data.decode("utf-8", errors="ignore")
        if "Probe" not in text or ("NetworkVideoTransmitter" not in text and "Device" not in text):
            return

        match = re.search(r"<[^>]*MessageID[^>]*>([^<]+)</", text)
        relates_to = match.group(1).strip() if match else f"urn:uuid:{uuid4()}"
        xaddr = self._get_xaddr()

        probe_match = f"""<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"
            xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing"
            xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
            xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
  <s:Header>
    <a:MessageID>urn:uuid:{uuid4()}</a:MessageID>
    <a:RelatesTo>{relates_to}</a:RelatesTo>
    <a:To>http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous</a:To>
    <a:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/ProbeMatches</a:Action>
  </s:Header>
  <s:Body>
    <d:ProbeMatches>
      <d:ProbeMatch>
        <a:EndpointReference><a:Address>{self._endpoint_uuid}</a:Address></a:EndpointReference>
        <d:Types>dn:NetworkVideoTransmitter</d:Types>
        <d:Scopes>onvif://www.onvif.org/type/NetworkVideoTransmitter onvif://www.onvif.org/Profile/Streaming onvif://www.onvif.org/name/AvigilonSimulator</d:Scopes>
        <d:XAddrs>{xaddr}</d:XAddrs>
        <d:MetadataVersion>1</d:MetadataVersion>
      </d:ProbeMatch>
    </d:ProbeMatches>
  </s:Body>
</s:Envelope>"""
        with contextlib.suppress(OSError):
            self._transport.sendto(probe_match.encode("utf-8"), addr)


class OnvifProfileSService:
    """Provides WS-Discovery multicast responder and minimal ONVIF Profile S SOAP endpoints."""

    def __init__(self, repo: SimulatorRepository, http_port: int = 8080, rtsp_port: int = 8554) -> None:
        self._repo = repo
        self._http_port = http_port
        self._rtsp_port = rtsp_port
        self._transport: asyncio.DatagramTransport | None = None
        self.router = APIRouter(tags=["onvif"])
        self.router.add_api_route("/onvif/device_service", self._handle_soap, methods=["POST"])
        self.router.add_api_route("/onvif/media_service", self._handle_soap, methods=["POST"])

    def _service_xaddr(self) -> str:
        return f"http://{detect_lan_ip()}:{self._http_port}/onvif/device_service"

    async def start_discovery(self) -> None:
        if self._transport is not None:
            return
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("0.0.0.0", WS_DISCOVERY_PORT))
            mreq = struct.pack("=4sl", socket.inet_aton(WS_DISCOVERY_MCAST), socket.INADDR_ANY)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            sock.setblocking(False)

            loop = asyncio.get_running_loop()
            transport, _ = await loop.create_datagram_endpoint(
                lambda: _WsDiscoveryProtocol(self._service_xaddr),
                sock=sock,
            )
            self._transport = transport
            logger.info("ONVIF WS-Discovery responder listening on UDP %s:%d", WS_DISCOVERY_MCAST, WS_DISCOVERY_PORT)
        except OSError as exc:
            logger.warning("ONVIF WS-Discovery disabled (UDP 3702 unavailable: %s)", exc)

    async def stop_discovery(self) -> None:
        if self._transport is not None:
            self._transport.close()
            self._transport = None

    async def _handle_soap(self, request: Request) -> Response:
        body = (await request.body()).decode("utf-8", errors="ignore")
        lan_ip = detect_lan_ip()

        if "GetCapabilities" in body or "GetServices" in body:
            xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:tds="http://www.onvif.org/ver10/device/wsdl" xmlns:tt="http://www.onvif.org/ver10/schema">
  <s:Body>
    <tds:GetCapabilitiesResponse>
      <tds:Capabilities>
        <tt:Media><tt:XAddr>http://{lan_ip}:{self._http_port}/onvif/media_service</tt:XAddr></tt:Media>
      </tds:Capabilities>
    </tds:GetCapabilitiesResponse>
  </s:Body>
</s:Envelope>"""
            return Response(content=xml, media_type="application/soap+xml")

        if "GetDeviceInformation" in body:
            xml = """<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:tds="http://www.onvif.org/ver10/device/wsdl">
  <s:Body>
    <tds:GetDeviceInformationResponse>
      <tds:Manufacturer>AvigilonSim</tds:Manufacturer>
      <tds:Model>RTSP-Access-Bridge</tds:Model>
      <tds:FirmwareVersion>1.0.0</tds:FirmwareVersion>
      <tds:SerialNumber>AVGSIM-0001</tds:SerialNumber>
      <tds:HardwareId>WIN64-RP2040</tds:HardwareId>
    </tds:GetDeviceInformationResponse>
  </s:Body>
</s:Envelope>"""
            return Response(content=xml, media_type="application/soap+xml")

        if "GetProfiles" in body:
            streams = await self._repo.list_streams()
            profiles_xml = "\n".join(
                f'<trt:Profiles token="{s.slug}" fixed="true"><tt:Name>{s.name}</tt:Name></trt:Profiles>'
                for s in streams
                if s.enabled
            )
            xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:trt="http://www.onvif.org/ver10/media/wsdl" xmlns:tt="http://www.onvif.org/ver10/schema">
  <s:Body><trt:GetProfilesResponse>{profiles_xml}</trt:GetProfilesResponse></s:Body>
</s:Envelope>"""
            return Response(content=xml, media_type="application/soap+xml")

        if "GetStreamUri" in body:
            token_match = re.search(r"<[^>]*ProfileToken[^>]*>([^<]+)</", body)
            slug = token_match.group(1).strip() if token_match else "stream1"
            rtsp_uri = f"rtsp://{lan_ip}:{self._rtsp_port}/{slug}"
            xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:trt="http://www.onvif.org/ver10/media/wsdl" xmlns:tt="http://www.onvif.org/ver10/schema">
  <s:Body>
    <trt:GetStreamUriResponse>
      <trt:MediaUri><tt:Uri>{rtsp_uri}</tt:Uri><tt:InvalidAfterConnect>false</tt:InvalidAfterConnect><tt:InvalidAfterReboot>false</tt:InvalidAfterReboot><tt:Timeout>PT60S</tt:Timeout></trt:MediaUri>
    </trt:GetStreamUriResponse>
  </s:Body>
</s:Envelope>"""
            return Response(content=xml, media_type="application/soap+xml")

        return Response(
            content='<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"><s:Body/></s:Envelope>',
            media_type="application/soap+xml",
        )