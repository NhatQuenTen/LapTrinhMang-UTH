# server.py - File Upload Server
import asyncio
import aiofiles
import aiohttp
from aiohttp import web
import os
from datetime import datetime
import mimetypes
import threading
import argparse

# Optional GUI / client deps
try:
    import tkinter as tk
    from tkinter import filedialog, ttk, messagebox
except ImportError:
    tk = None
try:
    import requests
except ImportError:
    requests = None

class AsyncFileUploadServer:
    def __init__(self, upload_dir=r"D:\DaiHoc\LapTrinhMang\uploadfile", port=8080):
        self.upload_dir = upload_dir
        self.port = port
        self.app = web.Application(client_max_size=1024**3)  # 1GB max file size
        self._setup_routes()
        self._ensure_upload_dir()
    
    def _ensure_upload_dir(self):
        """Create upload directory if it doesn't exist"""
        os.makedirs(self.upload_dir, exist_ok=True)
        print(f"📁 Upload directory: {os.path.abspath(self.upload_dir)}")
    
    def _setup_routes(self):
        """Setup server routes"""
        self.app.router.add_post('/upload', self.handle_upload)
        self.app.router.add_get('/status', self.handle_status)
        # --- new UI & management routes ---
        self.app.router.add_get('/', self.serve_upload_page)
        self.app.router.add_get('/files', self.list_uploaded_files)
        self.app.router.add_get('/download/{filename}', self.download_file)
        self.app.router.add_delete('/file/{filename}', self.delete_file)
    
    def _generate_timestamped_filename(self, original_filename):
        """Generate filename with current timestamp"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        name, ext = os.path.splitext(original_filename)
        return f"{name}_{timestamp}{ext}"
    
    async def handle_upload(self, request):
        """Handle file upload requests"""
        try:
            reader = await request.multipart()
            uploaded_files = []
            
            async for part in reader:
                if part.name == 'file':
                    original_filename = part.filename
                    if not original_filename:
                        continue
                    
                    # Get file info
                    mime_type = mimetypes.guess_type(original_filename)[0]
                    print(f"📤 Uploading: {original_filename} (MIME: {mime_type})")
                    
                    # Generate timestamped filename
                    new_filename = self._generate_timestamped_filename(original_filename)
                    file_path = os.path.join(self.upload_dir, new_filename)
                    
                    # Save file asynchronously
                    async with aiofiles.open(file_path, 'wb') as f:
                        async for chunk in part:
                            await f.write(chunk)
                    
                    file_size = os.path.getsize(file_path)
                    print(f"✅ Saved: {new_filename} ({file_size} bytes)")
                    
                    uploaded_files.append({
                        'original_name': original_filename,
                        'saved_name': new_filename,
                        'size': file_size,
                        'mime_type': mime_type,
                        'upload_time': datetime.now().isoformat()
                    })
            
            return web.json_response({
                'status': 'success',
                'message': f'Successfully uploaded {len(uploaded_files)} files',
                'files': uploaded_files
            })
            
        except Exception as e:
            print(f"❌ Upload error: {e}")
            return web.json_response({
                'status': 'error',
                'message': str(e)
            }, status=500)
    
    async def handle_status(self, request):
        """Handle status requests"""
        return web.json_response({
            'status': 'Server is running',
            'upload_dir': self.upload_dir,
            'timestamp': datetime.now().isoformat()
        })
    
    
    async def start_server(self):
        """Start the server"""
        runner = web.AppRunner(self.app)
        await runner.setup()
        site = web.TCPSite(runner, 'localhost', self.port)
        await site.start()
        
        print("="*50)
        print("🚀 ASYNC FILE UPLOAD SERVER STARTED")
        print("="*50)
        print(f"🌐 Web Interface: http://localhost:{self.port}")
        print(f"📡 Upload API: http://localhost:{self.port}/upload")
        print(f"📁 Files saved to: {os.path.abspath(self.upload_dir)}")
        print(f"💾 Max file size: 1GB")
        print("="*50)
        
        return runner

    # --- NEW: safe path helper ---
    def _safe_path(self, filename: str):
        filename = os.path.basename(filename)
        return os.path.join(self.upload_dir, filename)

    # --- NEW: list uploaded files (JSON) ---
    async def list_uploaded_files(self, request):
        try:
            items = []
            for name in sorted(os.listdir(self.upload_dir)):
                p = os.path.join(self.upload_dir, name)
                if os.path.isfile(p):
                    st = os.stat(p)
                    items.append({
                        "name": name,
                        "size": st.st_size,
                        "modified": datetime.fromtimestamp(st.st_mtime).isoformat()
                    })
            return web.json_response({"status": "success", "files": items})
        except Exception as e:
            return web.json_response({"status": "error", "message": str(e)}, status=500)

    # --- NEW: download endpoint ---
    async def download_file(self, request):
        filename = request.match_info.get("filename")
        path = self._safe_path(filename)
        if not os.path.isfile(path):
            return web.Response(status=404, text="File not found")
        return web.FileResponse(path, headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        })

    # --- NEW: delete file ---
    async def delete_file(self, request):
        filename = request.match_info.get("filename")
        path = self._safe_path(filename)
        if not os.path.isfile(path):
            return web.json_response({"status": "error", "message": "Not found"}, status=404)
        try:
            os.remove(path)
            return web.json_response({"status": "success", "message": "Deleted"})
        except Exception as e:
            return web.json_response({"status": "error", "message": str(e)}, status=500)

    # --- NEW: web UI page ---
    async def serve_upload_page(self, request):
        html = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Async File Upload Server</title>
<style>
body { font-family: Arial, sans-serif; margin: 0 auto; max-width: 960px; padding: 20px; }
h1 { margin-top:0; }
#drop { border:3px dashed #007bff; padding:40px; text-align:center; border-radius:16px; background:#f8f9fa; cursor:pointer; transition:.25s; }
#drop.drag { background:#e3f2fd; border-color:#0056b3; }
.btn { background:#007bff; color:#fff; border:none; padding:10px 18px; border-radius:6px; cursor:pointer; }
.btn:disabled { background:#6c757d; cursor:not-allowed; }
table { width:100%; border-collapse:collapse; margin-top:20px; }
th,td { border:1px solid #ddd; padding:8px; font-size:14px; }
th { background:#f1f3f5; }
.progress-wrap { margin-top:18px; display:none; }
.bar { height:10px; background:linear-gradient(90deg,#007bff,#28a745); width:0%; border-radius:4px; transition:width .25s; }
.actions button { margin-right:6px; }
.small { font-size:12px; color:#555; }
.status-ok { color:#28a745; }
.status-fail { color:#dc3545; }
</style>
</head>
<body>
<h1>🚀 Async File Upload Server</h1>
<p class="small">Drag & drop or select multiple files. Manage existing uploaded files below.</p>
<div id="drop">
  <strong>📁 Drop files here</strong><br>
  <span class="small">or click to select</span>
  <input id="picker" type="file" multiple style="display:none">
</div>

<div class="progress-wrap" id="batchProgressWrap">
  <div style="display:flex;justify-content:space-between;">
    <span id="progressLabel">Uploading...</span><span id="progressPct">0%</span>
  </div>
  <div style="background:#e9ecef;height:10px;border-radius:4px;overflow:hidden;margin-top:4px;">
    <div class="bar" id="batchBar"></div>
  </div>
</div>

<div style="margin-top:14px;">
  <button class="btn" id="uploadBtn" disabled>📤 Upload Selected</button>
  <button class="btn" id="clearBtn" disabled style="background:#6c757d;">🗑️ Clear</button>
</div>

<h2 style="margin-top:34px;">📂 Uploaded Files</h2>
<table id="filesTbl">
  <thead><tr><th>Name</th><th>Size</th><th>Modified</th><th>Actions</th></tr></thead>
  <tbody id="filesBody"><tr><td colspan="4" style="text-align:center;">Loading...</td></tr></tbody>
</table>

<script>
const drop = document.getElementById('drop');
const picker = document.getElementById('picker');
const uploadBtn = document.getElementById('uploadBtn');
const clearBtn = document.getElementById('clearBtn');
const filesBody = document.getElementById('filesBody');
const batchWrap = document.getElementById('batchProgressWrap');
const batchBar = document.getElementById('batchBar');
const progressLabel = document.getElementById('progressLabel');
const progressPct = document.getElementById('progressPct');

let queue = [];

drop.addEventListener('click', () => picker.click());
picker.addEventListener('change', e => addFiles(e.target.files));

['dragenter','dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('drag'); }));
['dragleave','drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); if(ev==='drop'){ addFiles(e.dataTransfer.files);} drop.classList.remove('drag'); }));

function addFiles(fileList){
  queue = queue.concat(Array.from(fileList));
  refreshQueueState();
}
function refreshQueueState(){
  uploadBtn.disabled = queue.length===0;
  clearBtn.disabled = queue.length===0;
  if(queue.length){
    progressLabel.textContent = queue.length + " file(s) ready";
  } else {
    progressLabel.textContent = "No files";
  }
}

clearBtn.addEventListener('click', () => { queue = []; refreshQueueState(); });

uploadBtn.addEventListener('click', async () => {
  if(!queue.length) return;
  uploadBtn.disabled = true; clearBtn.disabled = true;
  batchWrap.style.display='block';
  progressLabel.textContent = "Uploading...";
  let done = 0;
  for(const f of queue){
     const fd = new FormData();
     fd.append('file', f);
     try{
       await fetch('/upload', { method:'POST', body: fd });
     }catch(e){}
     done++;
     const pct = Math.round(done / queue.length * 100);
     batchBar.style.width = pct + '%';
     progressPct.textContent = pct + '%';
  }
  queue = [];
  refreshQueueState();
  setTimeout(()=>{ batchWrap.style.display='none'; batchBar.style.width='0%'; progressPct.textContent='0%'; }, 700);
  loadFiles();
});

async function loadFiles(){
  filesBody.innerHTML = '<tr><td colspan="4" style="text-align:center;">Loading...</td></tr>';
  try{
    const r = await fetch('/files');
    const j = await r.json();
    if(!j.files || !j.files.length){
      filesBody.innerHTML = '<tr><td colspan="4" style="text-align:center;">No files</td></tr>';
      return;
    }
    filesBody.innerHTML = '';
    j.files.forEach(f=>{
      const tr = document.createElement('tr');
      tr.innerHTML = `
        <td>${f.name}</td>
        <td>${(f.size/1024/1024).toFixed(2)} MB</td>
        <td>${new Date(f.modified).toLocaleString()}</td>
        <td class="actions">
          <button class="btn" style="padding:4px 10px;font-size:12px;" onclick="downloadFile('${encodeURIComponent(f.name)}')">⬇️</button>
          <button class="btn" style="background:#dc3545;padding:4px 10px;font-size:12px;" onclick="deleteFile('${encodeURIComponent(f.name)}')">🗑️</button>
        </td>`;
      filesBody.appendChild(tr);
    });
  }catch(e){
    filesBody.innerHTML = '<tr><td colspan="4" style="text-align:center;color:#dc3545;">Error loading files</td></tr>';
  }
}
async function deleteFile(name){
  if(!confirm('Delete file?')) return;
  await fetch('/file/' + name, { method:'DELETE' });
  loadFiles();
}
function downloadFile(name){
  window.location = '/download/' + name;
}

loadFiles();
setInterval(loadFiles, 8000);
</script>
</body>
</html>
"""
        return web.Response(text=html, content_type='text/html')
# --- New Desktop GUI Client -------------------------------------------------
class FileUploadGUI:
    def __init__(self, server_port=8080):
        self.server_url = f"http://localhost:{server_port}/upload"
        self.root = tk.Tk()
        self.root.title("Async File Upload Client")
        self.files = []  # list of (path, size_bytes, status)
        self._build_ui()

    def _build_ui(self):
        frm = ttk.Frame(self.root, padding=12)
        frm.pack(fill="both", expand=True)

        btn_bar = ttk.Frame(frm)
        btn_bar.pack(fill="x", pady=(0, 8))

        ttk.Button(btn_bar, text="Add Files", command=self.add_files).pack(side="left")
        self.upload_btn = ttk.Button(btn_bar, text="Upload", command=self.upload_all, state="disabled")
        self.upload_btn.pack(side="left", padx=5)
        ttk.Button(btn_bar, text="Clear", command=self.clear_files).pack(side="left")

        self.tree = ttk.Treeview(frm, columns=("size", "status"), show="headings", height=12)
        self.tree.heading("size", text="Size (MB)")
        self.tree.heading("status", text="Status")
        self.tree.column("size", width=120, anchor="center")
        self.tree.column("status", width=160, anchor="center")
        self.tree.pack(fill="both", expand=True)

        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(frm, textvariable=self.status_var, anchor="w").pack(fill="x", pady=(6, 0))

    def add_files(self):
        paths = filedialog.askopenfilenames(title="Select files to upload")
        for p in paths:
            if not any(p == f[0] for f in self.files):
                try:
                    size = os.path.getsize(p)
                except OSError:
                    continue
                self.files.append([p, size, "Pending"])
        self._refresh()
        if self.files:
            self.upload_btn.config(state="normal")

    def clear_files(self):
        self.files.clear()
        self._refresh()
        self.upload_btn.config(state="disabled")
        self.status_var.set("Cleared")

    def _refresh(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        for (p, size, st) in self.files:
            self.tree.insert("", "end", iid=p, values=(f"{size/1024/1024:.2f}", st), text=os.path.basename(p))

    def upload_all(self):
        if not requests:
            messagebox.showerror("Missing dependency", "requests not installed.\nRun: pip install requests")
            return
        self.upload_btn.config(state="disabled")
        threading.Thread(target=self._do_uploads, daemon=True).start()

    def _do_uploads(self):
        success = 0
        total = len(self.files)
        for idx, entry in enumerate(self.files):
            path, size, _ = entry
            fname = os.path.basename(path)
            entry[2] = "Uploading..."
            self._update_row(path)
            try:
                with open(path, "rb") as f:
                    files = {'file': (fname, f)}
                    resp = requests.post(self.server_url, files=files, timeout=600)
                if resp.ok and resp.json().get("status") == "success":
                    entry[2] = "Done ✅"
                    success += 1
                else:
                    entry[2] = f"Fail ❌"
            except Exception as e:
                entry[2] = f"Error"
                print(f"GUI upload error for {fname}: {e}")
            self._update_row(path)
            self.status_var.set(f"Uploaded {idx+1}/{total}")
        self.status_var.set(f"Completed: {success}/{total} successful")
        if self.files:
            self.upload_btn.config(state="normal")

    def _update_row(self, path):
        self.root.after(0, self._refresh)

    def run(self):
        self.root.mainloop()

# --- Helper for starting server in background (GUI mode) --------------------
def start_server_in_thread(upload_dir="uploads", port=8080):
    def _runner():
        async def _start():
            server = AsyncFileUploadServer(upload_dir=upload_dir, port=port)
            await server.start_server()
            while True:
                await asyncio.sleep(3600)
        asyncio.run(_start())
    threading.Thread(target=_runner, daemon=True).start()

async def main():
    # Create server instance
    server = AsyncFileUploadServer(upload_dir=r"D:\DaiHoc\LapTrinhMang\uploadfile", port=8080)
    
    # Start server
    runner = await server.start_server()
    
    try:
        print("✅ Server running... Press Ctrl+C to stop")
        while True:
            await asyncio.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Shutting down server...")
    finally:
        await runner.cleanup()
        print("✅ Server stopped")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Async file upload server")
    parser.add_argument("--gui", action="store_true", help="Launch desktop GUI client")
    parser.add_argument("--port", type=int, default=8080, help="Port (default 8080)")
    parser.add_argument("--dir", type=str, default=r"D:\DaiHoc\LapTrinhMang\uploadfile", help="Upload directory")
    args = parser.parse_args()

    if args.gui:
        if tk is None:
            print("❌ Tkinter not available. Install or use --no-gui mode.")
        else:
            print("📦 Ensure installed: pip install aiohttp aiofiles requests")
            start_server_in_thread(upload_dir=args.dir, port=args.port)
            print(f"🖥️  GUI mode: server running at http://localhost:{args.port}")
            gui = FileUploadGUI(server_port=args.port)
            gui.run()
    else:
        print("📦 Make sure you have installed: pip install aiohttp aiofiles")
        asyncio.run(main())