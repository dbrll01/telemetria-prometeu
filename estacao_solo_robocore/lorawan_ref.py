"""
Referência independente (pacote "cryptography") do quadro de descida LoRaWAN 1.0.x
usado no "modo DevKit" do foguete. Serve para validar o C do firmware
(firmware_telemetria/src/lorawan_p2p.c) e para decodificar quadros capturados.

Uso:  python lorawan_ref.py            -> roda os vetores de teste e imprime um quadro exemplo
"""
import struct
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import cmac


def aes(key: bytes, block: bytes) -> bytes:
    e = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return e.update(block) + e.finalize()


def aes_cmac(key: bytes, msg: bytes) -> bytes:
    c = cmac.CMAC(algorithms.AES(key))
    c.update(msg)
    return c.finalize()


def downlink(devaddr: int, fcnt: int, fport: int, payload: bytes, nwkskey: bytes, appskey: bytes) -> bytes:
    hdr = bytes([0x60]) + struct.pack("<I", devaddr) + bytes([0x00]) + struct.pack("<H", fcnt & 0xFFFF) + bytes([fport])
    enc = bytearray()
    for i in range(0, len(payload), 16):
        a = bytes([0x01, 0, 0, 0, 0, 1]) + struct.pack("<II", devaddr, fcnt) + bytes([0, i // 16 + 1])
        s = aes(appskey, a)
        enc += bytes(p ^ k for p, k in zip(payload[i:i + 16], s))
    msg = hdr + bytes(enc)
    b0 = bytes([0x49, 0, 0, 0, 0, 1]) + struct.pack("<II", devaddr, fcnt) + bytes([0, len(msg)])
    return msg + aes_cmac(nwkskey, b0 + msg)[:4]


def decode_frmpayload(devaddr: int, fcnt: int, enc: bytes, appskey: bytes) -> bytes:
    """A cifra do LoRaWAN é um XOR: decodificar = codificar de novo."""
    out = bytearray()
    for i in range(0, len(enc), 16):
        a = bytes([0x01, 0, 0, 0, 0, 1]) + struct.pack("<II", devaddr, fcnt) + bytes([0, i // 16 + 1])
        s = aes(appskey, a)
        out += bytes(p ^ k for p, k in zip(enc[i:i + 16], s))
    return bytes(out)


if __name__ == "__main__":
    assert aes(bytes(range(16)), bytes.fromhex("00112233445566778899aabbccddeeff")).hex() == "69c4e0d86a7b0430d8cdb78070b4c55a"
    k = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
    assert aes_cmac(k, b"").hex() == "bb1d6929e95937287fa37d129b756746"
    assert aes_cmac(k, bytes.fromhex("6bc1bee22e409f96e93d7e117393172a")).hex() == "070a16b46b4d4144f79bdd9dd04a287c"
    nwk = bytes.fromhex("2B7E151628AED2A6ABF7158809CF4F3C")
    app = bytes.fromhex("000102030405060708090A0B0C0D0E0F")
    f = downlink(0x26011BDA, 7, 1, bytes(range(57)), nwk, app)
    print(f.hex())
