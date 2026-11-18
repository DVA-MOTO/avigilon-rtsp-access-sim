from __future__ import annotations

from dataclasses import dataclass

from orchestrator.storage.models import CredentialFormat, ScheduledEventConfig


class CredentialEncodingError(ValueError):
    """Raised when credential fields exceed format bit-width bounds."""


@dataclass(frozen=True, slots=True)
class EncodedCredential:
    """Bit-accurate Wiegand and OSDP payload representation for hardware transmission."""

    format: CredentialFormat
    bit_length: int
    bitstring: str
    raw_bytes: bytes
    summary: str

    @property
    def hex_payload(self) -> str:
        return self.raw_bytes.hex().upper()


def _even_parity(bits: str) -> str:
    return "1" if (bits.count("1") % 2) == 1 else "0"


def _odd_parity(bits: str) -> str:
    return "0" if (bits.count("1") % 2) == 1 else "1"


def _bits_to_bytes_msb(bitstring: str) -> bytes:
    """Pack an MSB-first bitstring into right-zero-padded bytes per SIA OSDP v2.2."""
    padded_len = ((len(bitstring) + 7) // 8) * 8
    padded = bitstring.ljust(padded_len, "0")
    return int(padded, 2).to_bytes(padded_len // 8, byteorder="big") if padded_len > 0 else b""


def encode_wiegand_26(facility_code: int, card_number: int) -> EncodedCredential:
    """Encode standard 26-bit HID H10301 (8-bit FC, 16-bit CN, even/odd parity)."""
    if not (0 <= facility_code <= 0xFF):
        raise CredentialEncodingError(f"Wiegand-26 facility_code must be 0..255, got {facility_code}")
    if not (0 <= card_number <= 0xFFFF):
        raise CredentialEncodingError(f"Wiegand-26 card_number must be 0..65535, got {card_number}")

    body = f"{facility_code:08b}{card_number:016b}"
    p_even = _even_parity(body[:12])
    p_odd = _odd_parity(body[12:])
    bits = f"{p_even}{body}{p_odd}"
    return EncodedCredential(
        format=CredentialFormat.WIEGAND_26,
        bit_length=26,
        bitstring=bits,
        raw_bytes=_bits_to_bytes_msb(bits),
        summary=f"W26 FC={facility_code} CN={card_number}",
    )


def encode_wiegand_34(facility_code: int, card_number: int) -> EncodedCredential:
    """Encode standard 34-bit Wiegand (16-bit FC, 16-bit CN, even/odd parity)."""
    if not (0 <= facility_code <= 0xFFFF):
        raise CredentialEncodingError(f"Wiegand-34 facility_code must be 0..65535, got {facility_code}")
    if not (0 <= card_number <= 0xFFFF):
        raise CredentialEncodingError(f"Wiegand-34 card_number must be 0..65535, got {card_number}")

    body = f"{facility_code:016b}{card_number:016b}"
    p_even = _even_parity(body[:16])
    p_odd = _odd_parity(body[16:])
    bits = f"{p_even}{body}{p_odd}"
    return EncodedCredential(
        format=CredentialFormat.WIEGAND_34,
        bit_length=34,
        bitstring=bits,
        raw_bytes=_bits_to_bytes_msb(bits),
        summary=f"W34 FC={facility_code} CN={card_number}",
    )


def encode_wiegand_35_corp1000(facility_code: int, card_number: int) -> EncodedCredential:
    """Encode 35-bit HID Corporate 1000 (12-bit FC, 20-bit CN, 3 interleaved parities)."""
    if not (0 <= facility_code <= 0xFFF):
        raise CredentialEncodingError(f"Corp-1000 facility_code must be 0..4095, got {facility_code}")
    if not (0 <= card_number <= 0xFFFFF):
        raise CredentialEncodingError(f"Corp-1000 card_number must be 0..1048575, got {card_number}")

    data32 = ((facility_code & 0xFFF) << 20) | (card_number & 0xFFFFF)
    data_bits = f"{data32:032b}"
    even_subset = "".join(data_bits[i] for i in range(32) if (0xB6DB6DB6 >> (31 - i)) & 1)
    odd_subset = "".join(data_bits[i] for i in range(32) if (0x6DB6DB6D >> (31 - i)) & 1)
    p_even = _even_parity(even_subset)
    p_odd = _odd_parity(odd_subset)
    p_whole = _odd_parity(f"{p_even}{data_bits}{p_odd}")
    bits = f"{p_whole}{p_even}{data_bits}{p_odd}"
    return EncodedCredential(
        format=CredentialFormat.WIEGAND_35_CORP1000,
        bit_length=35,
        bitstring=bits,
        raw_bytes=_bits_to_bytes_msb(bits),
        summary=f"W35-C1K FC={facility_code} CN={card_number}",
    )


def encode_wiegand_37_h10302(card_number: int) -> EncodedCredential:
    """Encode 37-bit HID H10302 (35-bit Card Number, no facility code, overlapping center bit)."""
    if not (0 <= card_number <= 0x7FFFFFFFF):
        raise CredentialEncodingError(f"H10302 card_number must be 0..34359738367, got {card_number}")

    body = f"{card_number:035b}"
    p_even = _even_parity(body[:18])
    p_odd = _odd_parity(body[17:])
    bits = f"{p_even}{body}{p_odd}"
    return EncodedCredential(
        format=CredentialFormat.WIEGAND_37_H10302,
        bit_length=37,
        bitstring=bits,
        raw_bytes=_bits_to_bytes_msb(bits),
        summary=f"W37-H10302 CN={card_number}",
    )


def encode_wiegand_37_h10304(facility_code: int, card_number: int) -> EncodedCredential:
    """Encode 37-bit HID H10304 (16-bit FC, 19-bit CN, overlapping center bit)."""
    if not (0 <= facility_code <= 0xFFFF):
        raise CredentialEncodingError(f"H10304 facility_code must be 0..65535, got {facility_code}")
    if not (0 <= card_number <= 0x7FFFF):
        raise CredentialEncodingError(f"H10304 card_number must be 0..524287, got {card_number}")

    body = f"{facility_code:016b}{card_number:019b}"
    p_even = _even_parity(body[:18])
    p_odd = _odd_parity(body[17:])
    bits = f"{p_even}{body}{p_odd}"
    return EncodedCredential(
        format=CredentialFormat.WIEGAND_37_H10304,
        bit_length=37,
        bitstring=bits,
        raw_bytes=_bits_to_bytes_msb(bits),
        summary=f"W37-H10304 FC={facility_code} CN={card_number}",
    )


def encode_raw_hex(raw_hex: str) -> EncodedCredential:
    """Encode an arbitrary hex string into an MSB-first Wiegand/OSDP bitstream."""
    cleaned = raw_hex.strip().removeprefix("0x").removeprefix("0X")
    if not cleaned:
        raise CredentialEncodingError("RAW_HEX credential requires a non-empty hex payload.")
    value = int(cleaned, 16)
    bit_len = len(cleaned) * 4
    bits = f"{value:0{bit_len}b}"
    return EncodedCredential(
        format=CredentialFormat.RAW_HEX,
        bit_length=bit_len,
        bitstring=bits,
        raw_bytes=_bits_to_bytes_msb(bits),
        summary=f"HEX({bit_len}b)=0x{cleaned.upper()}",
    )


def encode_credential(
    credential_format: CredentialFormat,
    facility_code: int = 0,
    card_number: int = 0,
    raw_hex: str | None = None,
) -> EncodedCredential:
    """Dispatch credential encoding based on CredentialFormat."""
    if credential_format == CredentialFormat.WIEGAND_26:
        return encode_wiegand_26(facility_code, card_number)
    if credential_format == CredentialFormat.WIEGAND_34:
        return encode_wiegand_34(facility_code, card_number)
    if credential_format == CredentialFormat.WIEGAND_35_CORP1000:
        return encode_wiegand_35_corp1000(facility_code, card_number)
    if credential_format == CredentialFormat.WIEGAND_37_H10302:
        return encode_wiegand_37_h10302(card_number)
    if credential_format == CredentialFormat.WIEGAND_37_H10304:
        return encode_wiegand_37_h10304(facility_code, card_number)
    if credential_format == CredentialFormat.RAW_HEX:
        if not raw_hex:
            raise CredentialEncodingError("RAW_HEX format selected but raw_hex is empty.")
        return encode_raw_hex(raw_hex)
    raise CredentialEncodingError(f"Unsupported credential format: {credential_format}")


def encode_event_credential(event: ScheduledEventConfig) -> EncodedCredential:
    return encode_credential(
        credential_format=event.credential_format,
        facility_code=event.facility_code,
        card_number=event.card_number,
        raw_hex=event.raw_hex,
    )


def osdp_crc16(data: bytes) -> int:
    """Compute SIA OSDP v2.2 CRC-16 (CCITT polynomial 0x1021, initial value 0x1D0F)."""
    crc = 0x1D0F
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def build_osdp_raw_reply_packet(
    pd_address: int,
    sequence_num: int,
    credential: EncodedCredential,
    reader_number: int = 0,
) -> bytes:
    """
    Build a complete SIA OSDP v2.2 osdp_RAW (0x50) Peripheral Device reply frame with CRC-16.
    FormatCode 0x01 indicates raw bit array (MSB-first) matching Mercury MP1501 & OP-CR-SDC.
    """
    if not (0 <= pd_address <= 0x7E):
        raise ValueError(f"OSDP PD address must be 0..126, got {pd_address}")
    sqn = sequence_num & 0x03
    ctrl = 0x04 | sqn  # Bit 2 = 1 selects 2-byte CRC-16 instead of 1-byte checksum

    payload = bytearray(
        [
            0x50,  # Reply code: osdp_RAW
            reader_number & 0xFF,
            0x01,  # FormatCode: Raw bit array
            credential.bit_length & 0xFF,
            (credential.bit_length >> 8) & 0xFF,
        ]
    )
    payload.extend(credential.raw_bytes)

    # Total length includes SOM(1) + ADDR(1) + LEN(2) + CTRL(1) + PAYLOAD + CRC(2)
    total_len = 5 + len(payload) + 2
    header = bytes(
        [
            0x53,  # SOM
            (pd_address | 0x80) & 0xFF,  # Reply bit set
            total_len & 0xFF,
            (total_len >> 8) & 0xFF,
            ctrl,
        ]
    )
    frame_without_crc = header + bytes(payload)
    crc = osdp_crc16(frame_without_crc)
    return frame_without_crc + bytes([crc & 0xFF, (crc >> 8) & 0xFF])
