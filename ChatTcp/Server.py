import asyncio

clients = set()

class ChatServerProtocol(asyncio.Protocol):
    def __init__(self):
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport
        peername = transport.get_extra_info('peername')
        print(f"Chat TCP session with {peername} connected!")
        clients.add(self.transport)

        # Send welcome message
        message = "Hello from TCP chat! Please send a message or '!' to disconnect the client!\n"
        self.transport.write(message.encode())

    def data_received(self, data):
        message = data.decode().strip()
        peername = self.transport.get_extra_info('peername')
        print(f"Incoming from {peername}: {message}")

        if message == "!":
            self.transport.close()
            return

        # Broadcast to all clients
        for client in clients:
            if client != self.transport:
                client.write(f"{peername}: {message}\n".encode())

    def connection_lost(self, exc):
        peername = self.transport.get_extra_info('peername')
        print(f"Chat TCP session with {peername} disconnected!")
        clients.discard(self.transport)

async def main():
    port = 1111
    loop = asyncio.get_running_loop()

    server = await loop.create_server(
        lambda: ChatServerProtocol(),
        '0.0.0.0', port
    )

    print(f"TCP chat server started on port {port}")
    print("Press Ctrl+C to stop the server.")
    try:
        async with server:
            await server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopping...")

if __name__ == "__main__":
    asyncio.run(main())
