from src.core.win32_disk import AtaHealth, decode_ata_smart


def page(attrs):
    data = bytearray(512)
    data[0] = 1
    for i, (attr, value) in enumerate(attrs.items()):
        offset = 2 + i * 12
        data[offset] = attr
        data[offset+5:offset+11] = value.to_bytes(6, 'little')
    data[-1] = -sum(data) % 256
    return data


def test_host_sectors_and_vendor_gib():
    buf = page({241: 2**40+3, 242: 17, 233: 99})
    for model, unit in [('generic', 512), ('SanDisk Z400s', 2**30)]:
        assert decode_ata_smart(buf, model) == AtaHealth(17*unit, (2**40+3)*unit)


def test_hdd_and_rejected_pages():
    buf = page({9: 1200, 194: 0x222023})
    assert decode_ata_smart(buf, kind='HDD') == AtaHealth(hours=1200, temperature=35)
    buf[100] ^= 1
    assert decode_ata_smart(buf, kind='HDD') is None
    assert decode_ata_smart(buf[:-1]) is None
    assert decode_ata_smart(page({173: 12, 233: 99})) is None


def test_ahci_fallback_uses_data_in_and_closes_handle():
    import ctypes
    from types import SimpleNamespace
    from src.core.win32_disk import ata_page, AtaPassThrough, SMART_RCV_DRIVE_DATA, IOCTL_ATA_PASS_THROUGH
    calls = []
    expected = bytes(page({241: 123}))
    def ioctl(handle, code, request, length, output, capacity, returned, overlap):
        calls.append(code)
        if code == SMART_RCV_DRIVE_DATA:
            assert request[4] == 0xD0 and request[10] == 0xB0
            return False
        header = AtaPassThrough.from_buffer(request)
        assert header.flags == 2 and header.current[6] == 0xB0
        header.current[6] = 0x50
        ctypes.memmove(ctypes.addressof(output) + header.offset, expected, 512)
        returned._obj.value = capacity
        return True
    api = SimpleNamespace(CreateFileW=lambda *args: 42, CloseHandle=calls.append, DeviceIoControl=ioctl)
    assert ata_page(api, SimpleNamespace(index=1)) == expected
    assert calls == [SMART_RCV_DRIVE_DATA, IOCTL_ATA_PASS_THROUGH, 42]
