import socket
import zlib
import time

SERVER_IP = "127.0.0.1"
SERVER_PORT = 12345

def start_client():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(2)  

    while True:
        msg = input("Nhập tin nhắn: ")
        if msg.lower() == "exit":
            break

        # Nén dữ liệu để tối ưu gói tin UDP
        compressed = zlib.compress(msg.encode())

        # Cơ chế gửi lại nếu chưa nhận ACK
        for attempt in range(3):
            sock.sendto(compressed, (SERVER_IP, SERVER_PORT))
            try:
                data, _ = sock.recvfrom(1024)
                if data.decode() == "ACK":
                    print("[CLIENT] Đã nhận ACK từ server")
                    break
            except socket.timeout:
                print(f"[CLIENT] Không nhận được ACK, thử lại lần {attempt+1}")
        else:
            print("[CLIENT] Gửi thất bại sau 3 lần thử")

if __name__ == "__main__":
    start_client()
