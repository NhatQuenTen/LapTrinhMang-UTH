import asyncio

class ChatClient:
    def __init__(self, address='127.0.0.1', port=1111):
        self.address = address
        self.port = port
        self.reader = None
        self.writer = None
        self._stop = False

    async def connect(self):
        try:
            self.reader, self.writer = await asyncio.open_connection(self.address, self.port)
            print("Chat TCP client connected")
            asyncio.create_task(self.receive())
        except Exception as e:
            print(f"Connection error: {e}")

    async def receive(self):
        try:
            while not self._stop:
                data = await self.reader.read(1024)
                if not data:
                    break
                print(data.decode().strip())
        except Exception as e:
            print(f"Receiving error: {e}")
        finally:
            print("Chat TCP client disconnected")
            if not self._stop:
                await asyncio.sleep(1)
                await self.connect()

    async def send(self, message):
        if self.writer is not None:
            self.writer.write(message.encode() + b'\n')
            await self.writer.drain()

    async def disconnect(self):
        self._stop = True
        if self.writer is not None:
            self.writer.close()
            await self.writer.wait_closed()

async def main():
    import sys
    address = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 1111

    print(f"TCP server address: {address}")
    print(f"TCP server port: {port}")

    client = ChatClient(address, port)
    await client.connect()

    print("Press Enter to stop the client or '!' to disconnect and reconnect...")

    loop = asyncio.get_event_loop()
    while True:
        line = await loop.run_in_executor(None, input)
        if line == "":
            break
        elif line == "!":
            print("Client disconnecting...")
            await client.disconnect()
            print("Done!")
            await asyncio.sleep(1)
            await client.connect()
        else:
            await client.send(line)

    print("Client disconnecting...")
    await client.disconnect()
    print("Done!")

if __name__ == "__main__":
    asyncio.run(main())
