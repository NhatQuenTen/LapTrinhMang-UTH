# TCP Chat Application
# This application consists of a server and client that can communicate across networks

import socket
import threading
import sys
import time

# ===================== SERVER CODE =====================
class ChatServer:
    def __init__(self, host='0.0.0.0', port=12345):
        self.host = host
        self.port = port
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.clients = []
        self.nicknames = []
        
    def broadcast(self, message, sender_client=None):
        """Send message to all connected clients except sender"""
        for client in self.clients:
            if client != sender_client:
                try:
                    client.send(message)
                except:
                    self.remove_client(client)
    
    def remove_client(self, client):
        """Remove client from server"""
        if client in self.clients:
            index = self.clients.index(client)
            self.clients.remove(client)
            nickname = self.nicknames[index]
            self.nicknames.remove(nickname)
            self.broadcast(f'{nickname} left the chat!'.encode('utf-8'))
            client.close()
    
    def handle_client(self, client):
        """Handle messages from a client"""
        while True:
            try:
                message = client.recv(1024)
                if message:
                    self.broadcast(message, client)
                else:
                    self.remove_client(client)
                    break
            except:
                self.remove_client(client)
                break
    
    def start_server(self):
        """Start the server and listen for connections"""
        self.socket.bind((self.host, self.port))
        self.socket.listen()
        print(f'Server is listening on {self.host}:{self.port}')
        print('Waiting for connections...')
        
        while True:
            try:
                client, address = self.socket.accept()
                print(f'Connected with {str(address)}')
                
                # Request nickname
                client.send('NICK'.encode('utf-8'))
                nickname = client.recv(1024).decode('utf-8')
                
                self.nicknames.append(nickname)
                self.clients.append(client)
                
                print(f'Nickname of client is {nickname}')
                self.broadcast(f'{nickname} joined the chat!'.encode('utf-8'))
                client.send('Connected to server!'.encode('utf-8'))
                
                # Start handling thread for client
                thread = threading.Thread(target=self.handle_client, args=(client,))
                thread.start()
                
            except KeyboardInterrupt:
                print('\nServer shutting down...')
                break
            except Exception as e:
                print(f'Error: {e}')
        
        self.socket.close()


# ===================== CLIENT CODE =====================
class ChatClient:
    def __init__(self):
        self.nickname = input("Choose a nickname: ")
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        
    def receive_messages(self):
        """Receive messages from server"""
        while True:
            try:
                message = self.socket.recv(1024).decode('utf-8')
                
                if message == 'NICK':
                    self.socket.send(self.nickname.encode('utf-8'))
                else:
                    print(message)
            except:
                print("An error occurred! Connection lost.")
                self.socket.close()
                break
    
    def send_messages(self):
        """Send messages to server"""
        while True:
            try:
                message = f'{self.nickname}: {input("")}'
                self.socket.send(message.encode('utf-8'))
            except:
                print("Connection lost.")
                self.socket.close()
                break
    
    def connect_to_server(self, host, port):
        """Connect to the server"""
        try:
            self.socket.connect((host, port))
            
            # Start receiving thread
            receive_thread = threading.Thread(target=self.receive_messages)
            receive_thread.daemon = True
            receive_thread.start()
            
            # Start sending messages
            self.send_messages()
            
        except Exception as e:
            print(f"Could not connect to server: {e}")


# ===================== MAIN EXECUTION =====================
def main():
    print("TCP Chat Application")
    print("1. Start Server")
    print("2. Connect as Client")
    
    choice = input("Enter your choice (1 or 2): ")
    
    if choice == '1':
        # Start server
        server = ChatServer()
        try:
            server.start_server()
        except KeyboardInterrupt:
            print("\nServer stopped.")
    
    elif choice == '2':
        # Connect as client
        host = input("Enter server IP address: ")
        port = int(input("Enter server port (default 12345): ") or "12345")
        
        client = ChatClient()
        client.connect_to_server(host, port)
    
    else:
        print("Invalid choice!")

if __name__ == "__main__":
    main()


# ===================== USAGE INSTRUCTIONS =====================
"""
SETUP INSTRUCTIONS FOR CROSS-NETWORK COMMUNICATION:

1. SERVER SETUP:
   - Run this script and choose option 1
   - The server will start on 0.0.0.0:12345 (listens on all interfaces)
   - Find your public IP address (use whatismyipaddress.com)
   - Configure your router to forward port 12345 to your local machine
   - Share your public IP with clients

2. CLIENT SETUP:
   - Run this script and choose option 2
   - Enter the server's public IP address
   - Enter the port number (12345 by default)
   - Choose a nickname and start chatting

3. FIREWALL CONSIDERATIONS:
   - Make sure port 12345 is open in your firewall
   - For Windows: Windows Defender Firewall settings
   - For Linux: ufw allow 12345 or iptables rules

4. LOCAL NETWORK TESTING:
   - Use 'localhost' or '127.0.0.1' as server IP for same-machine testing
   - Use local IP (192.168.x.x) for same-network testing

5. FEATURES:
   - Multiple clients can connect to one server
   - Real-time message broadcasting
   - Join/leave notifications
   - Graceful connection handling

6. SECURITY NOTES:
   - This is a basic implementation for learning purposes
   - For production use, add encryption (SSL/TLS)
   - Implement authentication and message validation
"""