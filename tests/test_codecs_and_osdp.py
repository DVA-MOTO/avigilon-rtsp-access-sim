import pytest
from orchestrator.serial_bridge.codecs import (
    CredentialEncodingError,
    build_osdp_raw_reply_packet,
    encode_raw_hex,
    encode_wiegand_26,
    encode_wiegand_34,
    encode_wiegand_35_corp1000,
    encode_wiegand_37_h10302,
    encode_wiegand_37_h10304,
)

def test_wiegand_26_parity_and_bounds():
    cred = encode_wiegand_26(100, 12345)
    assert cred.bit_length == 26
    assert len(cred.bitstring) == 26
    assert cred.bitstring[1:9] == f"{100:08b}"
    assert cred.bitstring[9:25] == f"{12345:016b}"
    assert cred.bitstring[:13].count("1") % 2 == 0
    assert cred.bitstring[13:].count("1") % 2 == 1
    with pytest.raises(CredentialEncodingError):
        encode_wiegand_26(256, 1)

def test_extended_wiegand_and_osdp_framing():
    assert encode_wiegand_34(500, 60000).bit_length == 34
    assert encode_wiegand_35_corp1000(42, 98765).bit_length == 35
    assert encode_wiegand_37_h10302(34359738367).bit_length == 37
    assert encode_wiegand_37_h10304(65535, 524287).bit_length == 37
    raw = encode_raw_hex("0xDEADBEEF")
    assert raw.bit_length == 32
    pkt = build_osdp_raw_reply_packet(pd_address=0, sequence_num=2, credential=encode_wiegand_26(1, 2))
    assert pkt[0] == 0x53 and pkt[1] == 0x80 and pkt[4] == 0x06 and pkt[5] == 0x50