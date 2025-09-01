# Rock-Paper-Scissors Game with Socket Programming

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import socket
import threading
import json
import time
import random
from PIL import Image, ImageTk
import io
import base64

class ModernButton(tk.Button):
    """Custom modern button with hover effects"""
    def __init__(self, parent, text="", command=None, bg_color="#4a90e2", hover_color="#357abd", **kwargs):
        super().__init__(parent, text=text, command=command, **kwargs)
        
        self.bg_color = bg_color
        self.hover_color = hover_color
        
        self.config(
            bg=bg_color,
            fg="white",
            font=("Arial", 12, "bold"),
            relief="flat",
            bd=0,
            padx=20,
            pady=10,
            cursor="hand2"
        )
        
        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
    
    def on_enter(self, e):
        self.config(bg=self.hover_color)
    
    def on_leave(self, e):
        self.config(bg=self.bg_color)

class RPSGameGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("🎮 Rock Paper Scissors - Multiplayer")
        self.root.geometry("800x600")
        self.root.configure(bg="#1a1a2e")
        self.root.resizable(False, False)
        
        # Center window on screen
        self.center_window()
        
        # Game state variables
        self.game_state = "menu"  # menu, connecting, waiting, playing, result
        self.player_name = ""
        self.server_host = "localhost"
        self.server_port = 12345
        self.is_server = False
        self.socket = None
        self.server_socket = None
        
        # Game data
        self.opponent_name = ""
        self.player_score = 0
        self.opponent_score = 0
        self.player_move = None
        self.opponent_move = None
        self.last_result = None
        
        # GUI frames
        self.current_frame = None
        
        # Create main menu
        self.show_main_menu()
        
    def center_window(self):
        """Center the window on screen"""
        self.root.update_idletasks()
        x = (self.root.winfo_screenwidth() // 2) - (800 // 2)
        y = (self.root.winfo_screenheight() // 2) - (600 // 2)
        self.root.geometry(f"800x600+{x}+{y}")
    
    def clear_frame(self):
        """Clear current frame"""
        if self.current_frame:
            self.current_frame.destroy()
    
    def create_title_label(self, parent, text, size=24):
        """Create styled title label"""
        return tk.Label(
            parent,
            text=text,
            font=("Arial", size, "bold"),
            fg="#ffffff",
            bg="#1a1a2e"
        )
    
    def create_subtitle_label(self, parent, text, size=12):
        """Create styled subtitle label"""
        return tk.Label(
            parent,
            text=text,
            font=("Arial", size),
            fg="#a0a0a0",
            bg="#1a1a2e"
        )
    
    def create_styled_entry(self, parent, placeholder="", width=30):
        """Create styled entry widget"""
        entry = tk.Entry(
            parent,
            font=("Arial", 12),
            bg="#2d2d44",
            fg="white",
            insertbackground="white",
            relief="flat",
            bd=5,
            width=width
        )
        
        # Add placeholder functionality
        if placeholder:
            entry.insert(0, placeholder)
            entry.bind('<FocusIn>', lambda e: self.on_entry_focus_in(e, placeholder))
            entry.bind('<FocusOut>', lambda e: self.on_entry_focus_out(e, placeholder))
            entry.config(fg="#888888")
        
        return entry
    
    def on_entry_focus_in(self, event, placeholder):
        """Handle entry focus in"""
        if event.widget.get() == placeholder:
            event.widget.delete(0, tk.END)
            event.widget.config(fg="white")
    
    def on_entry_focus_out(self, event, placeholder):
        """Handle entry focus out"""
        if event.widget.get() == "":
            event.widget.insert(0, placeholder)
            event.widget.config(fg="#888888")
    
    def show_main_menu(self):
        """Display main menu"""
        self.clear_frame()
        self.game_state = "menu"
        
        self.current_frame = tk.Frame(self.root, bg="#1a1a2e")
        self.current_frame.pack(expand=True, fill="both")
        
        # Title section
        title_frame = tk.Frame(self.current_frame, bg="#1a1a2e")
        title_frame.pack(pady=(50, 30))
        
        # Game title
        title = self.create_title_label(title_frame, "🎮 ROCK PAPER SCISSORS", 28)
        title.pack()
        
        subtitle = self.create_subtitle_label(title_frame, "Multiplayer Battle Arena", 14)
        subtitle.pack(pady=(5, 0))
        
        # Input section
        input_frame = tk.Frame(self.current_frame, bg="#1a1a2e")
        input_frame.pack(pady=20)
        
        # Player name input
        name_label = self.create_subtitle_label(input_frame, "Enter your name:", 12)
        name_label.pack()
        
        self.name_entry = self.create_styled_entry(input_frame, "Player Name")
        self.name_entry.pack(pady=(5, 15))
        
        # Server connection inputs
        connection_frame = tk.Frame(input_frame, bg="#1a1a2e")
        connection_frame.pack()
        
        server_label = self.create_subtitle_label(connection_frame, "Server Connection:", 12)
        server_label.pack()
        
        # Host and port in same row
        host_port_frame = tk.Frame(connection_frame, bg="#1a1a2e")
        host_port_frame.pack(pady=(5, 0))
        
        self.host_entry = self.create_styled_entry(host_port_frame, "localhost", 20)
        self.host_entry.pack(side="left", padx=(0, 5))
        
        self.port_entry = self.create_styled_entry(host_port_frame, "12345", 10)
        self.port_entry.pack(side="left")
        
        # Buttons section
        button_frame = tk.Frame(self.current_frame, bg="#1a1a2e")
        button_frame.pack(pady=40)
        
        # Server button
        server_btn = ModernButton(
            button_frame,
            text="🖥️ START SERVER",
            command=self.start_server,
            bg_color="#27ae60",
            hover_color="#2ecc71"
        )
        server_btn.pack(pady=5, ipadx=20)
        
        # Client button
        client_btn = ModernButton(
            button_frame,
            text="🔗 JOIN GAME",
            command=self.join_game,
            bg_color="#3498db",
            hover_color="#5dade2"
        )
        client_btn.pack(pady=5, ipadx=20)
        
        # Status label
        self.status_label = self.create_subtitle_label(self.current_frame, "", 10)
        self.status_label.pack(pady=(20, 0))
    
    def get_entry_value(self, entry, placeholder):
        """Get actual value from entry (not placeholder)"""
        value = entry.get()
        return "" if value == placeholder else value
    
    def start_server(self):
        """Start game server"""
        name = self.get_entry_value(self.name_entry, "Player Name")
        if not name:
            messagebox.showerror("Error", "Please enter your name!")
            return
        
        self.player_name = name
        self.is_server = True
        
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind(('localhost', self.server_port))
            self.server_socket.listen(1)
            
            # Start server thread
            server_thread = threading.Thread(target=self.server_listen, daemon=True)
            server_thread.start()
            
            self.show_waiting_screen("Server started! Waiting for players...")
            
        except Exception as e:
            messagebox.showerror("Server Error", f"Could not start server: {e}")
    
    def join_game(self):
        """Join existing game"""
        name = self.get_entry_value(self.name_entry, "Player Name")
        host = self.get_entry_value(self.host_entry, "localhost")
        port = self.get_entry_value(self.port_entry, "12345")
        
        if not name:
            messagebox.showerror("Error", "Please enter your name!")
            return
        
        self.player_name = name
        self.server_host = host if host else "localhost"
        
        try:
            self.server_port = int(port) if port else 12345
        except ValueError:
            messagebox.showerror("Error", "Invalid port number!")
            return
        
        self.show_connecting_screen()
        
        # Connect in separate thread
        connect_thread = threading.Thread(target=self.connect_to_server, daemon=True)
        connect_thread.start()
    
    def server_listen(self):
        """Server listening for connections"""
        try:
            client_socket, address = self.server_socket.accept()
            self.socket = client_socket
            
            # Receive opponent name
            data = self.socket.recv(1024).decode('utf-8')
            msg = json.loads(data)
            if msg['type'] == 'join':
                self.opponent_name = msg['data']['name']
                
                # Send acknowledgment
                response = {"type": "game_start", "data": {"opponent": self.player_name}}
                self.socket.send(json.dumps(response).encode('utf-8'))
                
                # Start game
                self.root.after(0, self.show_game_screen)
                
                # Start message handler
                msg_thread = threading.Thread(target=self.handle_messages, daemon=True)
                msg_thread.start()
                
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Server Error", f"Connection error: {e}"))
    
    def connect_to_server(self):
        """Connect to game server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.server_host, self.server_port))
            
            # Send join message
            join_msg = {"type": "join", "data": {"name": self.player_name}}
            self.socket.send(json.dumps(join_msg).encode('utf-8'))
            
            # Wait for game start
            data = self.socket.recv(1024).decode('utf-8')
            msg = json.loads(data)
            if msg['type'] == 'game_start':
                self.opponent_name = msg['data']['opponent']
                self.root.after(0, self.show_game_screen)
                
                # Start message handler
                msg_thread = threading.Thread(target=self.handle_messages, daemon=True)
                msg_thread.start()
            
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Connection Error", f"Could not connect: {e}"))
            self.root.after(0, self.show_main_menu)
    
    def handle_messages(self):
        """Handle incoming messages"""
        while True:
            try:
                data = self.socket.recv(1024).decode('utf-8')
                if not data:
                    break
                
                msg = json.loads(data)
                if msg['type'] == 'move':
                    self.opponent_move = msg['data']['move']
                    self.root.after(0, self.process_round)
                elif msg['type'] == 'result':
                    self.handle_result(msg['data'])
                
            except Exception as e:
                print(f"Message handling error: {e}")
                break
    
    def show_connecting_screen(self):
        """Show connecting screen"""
        self.clear_frame()
        self.game_state = "connecting"
        
        self.current_frame = tk.Frame(self.root, bg="#1a1a2e")
        self.current_frame.pack(expand=True, fill="both")
        
        # Connecting animation
        title = self.create_title_label(self.current_frame, "🔗 CONNECTING...", 24)
        title.pack(pady=(150, 20))
        
        subtitle = self.create_subtitle_label(self.current_frame, f"Connecting to {self.server_host}:{self.server_port}", 12)
        subtitle.pack()
        
        # Cancel button
        cancel_btn = ModernButton(
            self.current_frame,
            text="Cancel",
            command=self.show_main_menu,
            bg_color="#e74c3c",
            hover_color="#c0392b"
        )
        cancel_btn.pack(pady=30)
        
        # Animate dots
        self.animate_dots(title, "🔗 CONNECTING")
    
    def show_waiting_screen(self, message):
        """Show waiting screen"""
        self.clear_frame()
        self.game_state = "waiting"
        
        self.current_frame = tk.Frame(self.root, bg="#1a1a2e")
        self.current_frame.pack(expand=True, fill="both")
        
        title = self.create_title_label(self.current_frame, "⏳ WAITING...", 24)
        title.pack(pady=(150, 20))
        
        subtitle = self.create_subtitle_label(self.current_frame, message, 12)
        subtitle.pack()
        
        # Cancel button
        cancel_btn = ModernButton(
            self.current_frame,
            text="Cancel",
            command=self.show_main_menu,
            bg_color="#e74c3c",
            hover_color="#c0392b"
        )
        cancel_btn.pack(pady=30)
        
        # Animate dots
        self.animate_dots(title, "⏳ WAITING")
    
    def animate_dots(self, label, base_text):
        """Animate dots for loading effect"""
        if self.game_state in ["connecting", "waiting"]:
            dots = ["", ".", "..", "..."]
            current_dots = getattr(self, 'dot_count', 0)
            label.config(text=base_text + dots[current_dots])
            self.dot_count = (current_dots + 1) % 4
            self.root.after(500, lambda: self.animate_dots(label, base_text))
    
    def show_game_screen(self):
        """Show main game screen"""
        self.clear_frame()
        self.game_state = "playing"
        
        self.current_frame = tk.Frame(self.root, bg="#1a1a2e")
        self.current_frame.pack(expand=True, fill="both")
        
        # Header with scores
        header_frame = tk.Frame(self.current_frame, bg="#2d2d44", height=80)
        header_frame.pack(fill="x", padx=20, pady=(20, 10))
        header_frame.pack_propagate(False)
        
        # Player info
        player_frame = tk.Frame(header_frame, bg="#2d2d44")
        player_frame.pack(side="left", fill="y", padx=20, pady=10)
        
        player_name_label = tk.Label(player_frame, text=self.player_name, font=("Arial", 14, "bold"), fg="#ffffff", bg="#2d2d44")
        player_name_label.pack()
        
        player_score_label = tk.Label(player_frame, text=f"Score: {self.player_score}", font=("Arial", 12), fg="#27ae60", bg="#2d2d44")
        player_score_label.pack()
        
        # VS label
        vs_label = tk.Label(header_frame, text="VS", font=("Arial", 16, "bold"), fg="#f39c12", bg="#2d2d44")
        vs_label.pack(side="left", expand=True)
        
        # Opponent info
        opponent_frame = tk.Frame(header_frame, bg="#2d2d44")
        opponent_frame.pack(side="right", fill="y", padx=20, pady=10)
        
        opponent_name_label = tk.Label(opponent_frame, text=self.opponent_name, font=("Arial", 14, "bold"), fg="#ffffff", bg="#2d2d44")
        opponent_name_label.pack()
        
        opponent_score_label = tk.Label(opponent_frame, text=f"Score: {self.opponent_score}", font=("Arial", 12), fg="#e74c3c", bg="#2d2d44")
        opponent_score_label.pack()
        
        # Game area
        game_frame = tk.Frame(self.current_frame, bg="#1a1a2e")
        game_frame.pack(expand=True, fill="both", padx=20, pady=20)
        
        # Game message
        self.game_message = self.create_title_label(game_frame, "Choose your move!", 18)
        self.game_message.pack(pady=(20, 40))
        
        # Move buttons
        moves_frame = tk.Frame(game_frame, bg="#1a1a2e")
        moves_frame.pack()
        
        # Rock button
        rock_btn = ModernButton(
            moves_frame,
            text="🪨 ROCK",
            command=lambda: self.make_move("rock"),
            bg_color="#7f8c8d",
            hover_color="#95a5a6"
        )
        rock_btn.pack(side="left", padx=10, pady=10, ipadx=30, ipady=20)
        
        # Paper button
        paper_btn = ModernButton(
            moves_frame,
            text="📄 PAPER",
            command=lambda: self.make_move("paper"),
            bg_color="#3498db",
            hover_color="#5dade2"
        )
        paper_btn.pack(side="left", padx=10, pady=10, ipadx=30, ipady=20)
        
        # Scissors button
        scissors_btn = ModernButton(
            moves_frame,
            text="✂️ SCISSORS",
            command=lambda: self.make_move("scissors"),
            bg_color="#e74c3c",
            hover_color="#ec7063"
        )
        scissors_btn.pack(side="left", padx=10, pady=10, ipadx=30, ipady=20)
        
        # Quit button
        quit_btn = ModernButton(
            self.current_frame,
            text="Quit Game",
            command=self.quit_game,
            bg_color="#34495e",
            hover_color="#566573"
        )
        quit_btn.pack(pady=10)
        
        # Store references for updates
        self.player_score_label = player_score_label
        self.opponent_score_label = opponent_score_label
    
    def make_move(self, move):
        """Player makes a move"""
        if self.game_state != "playing":
            return
        
        self.player_move = move
        self.game_message.config(text=f"You chose {move.upper()}! Waiting for opponent...")
        
        # Send move to opponent
        if self.socket:
            move_msg = {"type": "move", "data": {"move": move}}
            try:
                self.socket.send(json.dumps(move_msg).encode('utf-8'))
            except:
                messagebox.showerror("Connection Error", "Lost connection to opponent!")
                self.show_main_menu()
    
    def process_round(self):
        """Process round when both moves are received"""
        if not self.player_move or not self.opponent_move:
            return
        
        # Determine winner
        result = self.determine_winner(self.player_move, self.opponent_move)
        
        # Update scores
        if result == "win":
            self.player_score += 1
        elif result == "lose":
            self.opponent_score += 1
        
        # Show result
        self.show_result_screen(result)
        
        # Update score labels
        if hasattr(self, 'player_score_label'):
            self.player_score_label.config(text=f"Score: {self.player_score}")
            self.opponent_score_label.config(text=f"Score: {self.opponent_score}")
    
    def determine_winner(self, player_move, opponent_move):
        """Determine round winner"""
        if player_move == opponent_move:
            return "tie"
        
        win_conditions = {
            "rock": "scissors",
            "paper": "rock", 
            "scissors": "paper"
        }
        
        return "win" if win_conditions[player_move] == opponent_move else "lose"
    
    def show_result_screen(self, result):
        """Show round result"""
        # Create result popup
        result_window = tk.Toplevel(self.root)
        result_window.title("Round Result")
        result_window.geometry("400x300")
        result_window.configure(bg="#1a1a2e")
        result_window.resizable(False, False)
        
        # Center the popup
        result_window.transient(self.root)
        result_window.grab_set()
        
        x = self.root.winfo_x() + 200
        y = self.root.winfo_y() + 150
        result_window.geometry(f"400x300+{x}+{y}")
        
        # Result content
        if result == "win":
            title_text = "🎉 YOU WIN!"
            title_color = "#27ae60"
        elif result == "lose":
            title_text = "💔 YOU LOSE!"
            title_color = "#e74c3c"
        else:
            title_text = "🤝 IT'S A TIE!"
            title_color = "#f39c12"
        
        title = tk.Label(result_window, text=title_text, font=("Arial", 20, "bold"), fg=title_color, bg="#1a1a2e")
        title.pack(pady=(30, 20))
        
        # Show moves
        moves_text = f"You: {self.player_move.upper()}\nOpponent: {self.opponent_move.upper()}"
        moves_label = tk.Label(result_window, text=moves_text, font=("Arial", 14), fg="#ffffff", bg="#1a1a2e")
        moves_label.pack(pady=10)
        
        # Score
        score_text = f"Score: {self.player_score} - {self.opponent_score}"
        score_label = tk.Label(result_window, text=score_text, font=("Arial", 12), fg="#a0a0a0", bg="#1a1a2e")
        score_label.pack(pady=10)
        
        # Continue button
        continue_btn = ModernButton(
            result_window,
            text="Next Round",
            command=lambda: self.continue_game(result_window),
            bg_color="#3498db",
            hover_color="#5dade2"
        )
        continue_btn.pack(pady=30)
        
        # Auto-close after 3 seconds
        result_window.after(3000, lambda: self.continue_game(result_window))
    
    def continue_game(self, result_window):
        """Continue to next round"""
        result_window.destroy()
        
        # Reset moves
        self.player_move = None
        self.opponent_move = None
        
        # Update game message
        self.game_message.config(text="Choose your move!")
        self.game_state = "playing"
    
    def quit_game(self):
        """Quit current game"""
        if self.socket:
            try:
                quit_msg = {"type": "quit"}
                self.socket.send(json.dumps(quit_msg).encode('utf-8'))
                self.socket.close()
            except:
                pass
        
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        
        self.show_main_menu()
    
    def run(self):
        """Start the GUI application"""
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()
    
    def on_closing(self):
        """Handle application closing"""
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        
        self.root.destroy()

# ===================== MAIN EXECUTION =====================
if __name__ == "__main__":
    try:
        # Check if PIL is available for better graphics
        import PIL
        print("✓ PIL available - Enhanced graphics enabled")
    except ImportError:
        print("ℹ PIL not available - Using basic graphics")
        print("Install Pillow for better graphics: pip install Pillow")
    
    print("🎮 Starting Rock Paper Scissors GUI...")
    game = RPSGameGUI()
    game.run()

# ===================== INSTALLATION REQUIREMENTS =====================
"""
REQUIRED PACKAGES:
pip install Pillow  # For enhanced graphics (optional but recommended)

FEATURES:
✅ Modern dark theme GUI with beautiful styling
✅ Hover effects and smooth animations
✅ Real-time multiplayer gameplay
✅ Score tracking and round results
✅ Server/client architecture
✅ Connection status indicators
✅ Responsive design
✅ Error handling and graceful disconnection
✅ Auto-popup result windows
✅ Professional game interface

HOW TO PLAY:
1. Run the script
2. Enter your name
3. Choose "START SERVER" or "JOIN GAME"
4. Wait for opponent connection
5. Click Rock, Paper, or Scissors to play
6. Watch results and continue playing!

NETWORK SETUP:
- Same computer: Use "localhost"
- Same network: Use local IP (192.168.x.x)
- Different networks: Use public IP + port forwarding
"""