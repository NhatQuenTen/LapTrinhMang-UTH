import socket
import struct
import random
import time

BROADCAST = '255.255.255.255'
DHCP_CLIENT_PORT = 68
DHCP_SERVER_PORT = 67

# Địa chỉ MAC giả định
MAC_ADDRESS = b'\xaa\xbb\xcc\xdd\xee\xff'


def build_dhcp_discover(xid, mac):
    """Tạo gói DHCPDISCOVER"""
    packet = b'\x01\x01\x06\x00'               # op, htype, hlen, hops
    packet += struct.pack('>I', xid)           # xid
    packet += b'\x00\x00\x80\x00'              # secs, flags
    packet += b'\x00' * 16                     # ciaddr, yiaddr, siaddr, giaddr
    packet += mac + b'\x00' * (16 - len(mac))  # chaddr
    packet += b'\x00' * 192                    # padding
    packet += b'\x63\x82\x53\x63'              # magic cookie
    packet += b'\x35\x01\x01'                  # option: message type = 1 (DISCOVER)
    packet += b'\x37\x03\x01\x03\x06'          # option: request subnet, router, DNS
    packet += b'\xff'                          # end
    return packet


def build_dhcp_request(xid, mac, server_ip, offered_ip):
    """Tạo gói DHCPREQUEST"""
    packet = b'\x01\x01\x06\x00'
    packet += struct.pack('>I', xid)
    packet += b'\x00\x00\x80\x00'
    packet += b'\x00' * 16
    packet += mac + b'\x00' * (16 - len(mac))
    packet += b'\x00' * 192
    packet += b'\x63\x82\x53\x63'
    # message type = REQUEST
    packet += b'\x35\x01\x03'
    # requested IP address
    packet += b'\x32\x04' + socket.inet_aton(offered_ip)
    # server identifier
    packet += b'\x36\x04' + socket.inet_aton(server_ip)
    packet += b'\xff'
    return packet


def parse_offer(data):
    """Lấy IP được đề nghị"""
    return socket.inet_ntoa(data[16:20])


def parse_options(data):
    """Phân tích các DHCP options"""
    opts = {}
    i = 240
    while i < len(data):
        code = data[i]
        if code == 255:
            break
        length = data[i+1]
        opts[code] = data[i+2:i+2+length]
        i += 2 + length
    return opts


def dhcp_handshake(mac):
    xid = random.randint(0, 0xffffffff)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.bind(('', DHCP_CLIENT_PORT))
    sock.settimeout(5)

    # DISCOVER
    print("[*] Sending DHCPDISCOVER")
    sock.sendto(build_dhcp_discover(xid, mac), (BROADCAST, DHCP_SERVER_PORT))

    while True:
        try:
            data, addr = sock.recvfrom(1024)
        except socket.timeout:
            print("[-] No response from DHCP server")
            return
        if data[4:8] != struct.pack('>I', xid):
            continue
        opts = parse_options(data)
        if opts.get(53) == b'\x02':  # OFFER
            offered_ip = parse_offer(data)
            server_ip = socket.inet_ntoa(opts[54])
            print(f"[+] Got OFFER: {offered_ip} from {server_ip}")
            break

    # REQUEST
    print("[*] Sending DHCPREQUEST")
    sock.sendto(build_dhcp_request(xid, mac, server_ip, offered_ip), (BROADCAST, DHCP_SERVER_PORT))

    while True:
        try:
            data, addr = sock.recvfrom(1024)
        except socket.timeout:
            print("[-] No DHCPACK received")
            return
        if data[4:8] != struct.pack('>I', xid):
            continue
        opts = parse_options(data)
        if opts.get(53) == b'\x05':  # ACK
            ack_ip = parse_offer(data)
            print(f"[✓] DHCPACK received: Your IP is {ack_ip}")
            break

    sock.close()


if __name__ == "__main__":
    dhcp_handshake(MAC_ADDRESS)
# Lưu ý: Chạy script này với quyền root/administrator để có thể mở cổng thấp (68).