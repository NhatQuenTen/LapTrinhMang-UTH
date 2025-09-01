import asyncio
import json
import uuid
import tkinter as tk
import threading
import queue
import sys

class AsyncClient:
    def __init__(self, host='127.0.0.1', port=8888):
        self.host = host
        self.port = port
        self.reader = None
        self.writer = None
        self.on_response = None  # callback(response_dict) if set
        self.on_log = None       # callback(str) if set
        
    async def connect(self):
        """Connect to the server"""
        self.reader, self.writer = await asyncio.open_connection(
            self.host, self.port
        )
        if self.on_log: self.on_log(f"Connected to server at {self.host}:{self.port}")
        
    async def send_number(self, number):
        """Send a number to the server"""
        request_id = str(uuid.uuid4())[:8]  # Short ID for easier tracking
        
        message = {
            'id': request_id,
            'number': number
        }
        
        data = json.dumps(message).encode()
        self.writer.write(data)
        await self.writer.drain()
        
        if self.on_log: self.on_log(f"Sent number {number} (ID {request_id})")
        return request_id
        
    async def receive_responses(self):
        """Continuously receive responses from the server"""
        while True:
            try:
                data = await self.reader.readline()
                if not data:
                    if self.on_log: self.on_log("Server closed connection")
                    break
                    
                response = json.loads(data.decode())
                if self.on_response:
                    self.on_response(response)
                else:
                    print(f"\n>>> Received response: {response['message']}")
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                if self.on_log: self.on_log(f"Receive error: {e}")
                break
                
    async def close(self):
        """Close the connection"""
        if self.writer:
            self.writer.close()
            await self.writer.wait_closed()
            if self.on_log: self.on_log("Connection closed")

# --- GUI Implementation ---
class ClientGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Async Client")
        self.loop = asyncio.new_event_loop()
        self.client = AsyncClient()
        self.client.on_response = self.handle_response
        self.client.on_log = self.handle_log
        self.msg_queue = queue.Queue()

        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.build_ui()
        self.poll_queue()

    def build_ui(self):
        top = tk.Frame(self.root); top.pack(fill='x', padx=8, pady=8)
        tk.Label(top, text="Host:").grid(row=0, column=0, sticky='e')
        self.ent_host = tk.Entry(top, width=12); self.ent_host.insert(0, "127.0.0.1"); self.ent_host.grid(row=0, column=1)
        tk.Label(top, text="Port:").grid(row=0, column=2, sticky='e')
        self.ent_port = tk.Entry(top, width=6); self.ent_port.insert(0, "8888"); self.ent_port.grid(row=0, column=3)
        self.btn_connect = tk.Button(top, text="Connect", width=10, command=self.connect)
        self.btn_disconnect = tk.Button(top, text="Disconnect", width=10, state='disabled', command=self.disconnect)
        self.btn_connect.grid(row=0, column=4, padx=4)
        self.btn_disconnect.grid(row=0, column=5, padx=4)

        send_frame = tk.Frame(self.root); send_frame.pack(fill='x', padx=8)
        tk.Label(send_frame, text="Number:").pack(side='left')
        self.ent_number = tk.Entry(send_frame, width=8); self.ent_number.pack(side='left', padx=4)
        self.btn_send = tk.Button(send_frame, text="Send", width=8, command=self.send_number, state='disabled')
        self.btn_send.pack(side='left')

        self.text = tk.Text(self.root, height=22, width=90)
        self.text.pack(fill='both', expand=True, padx=8, pady=8)

    def handle_response(self, resp):
        self.msg_queue.put(f"[RESPONSE] ID={resp['id']} number={resp['number']} -> {resp['message']}")

    def handle_log(self, msg):
        self.msg_queue.put(f"[LOG] {msg}")

    def poll_queue(self):
        try:
            while True:
                line = self.msg_queue.get_nowait()
                self.text.insert(tk.END, line + '\n')
                self.text.see(tk.END)
        except queue.Empty:
            pass
        self.root.after(100, self.poll_queue)

    def connect(self):
        host = self.ent_host.get().strip()
        port = int(self.ent_port.get().strip())
        self.client.host = host
        self.client.port = port
        async def do_connect():
            await self.client.connect()
            asyncio.create_task(self.client.receive_responses())
        asyncio.run_coroutine_threadsafe(do_connect(), self.loop)
        self.btn_connect.config(state='disabled')
        self.btn_disconnect.config(state='normal')
        self.btn_send.config(state='normal')

    def disconnect(self):
        async def do_close():
            await self.client.close()
        asyncio.run_coroutine_threadsafe(do_close(), self.loop)
        self.btn_connect.config(state='normal')
        self.btn_disconnect.config(state='disabled')
        self.btn_send.config(state='disabled')

    def send_number(self):
        try:
            n = int(self.ent_number.get().strip())
        except ValueError:
            self.handle_log("Invalid number")
            return
        asyncio.run_coroutine_threadsafe(self.client.send_number(n), self.loop)

    def run(self):
        def on_close():
            self.disconnect()
            self.root.destroy()
            self.loop.call_soon_threadsafe(self.loop.stop)
            sys.exit(0)
        self.root.protocol("WM_DELETE_WINDOW", on_close)
        self.root.mainloop()

async def main():
    # Create client instance
    client = AsyncClient()
    
    try:
        # Connect to server
        await client.connect()
        
        # Start receiving responses in the background
        receive_task = asyncio.create_task(client.receive_responses())
        
        # Send numbers to the server
        print("\n--- Sending requests ---")
        
        # Send number 10 (will take 10 seconds)
        id1 = await client.send_number(10)
        
        # Wait a moment before sending the second number
        await asyncio.sleep(0.5)
        
        # Send number 2 (will take 2 seconds)
        id2 = await client.send_number(2)
        
        print("\n--- Waiting for responses ---")
        print("Note: Response for number 2 should arrive before number 10\n")
        
        # Wait for responses (give enough time for the longest delay)
        await asyncio.sleep(12)
        
        # Cancel the receive task
        receive_task.cancel()
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        # Close connection
        await client.close()

async def interactive_mode():
    """Interactive mode where user can send numbers manually"""
    client = AsyncClient()
    
    try:
        await client.connect()
        
        # Start receiving responses in the background
        receive_task = asyncio.create_task(client.receive_responses())
        
        print("\n--- Interactive Mode ---")
        print("Enter numbers to send to the server (or 'quit' to exit)")
        print("The server will respond after N seconds, where N is the number you send\n")
        
        while True:
            try:
                # Get user input
                user_input = await asyncio.get_event_loop().run_in_executor(
                    None, input, "Enter a number: "
                )
                
                if user_input.lower() == 'quit':
                    break
                    
                number = int(user_input)
                await client.send_number(number)
                
            except ValueError:
                print("Please enter a valid number or 'quit'")
            except Exception as e:
                print(f"Error: {e}")
                
        receive_task.cancel()
        
    finally:
        await client.close()

if __name__ == "__main__":
    print("Async Client Demo")
    print("-" * 40)
    print("1. tự chạy gửi 10 và 2")
    print("2. Interactive mode (send custom numbers)")
    print("3. GUI mode")
    print("-" * 40)
    
    choice = input("Choose mode (1 / 2 / 3): ").strip()
    
    try:
        if choice == '2':
            asyncio.run(interactive_mode())
        elif choice == '3':
            gui = ClientGUI()
            gui.run()
        else:
            asyncio.run(main())
    except KeyboardInterrupt:
        print("\nClient shutting down...")