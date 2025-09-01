# server.py - Async File Upload Server
import asyncio
import aiofiles
import aiohttp
from aiohttp import web, multipart
import os
from datetime import datetime
import mimetypes

class AsyncFileUploadServer:
    def __init__(self, upload_dir="uploads", port=8080):
        self.upload_dir = upload_dir
        self.port = port
        self.app = web.Application(client_max_size=1024**3)  # 1GB max file size
        self._setup_routes()
        self._ensure_upload_dir()
    
    def _ensure_upload_dir(self):
        """Create upload directory if it doesn't exist"""
        os.makedirs(self.upload_dir, exist_ok=True)
    
    def _setup_routes(self):
        """Setup server routes"""
        self.app.router.add_post('/upload', self.handle_upload)
        self.app.router.add_get('/status', self.handle_status)
    
    def _generate_timestamped_filename(self, original_filename):
        """Generate filename with current timestamp"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # microseconds to milliseconds
        name, ext = os.path.splitext(original_filename)
        return f"{name}_{timestamp}{ext}"
    
    async def handle_upload(self, request):
        """Handle file upload requests"""
        try:
            reader = await request.multipart()
            uploaded_files = []
            
            async for part in reader:
                if part.name == 'file':
                    # Get original filename
                    original_filename = part.filename
                    if not original_filename:
                        continue
                    
                    # Validate file type (MP3/MP4 and others)
                    mime_type = mimetypes.guess_type(original_filename)[0]
                    print(f"Uploading: {original_filename} (MIME: {mime_type})")
                    
                    # Generate timestamped filename
                    new_filename = self._generate_timestamped_filename(original_filename)
                    file_path = os.path.join(self.upload_dir, new_filename)
                    
                    # Save file asynchronously
                    async with aiofiles.open(file_path, 'wb') as f:
                        async for chunk in part:
                            await f.write(chunk)
                    
                    uploaded_files.append({
                        'original_name': original_filename,
                        'saved_name': new_filename,
                        'size': os.path.getsize(file_path),
                        'mime_type': mime_type,
                        'upload_time': datetime.now().isoformat()
                    })
            
            return web.json_response({
                'status': 'success',
                'message': f'Successfully uploaded {len(uploaded_files)} files',
                'files': uploaded_files
            })
            
        except Exception as e:
            return web.json_response({
                'status': 'error',
                'message': str(e)
            }, status=500)
    
    async def handle_status(self, request):
        """Handle status requests"""
        return web.json_response({'status': 'Server is running'})
    
    async def start_server(self):
        """Start the async server"""
        runner = web.AppRunner(self.app)
        await runner.setup()
        site = web.TCPSite(runner, 'localhost', self.port)
        await site.start()
        print(f"Server started on http://localhost:{self.port}")
        return runner


# client.py - Async File Upload Client
import aiohttp
import asyncio
import os
from pathlib import Path

class AsyncFileUploadClient:
    def __init__(self, server_url="http://localhost:8080"):
        self.server_url = server_url
        self.upload_endpoint = f"{server_url}/upload"
    
    async def upload_file(self, session, file_path):
        """Upload a single file asynchronously"""
        try:
            file_path = Path(file_path)
            if not file_path.exists():
                return {'error': f'File not found: {file_path}'}
            
            print(f"Starting upload: {file_path.name}")
            
            async with aiofiles.open(file_path, 'rb') as f:
                data = aiohttp.FormData()
                data.add_field('file', f, filename=file_path.name)
                
                async with session.post(self.upload_endpoint, data=data) as response:
                    result = await response.json()
                    result['local_file'] = str(file_path)
                    print(f"Completed upload: {file_path.name}")
                    return result
                    
        except Exception as e:
            return {'error': str(e), 'local_file': str(file_path)}
    
    async def upload_multiple_files(self, file_paths, max_concurrent=5):
        """Upload multiple files simultaneously with concurrency control"""
        connector = aiohttp.TCPConnector(limit=20, limit_per_host=10)
        timeout = aiohttp.ClientTimeout(total=300)  # 5 minutes timeout
        
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            # Create semaphore to limit concurrent uploads
            semaphore = asyncio.Semaphore(max_concurrent)
            
            async def upload_with_semaphore(file_path):
                async with semaphore:
                    return await self.upload_file(session, file_path)
            
            # Create tasks for all file uploads
            tasks = [upload_with_semaphore(file_path) for file_path in file_paths]
            
            # Execute all uploads concurrently
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            return results


# main.py - Example usage and test
async def run_server():
    """Run the server"""
    server = AsyncFileUploadServer(upload_dir="uploads", port=8080)
    runner = await server.start_server()
    
    try:
        # Keep server running
        while True:
            await asyncio.sleep(3600)  # Sleep for 1 hour
    except KeyboardInterrupt:
        print("Shutting down server...")
    finally:
        await runner.cleanup()

async def run_client_demo():
    """Demonstrate client uploading multiple files"""
    client = AsyncFileUploadClient()
    
    # Example file paths (replace with actual file paths)
    file_paths = [
        "sample_audio.mp3",
        "sample_video.mp4",
        "document.pdf",
        "image.jpg",
        "data.csv"
    ]
    
    # Filter existing files
    existing_files = [f for f in file_paths if os.path.exists(f)]
    
    if not existing_files:
        print("No sample files found. Creating dummy files for demo...")
        # Create sample files for demonstration
        os.makedirs("demo_files", exist_ok=True)
        demo_files = []
        
        for i in range(3):
            demo_file = f"demo_files/sample_{i}.txt"
            with open(demo_file, 'w') as f:
                f.write(f"Sample file {i} content\n" * 1000)
            demo_files.append(demo_file)
        
        existing_files = demo_files
    
    print(f"Uploading {len(existing_files)} files simultaneously...")
    
    # Upload files with max 3 concurrent uploads
    results = await client.upload_multiple_files(existing_files, max_concurrent=3)
    
    # Display results
    print("\n=== Upload Results ===")
    for result in results:
        if isinstance(result, dict):
            if 'error' in result:
                print(f"❌ Error uploading {result.get('local_file', 'unknown')}: {result['error']}")
            else:
                print(f"✅ Success: {result.get('local_file', 'unknown')}")
                if 'files' in result:
                    for file_info in result['files']:
                        print(f"   → Saved as: {file_info['saved_name']}")
                        print(f"   → Size: {file_info['size']} bytes")
                        print(f"   → Upload time: {file_info['upload_time']}")
        else:
            print(f"❌ Unexpected error: {result}")

# Utility function to create sample media files for testing
def create_sample_files():
    """Create sample files for testing (MP3, MP4, etc.)"""
    import random
    import string
    
    os.makedirs("sample_files", exist_ok=True)
    
    # Create sample files with different extensions
    extensions = ['.mp3', '.mp4', '.txt', '.pdf', '.jpg']
    
    for i, ext in enumerate(extensions):
        filename = f"sample_files/test_file_{i}{ext}"
        size = random.randint(1024, 1024*1024)  # 1KB to 1MB
        
        with open(filename, 'wb') as f:
            f.write(os.urandom(size))
        
        print(f"Created: {filename} ({size} bytes)")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "server":
            print("Starting server...")
            asyncio.run(run_server())
        elif sys.argv[1] == "client":
            print("Running client demo...")
            asyncio.run(run_client_demo())
        elif sys.argv[1] == "create-samples":
            print("Creating sample files...")
            create_sample_files()
        else:
            print("Usage: python script.py [server|client|create-samples]")
    else:
        print("Usage:")
        print("  python script.py server          # Start the upload server")
        print("  python script.py client          # Run client upload demo")
        print("  python script.py create-samples  # Create sample files for testing")