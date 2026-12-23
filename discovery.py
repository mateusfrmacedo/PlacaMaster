"""Descoberta ONVIF local. Nunca abre conexões com os endereços anunciados."""

import ipaddress
import socket
import time
import uuid
from xml.etree import ElementTree as ET
from urllib.parse import unquote

DISCOVERY = "http://schemas.xmlsoap.org/ws/2005/04/discovery"
ADDRESS = "http://schemas.xmlsoap.org/ws/2004/08/addressing"


def probe(message):
    return f"""<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"
 xmlns:a="{ADDRESS}" xmlns:d="{DISCOVERY}">
 <s:Header><a:Action>{DISCOVERY}/Probe</a:Action><a:MessageID>{message}</a:MessageID>
 <a:ReplyTo><a:Address>{ADDRESS}/role/anonymous</a:Address></a:ReplyTo>
 <a:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</a:To></s:Header>
 <s:Body><d:Probe/></s:Body></s:Envelope>""".encode()


def parse(data, message):
    if b"<!DOCTYPE" in data or b"\x00" in data:
        return None
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, ValueError, LookupError):
        return None
    if root.findtext(".//{*}RelatesTo", "").strip() != message:
        return None
    for match in root.iterfind(".//{*}ProbeMatch"):
        scopes = match.findtext("{*}Scopes", "").split()
        types = match.findtext("{*}Types", "").split()
        if not (
            any(
                t.split(":")[-1] in ("NetworkVideoTransmitter", "NetworkVideoRecorder")
                for t in types
            )
            or any(s.startswith("onvif://") for s in scopes)
            or "/onvif/" in match.findtext("{*}XAddrs", "").lower()
        ):
            continue
        for key in ("name", "hardware"):
            prefix = "onvif://www.onvif.org/" + key + "/"
            for scope in scopes:
                if scope.startswith(prefix):
                    name = unquote(scope[len(prefix) :]).replace("_", " ")
                    return "".join(c for c in name if c.isprintable())[:45] or "ONVIF"
        return "ONVIF"
    return None


def discover():
    message = "urn:uuid:" + str(uuid.uuid4())
    packet = probe(message)
    found = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        for duration in (1, 3):
            sock.sendto(packet, ("239.255.255.250", 3702))
            deadline = time.monotonic() + duration
            while (remaining := deadline - time.monotonic()) > 0:
                sock.settimeout(remaining)
                try:
                    data, (ip, _) = sock.recvfrom(65535)
                except socket.timeout:
                    break
                name = parse(data, message)
                if name:
                    found[ip] = name
    return sorted(found.items(), key=lambda row: ipaddress.IPv4Address(row[0]))
