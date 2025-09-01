import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog, scrolledtext
import socket
import threading
import json
from datetime import datetime
import time

class ChatClient:
    def __init__(self):
        self.socket = None
        self.connected = False
        self.username = None
        self.user_data = None
        self.current_chat = None
        self.current_chat_type = 'private'
        self.typing_timer = None
        self.pending_requests = {}  # {type: [callback, ...]}
        self.push_message_types = {
            'new_message',
            'group_message',
            'user_status_update',
            'typing_indicator',
            'friend_request_accepted'
        }
        self.push_message_types.update({'group_added', 'message_read'})
        self.last_sent_private_timestamp = {}  # peer_username -> timestamp string

        # Create main window
        self.root = tk.Tk()
        self.root.title("Student Chat - Connect")
        self.root.geometry("340x220")
        self.root.configure(bg='#2c3e50')
        
        # Style configuration
        self.setup_styles()
        
        # Show username entry screen
        self.show_username_screen()
        
    def setup_styles(self):
        """Setup custom styles for the application"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure styles
        style.configure('Title.TLabel', font=('Arial', 16, 'bold'), foreground='white', background='#2c3e50')
        style.configure('Custom.TButton', font=('Arial', 10))
        style.configure('Chat.TFrame', background='#34495e')
        
    def show_username_screen(self):
        """Single-step entry: only username needed."""
        self.clear_window()
        frame = tk.Frame(self.root, bg='#2c3e50')
        frame.pack(expand=True, fill='both', padx=25, pady=25)

        tk.Label(frame, text="💬 Student Chat", font=('Arial', 20, 'bold'),
                 fg='white', bg='#2c3e50').pack(pady=(0, 15))

        tk.Label(frame, text="Enter a username:", fg='white', bg='#2c3e50').pack(anchor='w')
        self.simple_username_entry = tk.Entry(frame, font=('Arial', 12))
        self.simple_username_entry.pack(fill='x', pady=8)
        self.simple_username_entry.focus()

        connect_btn = tk.Button(frame, text="Enter Chat",
                                command=self.enter_chat,
                                bg='#3498db', fg='white', font=('Arial', 11, 'bold'))
        connect_btn.pack(pady=10, fill='x')

        self.root.bind('<Return>', lambda e: self.enter_chat())

        tk.Label(frame, text="Server: localhost:12345",
                 fg='#bdc3c7', bg='#2c3e50', font=('Arial', 9)).pack(pady=(15, 0))

    def enter_chat(self):
        username = self.simple_username_entry.get().strip()
        if not username:
            messagebox.showerror("Error", "Username required")
            return
        if not self.connect_to_server():
            return
        # Handshake (allow send before self.connected is True)
        handshake = {'type': 'connect', 'username': username}
        if not self.send_message(handshake, require_connected=False):
            messagebox.showerror("Error", "Failed to send connect request")
            return
        try:
            # Read exactly one newline-delimited JSON message (handshake response)
            resp_raw = self._recv_line()
            resp = json.loads(resp_raw)
            if resp.get('type') == 'connect' and resp.get('status') == 'success':
                self.connected = True
                self.username = username
                self.user_data = resp.get('user_data', {
                    'username': username,
                    'nickname': username,
                    'avatar': '👤',
                    'status': 'online'
                })
                # Start listener AFTER handshake
                listen_thread = threading.Thread(target=self.listen_for_messages, daemon=True)
                listen_thread.start()
                self.show_main_chat()
            else:
                messagebox.showerror("Error", resp.get('message', 'Connect failed'))
        except Exception as e:
            messagebox.showerror("Error", f"Handshake failed: {e}")

    def _recv_line(self):
        """Blocking read until a newline (used only during handshake on main thread)."""
        buffer = ''
        while True:
            chunk = self.socket.recv(4096).decode('utf-8')
            if not chunk:
                raise ConnectionError("Connection closed during handshake")
            buffer += chunk
            if '\n' in buffer:
                line, _rest = buffer.split('\n', 1)
                return line.strip()

    def connect_to_server(self):
        """Open socket only (handshake after)."""
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect(('localhost', 12345))
            return True
        except Exception as e:
            messagebox.showerror("Connection Error", f"Could not connect: {e}")
            return False
    
    def listen_for_messages(self):
        """Single socket reader thread with newline-delimited framing."""
        buffer = ''
        while self.connected:
            try:
                data = self.socket.recv(4096).decode('utf-8')
                if not data:
                    break
                buffer += data
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        message = json.loads(line)
                    except:
                        continue
                    msg_type = message.get('type')
                    if msg_type in self.push_message_types:
                        self.handle_server_message(message)
                    else:
                        callbacks = self.pending_requests.get(msg_type)
                        if callbacks:
                            cb = callbacks.pop(0)
                            if not callbacks:
                                self.pending_requests.pop(msg_type, None)
                            self.root.after(0, lambda m=message, c=cb: c(m))
            except:
                break
    
    def handle_server_message(self, message):
        """Handle messages received from server"""
        msg_type = message.get('type')
        
        if msg_type == 'new_message':
            self.handle_new_private_message(message.get('message'))
        elif msg_type == 'group_message':
            self.handle_new_group_message(message)
        elif msg_type == 'user_status_update':
            self.handle_user_status_update(message)
        elif msg_type == 'typing_indicator':
            self.handle_typing_indicator(message)
        elif msg_type == 'friend_request_accepted':
            self.handle_friend_request_accepted(message)
        elif msg_type == 'group_added':
            self.handle_group_added(message)
        elif msg_type == 'message_read':
            self.handle_message_read(message)

    def handle_group_added(self, message):
        """You were added to a group."""
        grp = message.get('group', {})
        self.root.after(0, lambda: messagebox.showinfo("Added to Group",
                                                       f"You were added to group: {grp.get('name','Group')}"))
        self.root.after(0, self.refresh_groups_list)

    def handle_message_read(self, message):
        """Update seen indicator when peer reads your private messages."""
        reader = message.get('reader')
        last_ts = message.get('last_read_timestamp')
        # Only relevant if you have a private chat with reader and you sent something
        if self.current_chat_type == 'private' and self.current_chat == reader:
            sent_ts = self.last_sent_private_timestamp.get(reader)
            if sent_ts and last_ts and last_ts >= sent_ts:
                self.seen_label.config(text="Seen")
        # Else store info for later
        elif reader:
            # Could store a flag if needed
            pass

    def send_message(self, message, require_connected=True):
        """Send JSON message (newline-delimited)."""
        if not self.socket:
            return False
        if require_connected and not self.connected:
            return False
        try:
            payload = json.dumps(message) + '\n'
            self.socket.send(payload.encode('utf-8'))
            return True
        except:
            self.connected = False
            return False
    
    def send_request(self, message, callback):
        """Register callback then send (non-blocking)."""
        msg_type = message.get('type')
        if not msg_type:
            return
        self.pending_requests.setdefault(msg_type, []).append(callback)
        self.send_message(message)

    def show_main_chat(self):
        """Display the main chat interface"""
        self.clear_window()
        self.root.title(f"Student Chat - {self.user_data['nickname']}")
        self.root.geometry("800x600")
        
        # Create main layout
        self.create_main_layout()
        
        # Load initial data
        self.refresh_friends_list()
        self.refresh_groups_list()
    
    def create_main_layout(self):
        """Create the main chat interface layout"""
        # Main container
        main_container = tk.Frame(self.root, bg='#2c3e50')
        main_container.pack(fill='both', expand=True)
        
        # Top bar
        self.create_top_bar(main_container)
        
        # Main content area
        content_frame = tk.Frame(main_container, bg='#2c3e50')
        content_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Left sidebar (friends and groups)
        self.create_sidebar(content_frame)
        
        # Chat area
        self.create_chat_area(content_frame)
    
    def create_top_bar(self, parent):
        """Create the top navigation bar"""
        top_bar = tk.Frame(parent, bg='#34495e', height=60)
        top_bar.pack(fill='x', padx=5, pady=5)
        top_bar.pack_propagate(False)
        
        # User info
        user_frame = tk.Frame(top_bar, bg='#34495e')
        user_frame.pack(side='left', fill='y', padx=10)
        
        user_label = tk.Label(user_frame, 
                             text=f"{self.user_data['avatar']} {self.user_data['nickname']}", 
                             font=('Arial', 12, 'bold'), fg='white', bg='#34495e')
        user_label.pack(anchor='w', pady=5)
        
        status_label = tk.Label(user_frame, text="● Online", 
                               font=('Arial', 9), fg='#2ecc71', bg='#34495e')
        status_label.pack(anchor='w')
        
        # Buttons frame
        buttons_frame = tk.Frame(top_bar, bg='#34495e')
        buttons_frame.pack(side='right', fill='y', padx=10)
        
        # Profile button
        profile_btn = tk.Button(buttons_frame, text="Profile", 
                               command=self.show_profile_dialog, 
                               bg='#3498db', fg='white', font=('Arial', 9))
        profile_btn.pack(side='right', padx=2, pady=15)
        
        # Add friend button
        add_friend_btn = tk.Button(buttons_frame, text="Add Friend", 
                                  command=self.show_add_friend_dialog,
                                  bg='#27ae60', fg='white', font=('Arial', 9))
        add_friend_btn.pack(side='right', padx=2, pady=15)
        
        # Create group button
        create_group_btn = tk.Button(buttons_frame, text="Create Group",
                                     command=self.show_create_group_dialog,
                                     bg='#e67e22', fg='white', font=('Arial', 9))
        create_group_btn.pack(side='right', padx=2, pady=15)
        join_group_btn = tk.Button(buttons_frame, text="Join Group",
                                   command=self.show_join_group_dialog,
                                   bg='#8e44ad', fg='white', font=('Arial', 9))
        join_group_btn.pack(side='right', padx=2, pady=15)
        
        # Exit button
        exit_btn = tk.Button(buttons_frame, text="Exit", 
                              command=self.on_closing,
                              bg='#e74c3c', fg='white', font=('Arial', 9))
        exit_btn.pack(side='right', padx=2, pady=15)
    
    def create_sidebar(self, parent):
        """Create the sidebar with friends and groups"""
        sidebar = tk.Frame(parent, bg='#34495e', width=250)
        sidebar.pack(side='left', fill='y', padx=(0, 5))
        sidebar.pack_propagate(False)
        
        # Notebook for tabs
        self.sidebar_notebook = ttk.Notebook(sidebar)
        self.sidebar_notebook.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Friends tab
        friends_frame = tk.Frame(self.sidebar_notebook, bg='#34495e')
        self.sidebar_notebook.add(friends_frame, text='Friends')
        
        # Friends list
        self.friends_listbox = tk.Listbox(friends_frame, bg='#2c3e50', fg='white',
                                         selectbackground='#3498db', font=('Arial', 10))
        self.friends_listbox.pack(fill='both', expand=True, padx=5, pady=5)
        self.friends_listbox.bind('<Double-Button-1>', self.on_friend_select)
        
        # Add context menu for removing friend
        self.friend_menu = tk.Menu(self.friends_listbox, tearoff=0)
        self.friend_menu.add_command(label="Remove Friend", command=self.remove_selected_friend)
        self.friends_listbox.bind("<Button-3>", self._show_friend_menu)
        
        # Groups tab
        groups_frame = tk.Frame(self.sidebar_notebook, bg='#34495e')
        self.sidebar_notebook.add(groups_frame, text='Groups')
        
        # Groups list
        self.groups_listbox = tk.Listbox(groups_frame, bg='#2c3e50', fg='white',
                                        selectbackground='#3498db', font=('Arial', 10))
        self.groups_listbox.pack(fill='both', expand=True, padx=5, pady=5)
        self.groups_listbox.bind('<Double-Button-1>', self.on_group_select)
    
    def _show_friend_menu(self, event):
        try:
            index = self.friends_listbox.nearest(event.y)
            self.friends_listbox.selection_clear(0, tk.END)
            self.friends_listbox.selection_set(index)
            self.friend_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.friend_menu.grab_release()

    def remove_selected_friend(self):
        selection = self.friends_listbox.curselection()
        if not selection:
            return
        display = self.friends_listbox.get(selection[0])
        friend = self.friends_data.get(display)
        if not friend:
            return
        if messagebox.askyesno("Confirm", f"Remove {friend['nickname']} from friends?"):
            msg = {'type': 'remove_friend', 'friend_username': friend['username']}
            def _on_resp(resp):
                if resp.get('status') == 'success':
                    self.refresh_friends_list()
                else:
                    messagebox.showerror("Error", resp.get('message', 'Remove failed'))
            self.send_request(msg, _on_resp)

    def create_chat_area(self, parent):
        """Create the main chat area"""
        chat_container = tk.Frame(parent, bg='#34495e')
        chat_container.pack(side='right', fill='both', expand=True)
        
        # Chat header
        self.chat_header = tk.Frame(chat_container, bg='#2c3e50', height=50)
        self.chat_header.pack(fill='x', padx=5, pady=(5, 0))
        self.chat_header.pack_propagate(False)
        
        self.chat_title_label = tk.Label(self.chat_header, text="Select a friend or group to start chatting",
                                        font=('Arial', 12, 'bold'), fg='white', bg='#2c3e50')
        self.chat_title_label.pack(pady=15)
        
        # Chat messages area
        self.chat_frame = tk.Frame(chat_container, bg='#ecf0f1')
        self.chat_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Messages display
        self.messages_text = scrolledtext.ScrolledText(self.chat_frame, 
                                                      bg='#ffffff', fg='#2c3e50',
                                                      font=('Arial', 10), 
                                                      state='disabled',
                                                      wrap='word')
        self.messages_text.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Typing indicator
        self.typing_label = tk.Label(self.chat_frame, text="",
                                     font=('Arial', 9, 'italic'),
                                     fg='#7f8c8d', bg='#ffffff')
        self.typing_label.pack(anchor='w', padx=10)
        # Seen label (for private chats)
        self.seen_label = tk.Label(self.chat_frame, text="",
                                   font=('Arial', 9, 'italic'),
                                   fg='#95a5a6', bg='#ffffff')
        self.seen_label.pack(anchor='e', padx=10)
        
        # Message input area
        input_frame = tk.Frame(chat_container, bg='#34495e')
        input_frame.pack(fill='x', padx=5, pady=(0, 5))
        
        self.message_entry = tk.Text(input_frame, height=3, font=('Arial', 10),
                                    wrap='word')
        self.message_entry.pack(side='left', fill='both', expand=True, padx=(5, 0), pady=5)
        self.message_entry.bind('<KeyPress>', self.on_typing)
        self.message_entry.bind('<Return>', self.send_chat_message)
        
        send_btn = tk.Button(input_frame, text="Send", 
                           command=self.send_chat_message,
                           bg='#3498db', fg='white', font=('Arial', 10, 'bold'),
                           width=8)
        send_btn.pack(side='right', padx=5, pady=5)
        
        # Initially disable chat input
        self.message_entry.config(state='disabled')
    
    def refresh_friends_list(self):
        """Async refresh friends list (no blocking recv)."""
        def _on_resp(response):
            if response.get('status') == 'success':
                self.friends_listbox.delete(0, tk.END)
                self.friends_data = {}
                for friend in response.get('friends', []):
                    status_indicator = "●" if friend['status'] == 'online' else "○"
                    display_text = f"{status_indicator} {friend['avatar']} {friend['nickname']}"
                    self.friends_listbox.insert(tk.END, display_text)
                    self.friends_data[display_text] = friend
        get_friends_msg = {'type': 'get_friends'}
        self.send_request(get_friends_msg, _on_resp)

    def refresh_groups_list(self):
        """Async refresh groups list."""
        def _on_resp(response):
            if response.get('status') == 'success':
                self.groups_listbox.delete(0, tk.END)
                self.groups_data = {}
                for group in response.get('groups', []):
                    display_text = f"👥 {group['name']} ({group['member_count']})"
                    self.groups_listbox.insert(tk.END, display_text)
                    self.groups_data[display_text] = group
        get_groups_msg = {'type': 'get_groups'}
        self.send_request(get_groups_msg, _on_resp)

    def on_friend_select(self, event):
        """Handle friend selection"""
        selection = self.friends_listbox.curselection()
        if selection:
            friend_display = self.friends_listbox.get(selection[0])
            friend_data = self.friends_data.get(friend_display)
            if friend_data:
                self.start_private_chat(friend_data)
    
    def on_group_select(self, event):
        """Handle group selection"""
        selection = self.groups_listbox.curselection()
        if selection:
            group_display = self.groups_listbox.get(selection[0])
            group_data = self.groups_data.get(group_display)
            if group_data:
                self.start_group_chat(group_data)
    
    def start_private_chat(self, friend_data):
        """Start a private chat with a friend"""
        self.current_chat = friend_data['username']
        self.current_chat_type = 'private'
        
        # Update chat header
        status_indicator = "●" if friend_data['status'] == 'online' else "○"
        self.chat_title_label.config(text=f"{status_indicator} {friend_data['avatar']} {friend_data['nickname']}")
        
        # Enable message input
        self.message_entry.config(state='normal')
        self.message_entry.focus()
        
        # Load chat history
        self.load_chat_history()
    
    def start_group_chat(self, group_data):
        """Start a group chat"""
        # Rebuild header to include Add Member button
        self.current_chat = group_data['id']
        self.current_chat_type = 'group'
        for w in self.chat_header.winfo_children():
            w.destroy()
        tk.Label(self.chat_header,
                 text=f"👥 {group_data['name']} ({group_data['member_count']} members)",
                 font=('Arial', 12, 'bold'), fg='white', bg='#2c3e50').pack(side='left', padx=10)
        tk.Button(self.chat_header, text="Add Member",
                  command=self.add_member_to_current_group,
                  bg='#16a085', fg='white', font=('Arial', 9)).pack(side='right', padx=5, pady=8)
        tk.Button(self.chat_header, text="Leave",
                  command=self.leave_current_group,
                  bg='#c0392b', fg='white', font=('Arial', 9)).pack(side='right', padx=5, pady=8)
        # Enable input + load history
        self.message_entry.config(state='normal')
        self.message_entry.focus()
        self.load_chat_history()
    
    def leave_current_group(self):
        if self.current_chat_type != 'group' or not self.current_chat:
            return
        if not messagebox.askyesno("Leave Group", "Are you sure you want to leave this group?"):
            return
        req = {'type': 'leave_group', 'group_id': self.current_chat}
        def _on_resp(resp):
            if resp.get('status') == 'success':
                self.current_chat = None
                self.message_entry.config(state='disabled')
                self.chat_title_label.config(text="Select a friend or group to start chatting")
                self.refresh_groups_list()
            else:
                messagebox.showerror("Error", resp.get('message', 'Leave failed'))
        self.send_request(req, _on_resp)

    def load_chat_history(self):
        """Async load chat history."""
        if not self.current_chat:
            return
        def _on_resp(response):
            if response.get('status') == 'success':
                self.messages_text.config(state='normal')
                self.messages_text.delete(1.0, tk.END)
                for msg in response.get('messages', []):
                    self.display_message(msg, response.get('is_group', False))
                self.messages_text.config(state='disabled')
                self.messages_text.see(tk.END)
        history_msg = {
            'type': 'get_chat_history',
            'chat_with': self.current_chat,
            'is_group': self.current_chat_type == 'group'
        }
        self.send_request(history_msg, _on_resp)
    
    def send_chat_message(self, event=None):
        """Send message without blocking for ack."""
        if event and event.keysym == 'Return' and event.state & 0x1:
            return
        elif event and event.keysym == 'Return':
            event.widget.mark_set('insert', 'end-1c')
        content = self.message_entry.get(1.0, 'end-1c').strip()
        if not content or not self.current_chat:
            return 'break'
        self.message_entry.delete(1.0, tk.END)
        if self.current_chat_type == 'private':
            send_msg = {'type': 'private_message', 'to_user': self.current_chat, 'content': content}
        else:
            send_msg = {'type': 'group_message', 'group_id': self.current_chat, 'content': content}
        msg_obj = {
            'from_user': self.username,
            'content': content,
            'timestamp': datetime.now().isoformat()
        }
        if self.current_chat_type == 'private':
            self.last_sent_private_timestamp[self.current_chat] = msg_obj['timestamp']
            self.seen_label.config(text="")  # reset until receipt
        # Optimistic display
        self.display_message(msg_obj, self.current_chat_type == 'group', is_own=True)
        self.send_message(send_msg)  # fire-and-forget
        return 'break'

    def display_message(self, message, is_group=False, is_own=False):
        """Display a message in the chat area"""
        self.messages_text.config(state='normal')
        
        # Format timestamp
        try:
            timestamp = datetime.fromisoformat(message['timestamp'])
            time_str = timestamp.strftime('%H:%M')
        except:
            time_str = datetime.now().strftime('%H:%M')
        
        # Format message
        sender = message['from_user']
        if is_own:
            sender = "You"
        
        if is_group:
            msg_text = f"[{time_str}] {sender}: {message['content']}\n"
        else:
            msg_text = f"[{time_str}] {sender}: {message['content']}\n"
        
        # Insert message with appropriate color
        if is_own:
            self.messages_text.insert(tk.END, msg_text, 'own')
        else:
            self.messages_text.insert(tk.END, msg_text, 'other')
        
        # Configure text tags for styling
        self.messages_text.tag_config('own', foreground='#2980b9')
        self.messages_text.tag_config('other', foreground='#27ae60')
        
        self.messages_text.config(state='disabled')
        self.messages_text.see(tk.END)
    
    def on_typing(self, event):
        """Handle typing indicator"""
        if not self.current_chat:
            return
        
        # Cancel previous timer
        if self.typing_timer:
            self.typing_timer.cancel()
        
        # Send typing indicator
        typing_msg = {
            'type': 'typing',
            'typing_to': self.current_chat,
            'is_typing': True
        }
        self.send_message(typing_msg)
        
        # Set timer to stop typing indicator
        def stop_typing():
            stop_typing_msg = {
                'type': 'typing',
                'typing_to': self.current_chat,
                'is_typing': False
            }
            self.send_message(stop_typing_msg)
        
        self.typing_timer = threading.Timer(2.0, stop_typing)
        self.typing_timer.start()
    
    def handle_new_private_message(self, message):
        """Handle incoming private message"""
        if (self.current_chat == message['from_user'] and 
            self.current_chat_type == 'private'):
            self.root.after(0, lambda: self.display_message(message))
        
        # Show notification if chat is not active
        else:
            self.root.after(0, lambda: self.show_message_notification(
                f"New message from {message['from_user']}", message['content']))
    
    def handle_new_group_message(self, message):
        """Handle incoming group message"""
        group_id = message.get('group_id')
        msg_obj = message.get('message')
        
        if (self.current_chat == group_id and 
            self.current_chat_type == 'group'):
            self.root.after(0, lambda: self.display_message(msg_obj, is_group=True))
        else:
            # Show notification
            group_name = message.get('group_name', 'Group')
            self.root.after(0, lambda: self.show_message_notification(
                f"New message in {group_name}", msg_obj['content']))
    
    def handle_user_status_update(self, message):
        """Handle user status updates"""
        self.root.after(0, self.refresh_friends_list)
    
    def handle_typing_indicator(self, message):
        """Handle typing indicators"""
        from_user = message.get('from_user')
        is_typing = message.get('is_typing')
        
        if (self.current_chat == from_user and 
            self.current_chat_type == 'private'):
            if is_typing:
                self.typing_label.config(text=f"{from_user} is typing...")
            else:
                self.typing_label.config(text="")
    
    def handle_friend_request_accepted(self, message):
        """Handle friend request acceptance"""
        from_user = message.get('from_user')
        self.root.after(0, lambda: messagebox.showinfo(
            "New Friend", f"{from_user} added you as a friend!"))
        self.root.after(0, self.refresh_friends_list)
    
    def show_message_notification(self, title, content):
        """Show message notification"""
        # Simple notification - could be enhanced with system notifications
        self.root.bell()  # System beep
        # In a real application, you might want to show a toast notification
    
    def show_profile_dialog(self):
        """Show profile management dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Profile Settings")
        dialog.geometry("300x400")
        dialog.configure(bg='#2c3e50')
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Current profile info
        tk.Label(dialog, text="Profile Settings", font=('Arial', 16, 'bold'),
                fg='white', bg='#2c3e50').pack(pady=20)
        
        # Nickname
        tk.Label(dialog, text="Nickname:", fg='white', bg='#2c3e50').pack(anchor='w', padx=20)
        nickname_entry = tk.Entry(dialog, font=('Arial', 11))
        nickname_entry.pack(fill='x', padx=20, pady=5)
        nickname_entry.insert(0, self.user_data.get('nickname', ''))
        
        # Avatar selection
        tk.Label(dialog, text="Avatar:", fg='white', bg='#2c3e50').pack(anchor='w', padx=20, pady=(20, 5))
        
        avatar_frame = tk.Frame(dialog, bg='#2c3e50')
        avatar_frame.pack(pady=10)
        
        avatars = ['👤', '😊', '😎', '🤓', '👨‍💻', '👩‍💻', '🎓', '📚', '⚡', '🌟']
        selected_avatar = tk.StringVar(value=self.user_data.get('avatar', '👤'))
        
        for i, avatar in enumerate(avatars):
            row = i // 5
            col = i % 5
            
            avatar_btn = tk.Radiobutton(avatar_frame, text=avatar, variable=selected_avatar,
                                       value=avatar, font=('Arial', 16), bg='#34495e',
                                       fg='white', selectcolor='#3498db')
            avatar_btn.grid(row=row, column=col, padx=5, pady=5)
        
        # Status
        tk.Label(dialog, text="Status:", fg='white', bg='#2c3e50').pack(anchor='w', padx=20, pady=(20, 5))
        
        status_var = tk.StringVar(value=self.user_data.get('status', 'online'))
        status_frame = tk.Frame(dialog, bg='#2c3e50')
        status_frame.pack(pady=10)
        
        for status in ['online', 'away', 'busy']:
            status_btn = tk.Radiobutton(status_frame, text=status.title(), variable=status_var,
                                       value=status, bg='#2c3e50', fg='white',
                                       selectcolor='#3498db')
            status_btn.pack(anchor='w', padx=20)
        
        # Buttons
        button_frame = tk.Frame(dialog, bg='#2c3e50')
        button_frame.pack(pady=20)
        
        def save_profile():
            update_msg = {
                'type': 'update_profile',
                'nickname': nickname_entry.get().strip(),
                'avatar': selected_avatar.get(),
                'status': status_var.get()
            }
            def _on_resp(response):
                if response.get('status') == 'success':
                    self.user_data['nickname'] = nickname_entry.get().strip()
                    self.user_data['avatar'] = selected_avatar.get()
                    self.user_data['status'] = status_var.get()
                    messagebox.showinfo("Success", "Profile updated successfully!")
                    dialog.destroy()
                    self.show_main_chat()
                else:
                    messagebox.showerror("Error", "Failed to update profile")
            self.send_request(update_msg, _on_resp)
        
        save_btn = tk.Button(button_frame, text="Save", command=save_profile,
                           bg='#27ae60', fg='white', font=('Arial', 10, 'bold'))
        save_btn.pack(side='left', padx=5)
        
        cancel_btn = tk.Button(button_frame, text="Cancel", command=dialog.destroy,
                             bg='#95a5a6', fg='white', font=('Arial', 10, 'bold'))
        cancel_btn.pack(side='left', padx=5)
    
    def show_add_friend_dialog(self):
        """Show add friend dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add Friend")
        dialog.geometry("400x300")
        dialog.configure(bg='#2c3e50')
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text="Add New Friend", font=('Arial', 16, 'bold'),
                fg='white', bg='#2c3e50').pack(pady=20)
        
        # Search frame
        search_frame = tk.Frame(dialog, bg='#2c3e50')
        search_frame.pack(fill='x', padx=20, pady=10)
        
        tk.Label(search_frame, text="Search users:", fg='white', bg='#2c3e50').pack(anchor='w')
        
        search_entry = tk.Entry(search_frame, font=('Arial', 11))
        search_entry.pack(fill='x', pady=5)
        
        # Results frame
        results_frame = tk.Frame(dialog, bg='#34495e')
        results_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        tk.Label(results_frame, text="Search Results:", fg='white', bg='#34495e').pack(anchor='w', pady=5)
        
        results_listbox = tk.Listbox(results_frame, bg='#2c3e50', fg='white',
                                   selectbackground='#3498db', font=('Arial', 10))
        results_listbox.pack(fill='both', expand=True, pady=5)
        
        search_results = {}
        
        def search_users():
            query = search_entry.get().strip()
            if not query:
                return
            search_msg = {'type': 'search_users', 'query': query}
            def _on_resp(response):
                if response.get('status') == 'success':
                    results_listbox.delete(0, tk.END)
                    search_results.clear()
                    for user in response.get('results', []):
                        display_text = f"{user['avatar']} {user['nickname']} (@{user['username']})"
                        results_listbox.insert(tk.END, display_text)
                        search_results[display_text] = user
            self.send_request(search_msg, _on_resp)

        def add_selected_friend():
            selection = results_listbox.curselection()
            if not selection:
                messagebox.showwarning("No Selection", "Please select a user to add")
                return
            selected_display = results_listbox.get(selection[0])
            user_data = search_results.get(selected_display)
            if user_data:
                add_msg = {'type': 'add_friend', 'friend_username': user_data['username']}
                def _on_resp(response):
                    if response.get('status') == 'success':
                        messagebox.showinfo("Success", f"Added {user_data['nickname']} as friend!")
                        dialog.destroy()
                        self.refresh_friends_list()
                    else:
                        messagebox.showerror("Error", response.get('message', 'Failed to add friend'))
                self.send_request(add_msg, _on_resp)
        # Buttons
        button_frame = tk.Frame(dialog, bg='#2c3e50')
        button_frame.pack(fill='x', padx=20, pady=10)
        
        search_btn = tk.Button(button_frame, text="Search", command=search_users,
                             bg='#3498db', fg='white', font=('Arial', 10, 'bold'))
        search_btn.pack(side='left', padx=5)
        
        add_btn = tk.Button(button_frame, text="Add Friend", command=add_selected_friend,
                          bg='#27ae60', fg='white', font=('Arial', 10, 'bold'))
        add_btn.pack(side='left', padx=5)
        
        cancel_btn = tk.Button(button_frame, text="Cancel", command=dialog.destroy,
                             bg='#95a5a6', fg='white', font=('Arial', 10, 'bold'))
        cancel_btn.pack(side='right', padx=5)
        
        # Bind Enter key for search
        search_entry.bind('<Return>', lambda e: search_users())
        search_entry.focus()
    
    def show_create_group_dialog(self):
        """Show create group dialog"""
        group_name = simpledialog.askstring("Create Group", 
                                           "Enter group name:",
                                           parent=self.root)
        
        if group_name and group_name.strip():
            create_msg = {'type': 'create_group', 'group_name': group_name.strip()}
            def _on_resp(response):
                if response.get('status') == 'success':
                    messagebox.showinfo("Success", f"Group '{group_name}' created successfully!")
                    self.refresh_groups_list()
                else:
                    messagebox.showerror("Error", "Failed to create group")
            self.send_request(create_msg, _on_resp)
    
    def clear_window(self):
        """Clear all widgets from the window"""
        for widget in self.root.winfo_children():
            widget.destroy()
    
    def run(self):
        """Start the client application"""
        try:
            self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
            self.root.mainloop()
        except KeyboardInterrupt:
            self.on_closing()
    
    def on_closing(self):
        """Close connection and exit (no logout message)."""
        try:
            if self.socket:
                self.socket.close()
        except:
            pass
        self.root.quit()
        self.root.destroy()

if __name__ == "__main__":
    client = ChatClient()
    client.run()