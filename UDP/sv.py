import socket

def start_server():
    host = "192.168.109.86"
    port = 1234

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.bind((host, port))
        server_socket.listen()
        print("Server is listening on port", port)

        while True:
            print("Waiting for a connection...")
            client_socket, client_address = server_socket.accept()
            with client_socket:
                print("Connected by", client_address)

                while True:
                    data = client_socket.recv(256)
                    if not data:
                        break

                    received = data.decode('ascii')
                    print("Received:", received)

                    response = received.upper()
                    client_socket.sendall(response.encode('ascii'))
                    print("Sent:", response)

try:
    start_server()
except KeyboardInterrupt:
    print("\nServer stopped by user.")
except Exception as e:
    print("SocketException:", e)

input("\nHit Enter to continue...")
