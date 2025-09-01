import asyncio
import json
import threading, queue, tkinter as tk, sys

LOG_QUEUE = queue.Queue()
GUI_MODE = False
SERVER_THREAD = None
ASYNC_LOOP = None
RUNNING_SERVER = {'server': None}

def log(msg: str):
    if GUI_MODE:
        LOG_QUEUE.put(msg)
    else:
        print(msg)

async def handle_client(reader, writer):
    """Handle individual client connections"""
    client_addr = writer.get_extra_info('peername')
    log(f"Client connected from {client_addr}")
    try:
        while True:
            data = await reader.read(1024)
            if not data:
                break
            try:
                message = json.loads(data.decode())
                number = message['number']
                request_id = message['id']
                log(f"Received number {number} with request ID {request_id}")
                asyncio.create_task(delayed_response(writer, number, request_id))
            except (json.JSONDecodeError, KeyError) as e:
                log(f"Error processing message: {e}")
    except asyncio.CancelledError:
        pass
    except Exception as e:
        log(f"Error handling client: {e}")
    finally:
        log(f"Client {client_addr} disconnected")
        writer.close()
        await writer.wait_closed()

async def delayed_response(writer, number, request_id):
    """Send response after delay based on the number"""
    try:
        log(f"Waiting {number} seconds for request {request_id}...")
        await asyncio.sleep(number)
        response = {
            'id': request_id,
            'number': number,
            'message': f"Processed number {number} after {number} seconds"
        }
        response_data = json.dumps(response).encode() + b'\n'
        writer.write(response_data)
        await writer.drain()
        log(f"Sent response for request {request_id} (number: {number})")
    except Exception as e:
        log(f"Error sending delayed response: {e}")

async def start_async_server():
    server = await asyncio.start_server(handle_client, '127.0.0.1', 8888)
    RUNNING_SERVER['server'] = server
    addr = server.sockets[0].getsockname()
    log(f"Server running on {addr[0]}:{addr[1]}")
    log("Waiting for connections...")
    async with server:
        await server.serve_forever()

def server_thread_target():
    global ASYNC_LOOP
    ASYNC_LOOP = asyncio.new_event_loop()
    asyncio.set_event_loop(ASYNC_LOOP)
    try:
        ASYNC_LOOP.run_until_complete(start_async_server())
    except Exception as e:
        log(f"Server error: {e}")
    finally:
        ASYNC_LOOP.close()

def start_server_gui(btn_start, btn_stop):
    global SERVER_THREAD
    if SERVER_THREAD and SERVER_THREAD.is_alive():
        log("Server already running")
        return
    SERVER_THREAD = threading.Thread(target=server_thread_target, daemon=True)
    SERVER_THREAD.start()
    btn_start.config(state='disabled')
    btn_stop.config(state='normal')
    log("Starting server thread...")

def stop_server_gui(btn_start, btn_stop):
    if RUNNING_SERVER['server'] and ASYNC_LOOP:
        def stopper():
            RUNNING_SERVER['server'].close()
            log("Stopping server...")
        ASYNC_LOOP.call_soon_threadsafe(stopper)
    btn_start.config(state='normal')
    btn_stop.config(state='disabled')

def pump_logs(text_widget):
    try:
        while True:
            line = LOG_QUEUE.get_nowait()
            text_widget.insert(tk.END, line + '\n')
            text_widget.see(tk.END)
    except queue.Empty:
        pass
    text_widget.after(100, pump_logs, text_widget)

def run_gui():
    global GUI_MODE
    GUI_MODE = True
    root = tk.Tk()
    root.title("Async Server")
    frm = tk.Frame(root)
    frm.pack(fill='both', expand=True, padx=8, pady=8)

    btn_frame = tk.Frame(frm)
    btn_frame.pack(fill='x')
    btn_start = tk.Button(btn_frame, text="Start Server", width=12,
                          command=lambda: start_server_gui(btn_start, btn_stop))
    btn_stop = tk.Button(btn_frame, text="Stop Server", width=12,
                         command=lambda: stop_server_gui(btn_start, btn_stop), state='disabled')
    btn_start.pack(side='left', padx=4)
    btn_stop.pack(side='left', padx=4)

    text = tk.Text(frm, height=25, width=90)
    text.pack(fill='both', expand=True, pady=6)
    pump_logs(text)

    def on_close():
        stop_server_gui(btn_start, btn_stop)
        root.destroy()
        if ASYNC_LOOP:
            ASYNC_LOOP.call_soon_threadsafe(ASYNC_LOOP.stop)
        sys.exit(0)

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()

async def main():
    # Start the server
    server = await asyncio.start_server(
        handle_client,
        '127.0.0.1',
        8888
    )
    
    addr = server.sockets[0].getsockname()
    log(f"Server running on {addr[0]}:{addr[1]}")
    log("Waiting for connections...")
    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    # New mode selection
    choice = input("Server mode: 1=Console, 2=GUI : ").strip()
    if choice == '2':
        run_gui()
    else:
        try:
            asyncio.run(main())
        except KeyboardInterrupt:
            log("\nServer shutting down...")