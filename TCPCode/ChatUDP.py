#!/usr/bin/env python3
"""
UDP Chat Application
This file provides UDP-based chat functionality with server and client modes.
"""

import socket
import threading
import sys
import argparse
from datetime import datetime


class UDPChatServer:
    """UDP Chat Server that handles multiple clients"""
    
    def __init__(self, host='localhost', port=12345):
        self.host = host
        self.port = port
        self.clients = set()  # Store client addresses
        self.socket = None
        self.running = False
        
    def start(self):
        """Start the UDP chat server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.bind((self.host, self.port))
            self.running = True
            
            print(f"UDP Chat Server started on {self.host}:{self.port}")
            print("Waiting for clients...")
            print("Press Ctrl+C to stop the server")
            print("-" * 50)
            
            while self.running:
                try:
                    data, addr = self.socket.recvfrom(1024)
                    message = data.decode('utf-8')
                    
                    # Add client to set
                    self.clients.add(addr)
                    
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    print(f"[{timestamp}] {addr[0]}:{addr[1]} - {message}")
                    
                    # Broadcast message to all other clients
                    self.broadcast_message(f"[{timestamp}] {message}", addr)
                    
                except socket.error as e:
                    if self.running:
                        print(f"Socket error: {e}")
                        
        except Exception as e:
            print(f"Server error: {e}")
        finally:
            self.stop()
    
    def broadcast_message(self, message, sender_addr):
        """Broadcast message to all clients except sender"""
        disconnected_clients = set()
        
        for client_addr in self.clients:
            if client_addr != sender_addr:
                try:
                    self.socket.sendto(message.encode('utf-8'), client_addr)
                except socket.error as e:
                    print(f"Error sending to {client_addr}: {e}")
                    disconnected_clients.add(client_addr)
        
        # Remove disconnected clients
        self.clients -= disconnected_clients
    
    def stop(self):
        """Stop the server"""
        self.running = False
        if self.socket:
            self.socket.close()
        print("\nServer stopped.")


class UDPChatClient:
    """UDP Chat Client"""
    
    def __init__(self, server_host='localhost', server_port=12345):
        self.server_host = server_host
        self.server_port = server_port
        self.socket = None
        self.running = False
        self.username = ""
        
    def start(self):
        """Start the UDP chat client"""
        try:
            # Get username
            self.username = input("Enter your username: ").strip()
            if not self.username:
                self.username = "Anonymous"
            
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.running = True
            
            print(f"\nConnected to UDP Chat Server at {self.server_host}:{self.server_port}")
            print(f"Username: {self.username}")
            print("Type your messages below (type 'quit' or 'exit' to leave):")
            print("-" * 50)
            
            # Start receiving thread
            receive_thread = threading.Thread(target=self.receive_messages)
            receive_thread.daemon = True
            receive_thread.start()
            
            # Send join message
            join_message = f"{self.username} joined the chat"
            self.socket.sendto(join_message.encode('utf-8'), 
                             (self.server_host, self.server_port))
            
            # Send messages
            while self.running:
                try:
                    message = input()
                    if message.lower() in ['quit', 'exit']:
                        # Send leave message
                        leave_message = f"{self.username} left the chat"
                        self.socket.sendto(leave_message.encode('utf-8'), 
                                         (self.server_host, self.server_port))
                        break
                    
                    if message.strip():  # Only send non-empty messages
                        full_message = f"{self.username}: {message}"
                        self.socket.sendto(full_message.encode('utf-8'), 
                                         (self.server_host, self.server_port))
                    
                except KeyboardInterrupt:
                    break
                except Exception as e:
                    print(f"Error sending message: {e}")
                    
        except Exception as e:
            print(f"Client error: {e}")
        finally:
            self.stop()
    
    def receive_messages(self):
        """Receive messages from server"""
        while self.running:
            try:
                self.socket.settimeout(1.0)  # Add timeout to prevent blocking
                data, addr = self.socket.recvfrom(1024)
                message = data.decode('utf-8')
                
                # Clear current input line and print message
                print(f"\r{message}")
                print(">>> ", end="", flush=True)
                
            except socket.timeout:
                continue  # Continue if timeout occurs
            except socket.error:
                if self.running:
                    print("\nConnection lost.")
                break
            except Exception as e:
                if self.running:
                    print(f"\nError receiving message: {e}")
                break
    
    def stop(self):
        """Stop the client"""
        self.running = False
        if self.socket:
            self.socket.close()
        print("Disconnected from chat.")


def main():
    """Main function with command line argument parsing"""
    parser = argparse.ArgumentParser(description='UDP Chat Application')
    parser.add_argument('mode', choices=['server', 'client'], 
                       help='Run mode: server or client')
    parser.add_argument('--host', default='localhost', 
                       help='Server host (default: localhost)')
    parser.add_argument('--port', type=int, default=12345, 
                       help='Server port (default: 12345)')
    
    args = parser.parse_args()
    
    try:
        if args.mode == 'server':
            print("Starting UDP Chat Server...")
            server = UDPChatServer(args.host, args.port)
            server.start()
            
        elif args.mode == 'client':
            print("Starting UDP Chat Client...")
            client = UDPChatClient(args.host, args.port)
            client.start()
            
    except KeyboardInterrupt:
        print("\nShutting down...")
    except Exception as e:
        print(f"Error: {e}")


def interactive_menu():
    """Interactive menu for selecting mode"""
    print("=" * 50)
    print("         UDP Chat Application")
    print("=" * 50)
    print("1. Start Chat Server")
    print("2. Join Chat as Client")
    print("3. Exit")
    print("-" * 50)
    
    while True:
        try:
            choice = input("Select option (1-3): ").strip()
            
            if choice == '1':
                print("\nStarting server mode...")
                host = input("Enter host (default: localhost): ").strip() or 'localhost'
                port_input = input("Enter port (default: 12345): ").strip()
                port = int(port_input) if port_input else 12345
                
                server = UDPChatServer(host, port)
                server.start()
                break
                
            elif choice == '2':
                print("\nStarting client mode...")
                host = input("Enter server host (default: localhost): ").strip() or 'localhost'
                port_input = input("Enter server port (default: 12345): ").strip()
                port = int(port_input) if port_input else 12345
                
                client = UDPChatClient(host, port)
                client.start()
                break
                
            elif choice == '3':
                print("Goodbye!")
                break
                
            else:
                print("Invalid choice. Please select 1, 2, or 3.")
                
        except ValueError:
            print("Invalid input. Please enter a valid number.")
        except KeyboardInterrupt:
            print("\nGoodbye!")
            break


if __name__ == "__main__":
    # If no command line arguments, show interactive menu
    if len(sys.argv) == 1:
        interactive_menu()
    else:
        main()