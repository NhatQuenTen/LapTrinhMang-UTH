#!/usr/bin/env python3
"""
UDP Packet Capture Tool
This file provides UDP packet capture and analysis functionality.
"""

import socket
import threading
import time
import struct
import sys
import argparse
from datetime import datetime

try:
    import scapy.all as scapy
    SCAPY_AVAILABLE = True
except ImportError:
    SCAPY_AVAILABLE = False
    print("Warning: Scapy not available. Install with: pip install scapy")
    print("Falling back to basic capture mode (requires admin privileges).")


class UDPPacketCapture:
    """UDP Packet Capture and Analysis"""
    
    def __init__(self, interface=None, port_filter=None, host_filter=None):
        self.interface = interface
        self.port_filter = port_filter
        self.host_filter = host_filter
        self.running = False
        self.packet_count = 0
        self.start_time = None
        self.captured_packets = []
        
    def start_capture(self):
        """Start capturing UDP packets"""
        self.start_time = datetime.now()
        print("=" * 70)
        print("           UDP Packet Capture Tool")
        print("=" * 70)
        print(f"Start time: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        if self.interface:
            print(f"Interface: {self.interface}")
        if self.port_filter:
            print(f"Port filter: {self.port_filter}")
        if self.host_filter:
            print(f"Host filter: {self.host_filter}")
            
        print("-" * 70)
        
        if not SCAPY_AVAILABLE:
            print("Using basic capture mode...")
            self.basic_capture()
            return
            
        print("Using advanced capture mode (Scapy)...")
        self.running = True
        
        # Create filter string
        filter_str = "udp"
        if self.port_filter:
            filter_str += f" and port {self.port_filter}"
        if self.host_filter:
            filter_str += f" and host {self.host_filter}"
            
        print(f"Filter: {filter_str}")
        print("Press Ctrl+C to stop capture")
        print("-" * 70)
            
        try:
            scapy.sniff(
                iface=self.interface,
                filter=filter_str,
                prn=self.process_packet,
                stop_filter=lambda x: not self.running
            )
        except Exception as e:
            print(f"Capture error: {e}")
    
    def process_packet(self, packet):
        """Process captured UDP packet using Scapy"""
        if not packet.haslayer(scapy.UDP):
            return
            
        self.packet_count += 1
        
        # Extract packet information
        src_ip = packet[scapy.IP].src
        dst_ip = packet[scapy.IP].dst
        src_port = packet[scapy.UDP].sport
        dst_port = packet[scapy.UDP].dport
        payload_len = len(packet[scapy.UDP].payload)
        
        timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
        
        # Create packet info dictionary
        packet_info = {
            'timestamp': timestamp,
            'src_ip': src_ip,
            'dst_ip': dst_ip,
            'src_port': src_port,
            'dst_port': dst_port,
            'payload_len': payload_len,
            'payload': None
        }
        
        # Display packet information
        print(f"[{self.packet_count:04d}] {timestamp} "
              f"{src_ip}:{src_port} -> {dst_ip}:{dst_port} "
              f"UDP [{payload_len} bytes]")
        
        # Try to decode payload as text
        try:
            payload = bytes(packet[scapy.UDP].payload)
            if payload:
                decoded = payload.decode('utf-8', errors='replace')
                if decoded.isprintable() and len(decoded.strip()) > 0:
                    display_payload = decoded[:80] + ('...' if len(decoded) > 80 else '')
                    print(f"      Data: {display_payload}")
                    packet_info['payload'] = decoded
                else:
                    print(f"      Data: <{payload_len} bytes of binary data>")
        except Exception:
            print(f"      Data: <Unable to decode payload>")
        
        # Store packet for analysis
        self.captured_packets.append(packet_info)
        print()
    
    def basic_capture(self):
        """Basic UDP packet capture without Scapy"""
        print("Note: Basic capture requires administrator/root privileges")
        print("Press Ctrl+C to stop capture")
        print("-" * 70)
        
        try:
            # Create raw socket (requires root/admin privileges)
            raw_socket = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_UDP)
            self.running = True
            
            while self.running:
                try:
                    packet, addr = raw_socket.recvfrom(65535)
                    self.process_raw_packet(packet)
                except Exception as e:
                    if self.running:
                        print(f"Raw capture error: {e}")
                    break
                    
        except PermissionError:
            print("ERROR: Permission denied!")
            print("Raw sockets require administrator/root privileges.")
            print("Try running with:")
            print("  Windows: Run as Administrator")
            print("  Linux/Mac: sudo python udp_packet_capture.py")
        except Exception as e:
            print(f"Basic capture error: {e}")
    
    def process_raw_packet(self, packet):
        """Process raw UDP packet"""
        try:
            # Basic IP header parsing (20 bytes)
            if len(packet) < 28:  # IP header (20) + UDP header (8)
                return
                
            ip_header = packet[:20]
            iph = struct.unpack('!BBHHHBBH4s4s', ip_header)
            
            protocol = iph[6]
            if protocol != 17:  # UDP protocol number
                return
                
            src_ip = socket.inet_ntoa(iph[8])
            dst_ip = socket.inet_ntoa(iph[9])
            
            # Get IP header length
            ihl = (iph[0] & 0xF) * 4
            
            # UDP header starts after IP header
            udp_header = packet[ihl:ihl+8]
            if len(udp_header) < 8:
                return
                
            udph = struct.unpack('!HHHH', udp_header)
            
            src_port = udph[0]
            dst_port = udph[1]
            length = udph[2]
            
            # Apply filters
            if self.port_filter and (src_port != self.port_filter and dst_port != self.port_filter):
                return
            if self.host_filter and (src_ip != self.host_filter and dst_ip != self.host_filter):
                return
            
            self.packet_count += 1
            timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
            
            print(f"[{self.packet_count:04d}] {timestamp} "
                  f"{src_ip}:{src_port} -> {dst_ip}:{dst_port} "
                  f"UDP [{length} bytes]")
            
            # Try to extract payload
            if len(packet) > ihl + 8:
                payload = packet[ihl+8:ihl+length]
                if payload:
                    try:
                        decoded = payload.decode('utf-8', errors='replace')
                        if decoded.isprintable() and len(decoded.strip()) > 0:
                            display_payload = decoded[:80] + ('...' if len(decoded) > 80 else '')
                            print(f"      Data: {display_payload}")
                    except:
                        print(f"      Data: <{len(payload)} bytes>")
            
            print()
            
        except Exception as e:
            # Silently ignore malformed packets
            pass
    
    def stop_capture(self):
        """Stop packet capture"""
        self.running = False
        end_time = datetime.now()
        duration = end_time - self.start_time if self.start_time else None
        
        print("=" * 70)
        print("           Capture Summary")
        print("=" * 70)
        print(f"Total packets captured: {self.packet_count}")
        if duration:
            print(f"Capture duration: {duration}")
            if duration.total_seconds() > 0:
                rate = self.packet_count / duration.total_seconds()
                print(f"Average rate: {rate:.2f} packets/second")
        print(f"End time: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 70)
    
    def save_capture(self, filename):
        """Save captured packets to file"""
        try:
            with open(filename, 'w') as f:
                f.write("UDP Packet Capture Log\n")
                f.write(f"Captured on: {self.start_time}\n")
                f.write(f"Total packets: {self.packet_count}\n")
                f.write("-" * 80 + "\n\n")
                
                for i, packet in enumerate(self.captured_packets, 1):
                    f.write(f"[{i:04d}] {packet['timestamp']} ")
                    f.write(f"{packet['src_ip']}:{packet['src_port']} -> ")
                    f.write(f"{packet['dst_ip']}:{packet['dst_port']} ")
                    f.write(f"UDP [{packet['payload_len']} bytes]\n")
                    
                    if packet['payload']:
                        f.write(f"      Data: {packet['payload']}\n")
                    f.write("\n")
                    
            print(f"Capture saved to: {filename}")
        except Exception as e:
            print(f"Error saving capture: {e}")


def main():
    """Main function with command line argument parsing"""
    parser = argparse.ArgumentParser(description='UDP Packet Capture Tool')
    parser.add_argument('--interface', '-i', help='Network interface to capture on')
    parser.add_argument('--port', '-p', type=int, help='Filter by specific port')
    parser.add_argument('--host', help='Filter by specific host/IP address')
    parser.add_argument('--save', '-s', help='Save capture to file')
    parser.add_argument('--quiet', '-q', action='store_true', help='Quiet mode (less output)')
    
    args = parser.parse_args()
    
    # Create capture instance
    capture = UDPPacketCapture(args.interface, args.port, args.host)
    
    try:
        # Start capture
        capture.start_capture()
        
    except KeyboardInterrupt:
        print("\nStopping capture...")
        capture.stop_capture()
        
        # Save if requested
        if args.save:
            capture.save_capture(args.save)
            
    except Exception as e:
        print(f"Error: {e}")


def interactive_menu():
    """Interactive menu for packet capture"""
    print("=" * 70)
    print("           UDP Packet Capture Tool")
    print("=" * 70)
    print("1. Capture all UDP traffic")
    print("2. Capture specific port")
    print("3. Capture specific host")
    print("4. Advanced capture with filters")
    print("5. Exit")
    print("-" * 70)
    
    while True:
        try:
            choice = input("Select option (1-5): ").strip()
            
            if choice == '1':
                capture = UDPPacketCapture()
                print("\nStarting capture of all UDP traffic...")
                break
                
            elif choice == '2':
                port = int(input("Enter port number: "))
                capture = UDPPacketCapture(port_filter=port)
                print(f"\nStarting capture for port {port}...")
                break
                
            elif choice == '3':
                host = input("Enter host/IP address: ")
                capture = UDPPacketCapture(host_filter=host)
                print(f"\nStarting capture for host {host}...")
                break
                
            elif choice == '4':
                interface = input("Network interface (or press Enter for default): ").strip() or None
                port_input = input("Port filter (or press Enter for none): ").strip()
                port = int(port_input) if port_input else None
                host = input("Host filter (or press Enter for none): ").strip() or None
                
                capture = UDPPacketCapture(interface, port, host)
                print("\nStarting advanced capture...")
                break
                
            elif choice == '5':
                print("Goodbye!")
                return
                
            else:
                print("Invalid choice. Please select 1-5.")
                continue
                
        except ValueError:
            print("Invalid input. Please enter a valid number.")
        except KeyboardInterrupt:
            print("\nGoodbye!")
            return
    
    # Start the capture
    try:
        capture.start_capture()
    except KeyboardInterrupt:
        print("\nStopping capture...")
        capture.stop_capture()
        
        # Ask if user wants to save
        save_choice = input("Save capture to file? (y/n): ").strip().lower()
        if save_choice == 'y':
            filename = input("Enter filename (default: udp_capture.txt): ").strip()
            filename = filename or "udp_capture.txt"
            capture.save_capture(filename)


if __name__ == "__main__":
    # If no command line arguments, show interactive menu
    if len(sys.argv) == 1:
        interactive_menu()
    else:
        main()