#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DNS Client - Ứng dụng phân giải tên miền thành địa chỉ IP
Hỗ trợ cả giao diện dòng lệnh và GUI
"""

import socket
import struct
import random
import sys
import threading
import time
from typing import List, Dict, Optional, Tuple

try:
    import tkinter as tk
    from tkinter import ttk, scrolledtext, messagebox
    GUI_AVAILABLE = True
except ImportError:
    GUI_AVAILABLE = False
    print("Tkinter không khả dụng. Chỉ chạy ở chế độ dòng lệnh.")

class DNSRecord:
    """Lớp đại diện cho một bản ghi DNS"""
    def __init__(self, name: str, record_type: str, data: str, ttl: int = 0):
        self.name = name
        self.record_type = record_type
        self.data = data
        self.ttl = ttl
        self.timestamp = time.time()
    
    def is_expired(self) -> bool:
        """Kiểm tra xem bản ghi có hết hạn không"""
        return time.time() - self.timestamp > self.ttl

class DNSClient:
    """DNS Client để phân giải tên miền"""
    
    # DNS Record Types
    TYPE_A = 1      # IPv4 address
    TYPE_AAAA = 28  # IPv6 address
    TYPE_CNAME = 5  # Canonical name
    TYPE_MX = 15    # Mail exchange
    TYPE_NS = 2     # Name server
    TYPE_TXT = 16   # Text record
    
    # DNS Classes
    CLASS_IN = 1    # Internet
    
    def __init__(self, dns_server: str = "8.8.8.8", port: int = 53, timeout: int = 5):
        self.dns_server = dns_server
        self.port = port
        self.timeout = timeout
        self.cache = {}  # DNS cache
        
    def _build_query(self, domain: str, query_type: int = TYPE_A) -> bytes:
        """Xây dựng DNS query packet"""
        # DNS Header
        query_id = random.randint(0, 65535)
        flags = 0x0100  # Standard query, recursion desired
        questions = 1
        answers = 0
        authority = 0
        additional = 0
        
        header = struct.pack('!HHHHHH', query_id, flags, questions, 
                           answers, authority, additional)
        
        # DNS Question
        question = b''
        for part in domain.split('.'):
            question += struct.pack('B', len(part)) + part.encode('ascii')
        question += b'\x00'  # End of domain name
        question += struct.pack('!HH', query_type, self.CLASS_IN)
        
        return header + question
    
    def _parse_response(self, response: bytes) -> List[DNSRecord]:
        """Phân tích DNS response"""
        records = []
        
        if len(response) < 12:
            return records
            
        # Parse header
        header = struct.unpack('!HHHHHH', response[:12])
        query_id, flags, questions, answers, authority, additional = header
        
        if flags & 0x8000 == 0:  # Not a response
            return records
            
        offset = 12
        
        # Skip questions
        for _ in range(questions):
            while offset < len(response) and response[offset] != 0:
                length = response[offset]
                offset += length + 1
            offset += 5  # Skip null byte + type + class
            
        # Parse answers
        for _ in range(answers):
            if offset >= len(response):
                break
                
            # Parse name (with compression support)
            name_parts = []
            name_offset = offset
            
            while name_offset < len(response):
                length = response[name_offset]
                if length == 0:
                    name_offset += 1
                    break
                elif length & 0xC0 == 0xC0:  # Compression
                    pointer = struct.unpack('!H', response[name_offset:name_offset+2])[0] & 0x3FFF
                    name_offset = pointer
                    continue
                else:
                    name_parts.append(response[name_offset+1:name_offset+1+length].decode('ascii'))
                    name_offset += length + 1
            
            name = '.'.join(name_parts)
            
            # Skip name in answer
            while offset < len(response) and response[offset] != 0:
                if response[offset] & 0xC0 == 0xC0:  # Compression
                    offset += 2
                    break
                else:
                    offset += response[offset] + 1
            else:
                offset += 1
                
            if offset + 10 > len(response):
                break
                
            # Parse type, class, TTL, and data length
            rtype, rclass, ttl, data_length = struct.unpack('!HHIH', response[offset:offset+10])
            offset += 10
            
            if offset + data_length > len(response):
                break
                
            # Parse data based on type
            data = ""
            if rtype == self.TYPE_A and data_length == 4:
                ip_bytes = response[offset:offset+4]
                data = '.'.join(str(b) for b in ip_bytes)
            elif rtype == self.TYPE_AAAA and data_length == 16:
                ip_bytes = response[offset:offset+16]
                data = ':'.join(f'{ip_bytes[i]:02x}{ip_bytes[i+1]:02x}' 
                              for i in range(0, 16, 2))
            elif rtype == self.TYPE_CNAME:
                # Parse CNAME
                cname_offset = offset
                cname_parts = []
                while cname_offset < offset + data_length:
                    length = response[cname_offset]
                    if length == 0:
                        break
                    elif length & 0xC0 == 0xC0:  # Compression
                        pointer = struct.unpack('!H', response[cname_offset:cname_offset+2])[0] & 0x3FFF
                        cname_offset = pointer
                        continue
                    else:
                        cname_parts.append(response[cname_offset+1:cname_offset+1+length].decode('ascii'))
                        cname_offset += length + 1
                data = '.'.join(cname_parts)
            else:
                data = response[offset:offset+data_length].hex()
            
            records.append(DNSRecord(name, rtype, data, ttl))
            offset += data_length
            
        return records
    
    def resolve(self, domain: str, query_type: int = TYPE_A) -> List[DNSRecord]:
        """Phân giải tên miền"""
        cache_key = f"{domain}:{query_type}"
        
        # Kiểm tra cache
        if cache_key in self.cache and not self.cache[cache_key].is_expired():
            return [self.cache[cache_key]]
        
        try:
            # Tạo UDP socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(self.timeout)
            
            # Gửi query
            query = self._build_query(domain, query_type)
            sock.sendto(query, (self.dns_server, self.port))
            
            # Nhận response
            response, addr = sock.recvfrom(512)
            sock.close()
            
            # Phân tích response
            records = self._parse_response(response)
            
            # Lưu vào cache
            for record in records:
                cache_key = f"{record.name}:{record.record_type}"
                self.cache[cache_key] = record
            
            return records
            
        except socket.timeout:
            raise Exception(f"Timeout khi kết nối đến DNS server {self.dns_server}")
        except socket.error as e:
            raise Exception(f"Lỗi socket: {e}")
        except Exception as e:
            raise Exception(f"Lỗi không xác định: {e}")

class DNSClientCLI:
    """Giao diện dòng lệnh cho DNS Client"""
    
    def __init__(self):
        self.client = DNSClient()
        
    def print_header(self):
        """In header của ứng dụng"""
        print("=" * 60)
        print("           DNS CLIENT - PHÂN GIẢI TÊN MIỀN")
        print("=" * 60)
        print()
        
    def print_menu(self):
        """In menu lựa chọn"""
        print("\n" + "=" * 40)
        print("MENU:")
        print("1. Phân giải A record (IPv4)")
        print("2. Phân giải AAAA record (IPv6)")
        print("3. Phân giải CNAME record")
        print("4. Thay đổi DNS server")
        print("5. Hiển thị cache")
        print("6. Xóa cache")
        print("7. Thoát")
        print("=" * 40)
        
    def resolve_domain(self, query_type: int):
        """Phân giải tên miền với loại record cụ thể"""
        domain = input("Nhập tên miền: ").strip()
        if not domain:
            print("Tên miền không được để trống!")
            return
            
        print(f"\nĐang phân giải {domain}...")
        
        try:
            records = self.client.resolve(domain, query_type)
            
            if records:
                print(f"\nKết quả cho {domain}:")
                print("-" * 50)
                for record in records:
                    type_name = {
                        DNSClient.TYPE_A: "A (IPv4)",
                        DNSClient.TYPE_AAAA: "AAAA (IPv6)",
                        DNSClient.TYPE_CNAME: "CNAME"
                    }.get(record.record_type, f"TYPE_{record.record_type}")
                    
                    print(f"Tên: {record.name}")
                    print(f"Loại: {type_name}")
                    print(f"Dữ liệu: {record.data}")
                    print(f"TTL: {record.ttl} giây")
                    print("-" * 50)
            else:
                print(f"Không tìm thấy bản ghi nào cho {domain}")
                
        except Exception as e:
            print(f"Lỗi: {e}")
    
    def change_dns_server(self):
        """Thay đổi DNS server"""
        current = self.client.dns_server
        print(f"\nDNS server hiện tại: {current}")
        new_server = input("Nhập DNS server mới (Enter để giữ nguyên): ").strip()
        
        if new_server:
            try:
                socket.inet_aton(new_server)  # Validate IP
                self.client.dns_server = new_server
                print(f"Đã thay đổi DNS server thành: {new_server}")
            except socket.error:
                print("Địa chỉ IP không hợp lệ!")
    
    def show_cache(self):
        """Hiển thị DNS cache"""
        if not self.client.cache:
            print("\nCache rỗng")
            return
            
        print(f"\nDNS Cache ({len(self.client.cache)} bản ghi):")
        print("-" * 60)
        for key, record in self.client.cache.items():
            expired = " (HẾT HẠN)" if record.is_expired() else ""
            print(f"{key}: {record.data}{expired}")
        print("-" * 60)
    
    def clear_cache(self):
        """Xóa DNS cache"""
        self.client.cache.clear()
        print("Đã xóa cache")
    
    def run(self):
        """Chạy ứng dụng CLI"""
        self.print_header()
        
        while True:
            self.print_menu()
            choice = input("\nNhập lựa chọn (1-7): ").strip()
            
            if choice == '1':
                self.resolve_domain(DNSClient.TYPE_A)
            elif choice == '2':
                self.resolve_domain(DNSClient.TYPE_AAAA)
            elif choice == '3':
                self.resolve_domain(DNSClient.TYPE_CNAME)
            elif choice == '4':
                self.change_dns_server()
            elif choice == '5':
                self.show_cache()
            elif choice == '6':
                self.clear_cache()
            elif choice == '7':
                print("Tạm biệt!")
                break
            else:
                print("Lựa chọn không hợp lệ!")

class DNSClientGUI:
    """Giao diện đồ họa cho DNS Client"""
    
    def __init__(self):
        self.client = DNSClient()
        self.setup_gui()
        
    def setup_gui(self):
        """Thiết lập giao diện"""
        self.root = tk.Tk()
        self.root.title("DNS Client - Phân giải tên miền")
        self.root.geometry("800x600")
        self.root.configure(bg='#f0f0f0')
        
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Title
        title_label = ttk.Label(main_frame, text="DNS CLIENT", 
                               font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=3, pady=10)
        
        # Domain input
        ttk.Label(main_frame, text="Tên miền:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.domain_var = tk.StringVar()
        self.domain_entry = ttk.Entry(main_frame, textvariable=self.domain_var, width=30)
        self.domain_entry.grid(row=1, column=1, padx=5, pady=5)
        
        # Query type
        ttk.Label(main_frame, text="Loại truy vấn:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.query_type_var = tk.StringVar(value="A")
        query_combo = ttk.Combobox(main_frame, textvariable=self.query_type_var,
                                  values=["A", "AAAA", "CNAME"], state="readonly")
        query_combo.grid(row=2, column=1, padx=5, pady=5, sticky=tk.W)
        
        # DNS Server
        ttk.Label(main_frame, text="DNS Server:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.dns_server_var = tk.StringVar(value="8.8.8.8")
        dns_entry = ttk.Entry(main_frame, textvariable=self.dns_server_var, width=20)
        dns_entry.grid(row=3, column=1, padx=5, pady=5, sticky=tk.W)
        
        # Buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, columnspan=3, pady=10)
        
        ttk.Button(button_frame, text="Phân giải", 
                  command=self.resolve_domain).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Xóa kết quả", 
                  command=self.clear_results).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Hiển thị Cache", 
                  command=self.show_cache).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Xóa Cache", 
                  command=self.clear_cache).pack(side=tk.LEFT, padx=5)
        
        # Results area
        ttk.Label(main_frame, text="Kết quả:", font=('Arial', 12, 'bold')).grid(
            row=5, column=0, sticky=tk.W, pady=(20, 5))
        
        self.results_text = scrolledtext.ScrolledText(main_frame, width=80, height=20)
        self.results_text.grid(row=6, column=0, columnspan=3, pady=5, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)
        main_frame.grid_rowconfigure(6, weight=1)
        main_frame.grid_columnconfigure(1, weight=1)
        
        # Bind Enter key
        self.domain_entry.bind('<Return>', lambda e: self.resolve_domain())
    
    def resolve_domain(self):
        """Phân giải tên miền"""
        domain = self.domain_var.get().strip()
        if not domain:
            messagebox.showerror("Lỗi", "Vui lòng nhập tên miền!")
            return
        
        # Update DNS server
        self.client.dns_server = self.dns_server_var.get().strip() or "8.8.8.8"
        
        # Get query type
        query_type_map = {
            "A": DNSClient.TYPE_A,
            "AAAA": DNSClient.TYPE_AAAA,
            "CNAME": DNSClient.TYPE_CNAME
        }
        query_type = query_type_map[self.query_type_var.get()]
        
        def resolve_thread():
            try:
                self.results_text.insert(tk.END, f"Đang phân giải {domain}...\n")
                self.results_text.update()
                
                records = self.client.resolve(domain, query_type)
                
                if records:
                    self.results_text.insert(tk.END, f"\nKết quả cho {domain}:\n")
                    self.results_text.insert(tk.END, "="*50 + "\n")
                    
                    for record in records:
                        type_name = {
                            DNSClient.TYPE_A: "A (IPv4)",
                            DNSClient.TYPE_AAAA: "AAAA (IPv6)",
                            DNSClient.TYPE_CNAME: "CNAME"
                        }.get(record.record_type, f"TYPE_{record.record_type}")
                        
                        self.results_text.insert(tk.END, f"Tên: {record.name}\n")
                        self.results_text.insert(tk.END, f"Loại: {type_name}\n")
                        self.results_text.insert(tk.END, f"Dữ liệu: {record.data}\n")
                        self.results_text.insert(tk.END, f"TTL: {record.ttl} giây\n")
                        self.results_text.insert(tk.END, "-"*50 + "\n")
                else:
                    self.results_text.insert(tk.END, f"Không tìm thấy bản ghi nào cho {domain}\n")
                
                self.results_text.insert(tk.END, "\n")
                self.results_text.see(tk.END)
                
            except Exception as e:
                self.results_text.insert(tk.END, f"Lỗi: {e}\n\n")
                self.results_text.see(tk.END)
        
        # Run in separate thread to avoid blocking GUI
        threading.Thread(target=resolve_thread, daemon=True).start()
    
    def clear_results(self):
        """Xóa kết quả"""
        self.results_text.delete(1.0, tk.END)
    
    def show_cache(self):
        """Hiển thị cache"""
        if not self.client.cache:
            self.results_text.insert(tk.END, "Cache rỗng\n\n")
        else:
            self.results_text.insert(tk.END, f"DNS Cache ({len(self.client.cache)} bản ghi):\n")
            self.results_text.insert(tk.END, "-"*60 + "\n")
            for key, record in self.client.cache.items():
                expired = " (HẾT HẠN)" if record.is_expired() else ""
                self.results_text.insert(tk.END, f"{key}: {record.data}{expired}\n")
            self.results_text.insert(tk.END, "-"*60 + "\n\n")
        
        self.results_text.see(tk.END)
    
    def clear_cache(self):
        """Xóa cache"""
        self.client.cache.clear()
        self.results_text.insert(tk.END, "Đã xóa cache\n\n")
        self.results_text.see(tk.END)
    
    def run(self):
        """Chạy ứng dụng GUI"""
        self.root.mainloop()

def main():
    """Hàm main"""
    if len(sys.argv) > 1 and sys.argv[1] == '--cli':
        # Chạy chế độ CLI
        cli = DNSClientCLI()
        cli.run()
    elif GUI_AVAILABLE:
        # Chạy chế độ GUI
        gui = DNSClientGUI()
        gui.run()
    else:
        # Fallback to CLI nếu không có GUI
        print("GUI không khả dụng. Chuyển sang chế độ CLI...")
        cli = DNSClientCLI()
        cli.run()

if __name__ == "__main__":
    main()