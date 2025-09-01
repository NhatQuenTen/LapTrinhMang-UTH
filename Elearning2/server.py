import socket
import zlib

SERVER_IP = "127.0.0.1"
SERVER_PORT = 12345

def start_server():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((SERVER_IP, SERVER_PORT))
    print(f"[SERVER] Listening on {SERVER_IP}:{SERVER_PORT}")

    while True:
        data, addr = sock.recvfrom(4096)

        # Giải nén dữ liệu nhận được
        try:
            message = zlib.decompress(data).decode()
        except:
            message = data.decode()

        print(f"[SERVER] Received from {addr}: {message}")

        # Gửi ACK về client
        ack_msg = "ACK".encode()
        sock.sendto(ack_msg, addr)

if __name__ == "__main__":
    start_server()
# Demo cho bài tập:  Thấy vấn đề cố hữu của UDP (mất gói/ACK) và cách bù đắp bằng ứng dụng.
# Hai kỹ thuật tối ưu cơ bản được minh họa rõ ràng:
# Nén dữ liệu (reduce overhead).
# ACK + Retransmission (tăng độ tin cậy, kiểm soát mất gói).