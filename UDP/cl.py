import socket

def connect(server, message):
    port = 1234
    try:
        # Tạo socket TCP và kết nối tới server
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.connect((server, port))

            # Gửi dữ liệu
            s.sendall(message.encode('ascii'))
            print(f"Sent: {message}")

            # Nhận phản hồi từ server
            data = s.recv(256)
            print(f"Received: {data.decode('ascii')}")
    

    except socket.gaierror as e:
        print(f"Address-related error: {e}")
    except socket.error as e:
        print(f"Socket error: {e}")

    input("\nPress Enter to continue...")

# Ví dụ sử dụng
connect("192.168.109.86", "Thay cho em 10 diem")
