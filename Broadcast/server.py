import socket
import threading
import tkinter as tk
from tkinter import scrolledtext, messagebox
import json
import time
from datetime import datetime

class BroadcastChatApp:
    def __init__(self):
        self.username = ""
        self.broadcast_port = 12345
        self.listen_port = 12345
        # Use universal broadcast by default; can be overridden in the UI
        self.broadcast_address = '10.255.255.255'
        
        # Create sockets
        self.send_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.send_socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        
        self.receive_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.receive_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        # Prefer reuseport when available
        try:
            self.receive_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        except AttributeError:
            pass
        # Short timeout for clean shutdown/unblock
        self.receive_socket.settimeout(1.0)
        
        # Initialize GUI
        self.setup_gui()
        self.running = False
        
    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("LAN Broadcast Chat")
        self.root.geometry("600x500")
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Username frame
        username_frame = tk.Frame(self.root)
        username_frame.pack(pady=10)
        
        tk.Label(username_frame, text="Username:").pack(side=tk.LEFT)
        self.username_entry = tk.Entry(username_frame, width=20)
        self.username_entry.pack(side=tk.LEFT, padx=5)
        # Add broadcast address input
        tk.Label(username_frame, text="Broadcast:").pack(side=tk.LEFT, padx=(10, 0))
        self.broadcast_entry = tk.Entry(username_frame, width=15)
        self.broadcast_entry.insert(0, self.broadcast_address)
        self.broadcast_entry.pack(side=tk.LEFT, padx=5)
        self.connect_btn = tk.Button(username_frame, text="Connect", command=self.connect)
        self.connect_btn.pack(side=tk.LEFT, padx=5)
        
        # Chat display area
        self.chat_display = scrolledtext.ScrolledText(
            self.root, 
            width=70, 
            height=20, 
            state=tk.DISABLED,
            wrap=tk.WORD
        )
        self.chat_display.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        
        # Message input frame
        input_frame = tk.Frame(self.root)
        input_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        self.message_entry = tk.Entry(input_frame, state=tk.DISABLED)
        self.message_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.message_entry.bind('<Return>', self.send_message)
        
        self.send_btn = tk.Button(
            input_frame, 
            text="Send", 
            command=self.send_message,
            state=tk.DISABLED
        )
        self.send_btn.pack(side=tk.RIGHT, padx=(5, 0))
        
        # Status label (no initial prompt text)
        self.status_label = tk.Label(self.root, text="", fg="blue")
        self.status_label.pack(pady=5)
        
    def connect(self):
        username = self.username_entry.get().strip()
        if not username:
            messagebox.showerror("Error", "Please enter a username")
            return
        # Validate and set broadcast address from UI
        broadcast_ip = (self.broadcast_entry.get() or "").strip() or self.broadcast_address
        try:
            socket.inet_aton(broadcast_ip)
        except OSError:
            messagebox.showerror("Error", "Invalid broadcast IP")
            return
        self.broadcast_address = broadcast_ip

        self.username = username
        try:
            # Bind receive socket
            self.receive_socket.bind(('', self.listen_port))
            
            # Start listening thread
            self.running = True
            self.listen_thread = threading.Thread(target=self.listen_for_messages, daemon=True)
            self.listen_thread.start()
            
            # Update GUI
            self.username_entry.config(state=tk.DISABLED)
            self.broadcast_entry.config(state=tk.DISABLED)
            self.connect_btn.config(state=tk.DISABLED)
            self.message_entry.config(state=tk.NORMAL)
            self.send_btn.config(state=tk.NORMAL)
            # Remove "Connected as ..." message
            self.status_label.config(text="", fg="green")
            # Send join notification
            self.broadcast_message(f"{self.username} joined the chat", "system")
            
            # Focus on message entry
            self.message_entry.focus()
            
        except Exception as e:
            messagebox.showerror("Connection Error", f"Failed to connect: {str(e)}")
            self.status_label.config(text="Connection failed", fg="red")
    
    def listen_for_messages(self):
        while self.running:
            try:
                data, addr = self.receive_socket.recvfrom(1024)
                message_data = json.loads(data.decode('utf-8'))
                
                # Don't display our own messages
                if message_data.get('sender') != self.username:
                    self.display_message(message_data)
                    
            except socket.timeout:
                # Normal: wake up periodically to check self.running
                continue
            except socket.error:
                if self.running:
                    self.display_system_message("Connection error occurred")
                break
            except json.JSONDecodeError:
                continue
            except Exception as e:
                if self.running:
                    self.display_system_message(f"Error receiving message: {str(e)}")
    
    def broadcast_message(self, message, msg_type="user"):
        if not self.running:
            return
            
        message_data = {
            'sender': self.username,
            'message': message,
            'timestamp': datetime.now().strftime("%H:%M:%S"),
            'type': msg_type
        }
        
        try:
            message_json = json.dumps(message_data).encode('utf-8')
            self.send_socket.sendto(message_json, (self.broadcast_address, self.listen_port))
        except Exception as e:
            self.display_system_message(f"Failed to send message: {str(e)}")
    
    def send_message(self, event=None):
        message = self.message_entry.get().strip()
        if not message:
            return
            
        # Display our own message
        self.display_own_message(message)
        
        # Broadcast the message
        self.broadcast_message(message)
        
        # Clear input
        self.message_entry.delete(0, tk.END)
    
    def display_message(self, message_data):
        self.root.after(0, self._display_message_thread_safe, message_data)
    
    def _display_message_thread_safe(self, message_data):
        self.chat_display.config(state=tk.NORMAL)
        
        timestamp = message_data.get('timestamp', '')
        sender = message_data.get('sender', 'Unknown')
        message = message_data.get('message', '')
        msg_type = message_data.get('type', 'user')
        
        if msg_type == "system":
            self.chat_display.insert(tk.END, f"[{timestamp}] {message}\n", "system")
        else:
            self.chat_display.insert(tk.END, f"[{timestamp}] {sender}: {message}\n")
        
        self.chat_display.config(state=tk.DISABLED)
        self.chat_display.see(tk.END)
    
    def display_own_message(self, message):
        self.chat_display.config(state=tk.NORMAL)
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.chat_display.insert(tk.END, f"[{timestamp}] You: {message}\n", "own")
        self.chat_display.config(state=tk.DISABLED)
        self.chat_display.see(tk.END)
    
    def display_system_message(self, message):
        self.root.after(0, self._display_system_message_thread_safe, message)
    
    def _display_system_message_thread_safe(self, message):
        self.chat_display.config(state=tk.NORMAL)
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.chat_display.insert(tk.END, f"[{timestamp}] SYSTEM: {message}\n", "system")
        self.chat_display.config(state=tk.DISABLED)
        self.chat_display.see(tk.END)
    
    def on_closing(self):
        if self.running:
            # Send leave notification
            self.broadcast_message(f"{self.username} left the chat", "system")
            time.sleep(0.1)  # Give time for message to send
            
        self.running = False
        
        # Close sockets
        try:
            self.send_socket.close()
            self.receive_socket.close()
        except:
            pass
            
        self.root.destroy()
    
    def configure_text_tags(self):
        self.chat_display.tag_configure("own", foreground="blue")
        self.chat_display.tag_configure("system", foreground="gray", font=("TkDefaultFont", 8, "italic"))
    
    def run(self):
        self.configure_text_tags()
        self.root.mainloop()

if __name__ == "__main__":
    try:
        app = BroadcastChatApp()
        app.run()
    except KeyboardInterrupt:
        print("\nChat application closed.")
    except Exception as e:
        print(f"An error occurred: {str(e)}")
        input("Press Enter to exit...")