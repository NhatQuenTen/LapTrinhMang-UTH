import socket
import threading
import json
import time
import os
from datetime import datetime

class ChatServer:
    def __init__(self, host='localhost', port=12345):
        self.host = host
        self.port = port
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        # Data storage (in a real app, you'd use a database)
        self.users = {}  # username: {nickname, avatar, status, last_seen}
        self.online_users = {}  # username: client_socket
        self.friend_lists = {}  # username: [list of friends]
        self.groups = {}  # group_id: {name, members, messages, admin}
        self.private_messages = {}  # (user1, user2): [messages]
        self.typing_status = {}  # username: {typing_to: username/group_id, timestamp}
        
        # Load data if exists
        self.load_data()
        
    def load_data(self):
        """Load user data from file (simple persistence)"""
        try:
            if os.path.exists('chat_data.json'):
                with open('chat_data.json', 'r') as f:
                    data = json.load(f)
                    self.users = data.get('users', {})
                    self.friend_lists = data.get('friend_lists', {})
                    self.groups = data.get('groups', {})
                    self.private_messages = data.get('private_messages', {})
        except:
            print("Could not load existing data, starting fresh")
    
    def save_data(self):
        """Save data to file"""
        data = {
            'users': self.users,
            'friend_lists': self.friend_lists,
            'groups': self.groups,
            'private_messages': self.private_messages
        }
        try:
            with open('chat_data.json', 'w') as f:
                json.dump(data, f, indent=2)
        except:
            print("Could not save data")
    
    def start_server(self):
        """Start the server and listen for connections"""
        self.socket.bind((self.host, self.port))
        self.socket.listen(5)
        print(f"Chat server started on {self.host}:{self.port}")
        
        try:
            while True:
                client_socket, address = self.socket.accept()
                print(f"New connection from {address}")
                client_thread = threading.Thread(
                    target=self.handle_client,
                    args=(client_socket, address)
                )
                client_thread.daemon = True
                client_thread.start()
        except KeyboardInterrupt:
            print("\nServer shutting down...")
            self.save_data()
            self.socket.close()
    
    def ensure_user(self, username):
        """Create user profile if it does not exist (no password needed)."""
        if username not in self.users:
            self.users[username] = {
                'nickname': username,
                'avatar': '👤',
                'status': 'offline',
                'last_seen': datetime.now().isoformat()
            }
            self.friend_lists[username] = []
    
    def send_json(self, client_socket, data):
        """Send one JSON object followed by newline."""
        try:
            client_socket.send((json.dumps(data) + '\n').encode('utf-8'))
        except:
            pass

    def handle_client(self, client_socket, address):
        """Framed (newline) protocol."""
        current_user = None
        try:
            # Handshake: read one JSON line
            buffer = ''
            while True:
                chunk = client_socket.recv(4096).decode('utf-8')
                if not chunk:
                    client_socket.close()
                    return
                buffer += chunk
                if '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                    except json.JSONDecodeError:
                        self.send_json(client_socket, {'type': 'error', 'message': 'Invalid JSON'})
                        client_socket.close()
                        return
                    break

            if msg.get('type') != 'connect':
                self.send_json(client_socket, {'type': 'error', 'message': 'First message must be connect'})
                client_socket.close()
                return
            username = msg.get('username')
            if not username:
                self.send_json(client_socket, {'type': 'connect', 'status': 'error', 'message': 'Username required'})
                client_socket.close()
                return

            # Auto create / load user
            self.ensure_user(username)

            # If already online, disconnect previous session
            if username in self.online_users:
                try:
                    self.online_users[username].close()
                except:
                    pass

            self.online_users[username] = client_socket
            self.users[username]['status'] = 'online'
            self.users[username]['last_seen'] = datetime.now().isoformat()
            current_user = username

            # Send connect success
            connect_resp = {
                'type': 'connect',
                'status': 'success',
                'user_data': {
                    'username': username,
                    'nickname': self.users[username]['nickname'],
                    'avatar': self.users[username]['avatar'],
                    'status': 'online'
                }
            }
            self.send_json(client_socket, connect_resp)

            # Notify friends online
            self.broadcast_user_status(username, 'online')

            # Main loop with buffered framing
            while True:
                chunk = client_socket.recv(4096).decode('utf-8')
                if not chunk:
                    break
                buffer += chunk
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        message = json.loads(line)
                    except json.JSONDecodeError:
                        self.send_json(client_socket, {'type': 'error', 'message': 'Invalid JSON format'})
                        continue
                    response = self.process_message(message, client_socket, username)
                    if response:
                        self.send_json(client_socket, response)

        except Exception as e:
            print(f"Error handling client {address}: {e}")
        finally:
            if current_user and current_user in self.online_users:
                del self.online_users[current_user]
                if current_user in self.users:
                    self.users[current_user]['status'] = 'offline'
                    self.users[current_user]['last_seen'] = datetime.now().isoformat()
                self.broadcast_user_status(current_user, 'offline')
                self.save_data()
            client_socket.close()
    
    def process_message(self, message, client_socket, current_user):
        """Routing without register/login/logout."""
        msg_type = message.get('type')
        if msg_type == 'update_profile':
            return self.handle_update_profile(message, current_user)
        elif msg_type == 'search_users':
            return self.handle_search_users(message, current_user)
        elif msg_type == 'add_friend':
            return self.handle_add_friend(message, current_user)
        elif msg_type == 'remove_friend':
            return self.handle_remove_friend(message, current_user)
        elif msg_type == 'get_friends':
            return self.handle_get_friends(current_user)
        elif msg_type == 'private_message':
            return self.handle_private_message(message, current_user)
        elif msg_type == 'create_group':
            return self.handle_create_group(message, current_user)
        elif msg_type == 'join_group':
            return self.handle_join_group(message, current_user)
        elif msg_type == 'leave_group':
            return self.handle_leave_group(message, current_user)
        elif msg_type == 'group_message':
            return self.handle_group_message(message, current_user)
        elif msg_type == 'get_groups':
            return self.handle_get_groups(current_user)
        elif msg_type == 'typing':
            return self.handle_typing(message, current_user)
        elif msg_type == 'get_chat_history':
            return self.handle_get_chat_history(message, current_user)
        elif msg_type == 'connect':
            # Already connected
            return {'type': 'error', 'message': 'Already connected'}
        elif msg_type == 'add_group_member':
            return self.handle_add_group_member(message, current_user)
        else:
            return {'type': 'error', 'message': 'Unknown message type'}
    
    def handle_update_profile(self, message, username):
        """Handle profile updates"""
        if not username:
            return {'type': 'update_profile', 'status': 'error', 'message': 'Not logged in'}
        
        nickname = message.get('nickname')
        avatar = message.get('avatar')
        status = message.get('status')
        
        if nickname:
            self.users[username]['nickname'] = nickname
        if avatar:
            self.users[username]['avatar'] = avatar
        if status and status in ['online', 'away', 'busy']:
            self.users[username]['status'] = status
            self.broadcast_user_status(username, status)
        
        self.save_data()
        return {'type': 'update_profile', 'status': 'success'}
    
    def handle_search_users(self, message, username):
        """Handle user search"""
        if not username:
            return {'type': 'search_users', 'status': 'error', 'message': 'Not logged in'}
        
        query = message.get('query', '').lower()
        results = []
        
        for user, data in self.users.items():
            if user != username and (query in user.lower() or query in data['nickname'].lower()):
                results.append({
                    'username': user,
                    'nickname': data['nickname'],
                    'avatar': data['avatar'],
                    'status': data['status']
                })
        
        return {'type': 'search_users', 'status': 'success', 'results': results}
    
    def handle_add_friend(self, message, username):
        """Handle adding friends"""
        if not username:
            return {'type': 'add_friend', 'status': 'error', 'message': 'Not logged in'}
        
        friend_username = message.get('friend_username')
        if not friend_username:
            return {'type': 'add_friend', 'status': 'error', 'message': 'Missing friend username'}
        # Auto-create friend profile if not exists
        if friend_username not in self.users:
            self.ensure_user(friend_username)
        if friend_username in self.friend_lists[username]:
            return {'type': 'add_friend', 'status': 'error', 'message': 'Already friends'}
        self.friend_lists[username].append(friend_username)
        if username not in self.friend_lists[friend_username]:
            self.friend_lists[friend_username].append(username)
        self.save_data()
        if friend_username in self.online_users:
            notification = {
                'type': 'friend_request_accepted',
                'from_user': username,
                'user_data': {
                    'username': username,
                    'nickname': self.users[username]['nickname'],
                    'avatar': self.users[username]['avatar'],
                    'status': self.users[username]['status']
                }
            }
            self.send_json(self.online_users[friend_username], notification)
        return {'type': 'add_friend', 'status': 'success'}
    
    def handle_remove_friend(self, message, username):
        """Handle removing friends"""
        if not username:
            return {'type': 'remove_friend', 'status': 'error', 'message': 'Not logged in'}
        
        friend_username = message.get('friend_username')
        
        if friend_username in self.friend_lists[username]:
            self.friend_lists[username].remove(friend_username)
        
        if username in self.friend_lists.get(friend_username, []):
            self.friend_lists[friend_username].remove(username)
        
        self.save_data()
        return {'type': 'remove_friend', 'status': 'success'}
    
    def handle_get_friends(self, username):
        """Get user's friend list"""
        if not username:
            return {'type': 'get_friends', 'status': 'error', 'message': 'Not logged in'}
        
        friends = []
        for friend_username in self.friend_lists.get(username, []):
            if friend_username in self.users:
                friends.append({
                    'username': friend_username,
                    'nickname': self.users[friend_username]['nickname'],
                    'avatar': self.users[friend_username]['avatar'],
                    'status': self.users[friend_username]['status'],
                    'last_seen': self.users[friend_username]['last_seen']
                })
        
        return {'type': 'get_friends', 'status': 'success', 'friends': friends}
    
    def handle_private_message(self, message, username):
        """Handle private messages"""
        if not username:
            return {'type': 'private_message', 'status': 'error', 'message': 'Not logged in'}
        
        to_user = message.get('to_user')
        content = message.get('content')
        
        if to_user not in self.users:
            return {'type': 'private_message', 'status': 'error', 'message': 'User does not exist'}
        
        # Create message object
        msg_obj = {
            'from_user': username,
            'to_user': to_user,
            'content': content,
            'timestamp': datetime.now().isoformat(),
            'read': False
        }
        
        # Store message
        chat_key = tuple(sorted([username, to_user]))
        if chat_key not in self.private_messages:
            self.private_messages[chat_key] = []
        self.private_messages[chat_key].append(msg_obj)
        
        # Send to recipient if online
        if to_user in self.online_users:
            notification = {
                'type': 'new_message',
                'message': msg_obj
            }
            self.send_json(self.online_users[to_user], notification)
        
        self.save_data()
        return {'type': 'private_message', 'status': 'success'}
    
    def handle_create_group(self, message, username):
        """Handle group creation"""
        if not username:
            return {'type': 'create_group', 'status': 'error', 'message': 'Not logged in'}
        
        group_name = message.get('group_name')
        group_id = f"{group_name}_{int(time.time())}"
        
        self.groups[group_id] = {
            'name': group_name,
            'admin': username,
            'members': [username],
            'messages': [],
            'created': datetime.now().isoformat()
        }
        
        self.save_data()
        return {
            'type': 'create_group',
            'status': 'success',
            'group': {
                'id': group_id,
                'name': group_name,
                'admin': username,
                'members': [username]
            }
        }
    
    def handle_join_group(self, message, username):
        """Handle joining groups"""
        if not username:
            return {'type': 'join_group', 'status': 'error', 'message': 'Not logged in'}
        
        group_id = message.get('group_id')
        
        if group_id not in self.groups:
            return {'type': 'join_group', 'status': 'error', 'message': 'Group does not exist'}
        
        if username not in self.groups[group_id]['members']:
            self.groups[group_id]['members'].append(username)
            self.save_data()
        
        group = self.groups[group_id]
        return {
            'type': 'join_group',
            'status': 'success',
            'group': {
                'id': group_id,
                'name': group['name'],
                'admin': group['admin'],
                'members': group['members'],
                'member_count': len(group['members'])
            }
        }
    
    def handle_leave_group(self, message, username):
        """Handle leaving groups"""
        if not username:
            return {'type': 'leave_group', 'status': 'error', 'message': 'Not logged in'}
        
        group_id = message.get('group_id')
        
        if group_id in self.groups and username in self.groups[group_id]['members']:
            self.groups[group_id]['members'].remove(username)
            
            # If admin leaves and there are other members, assign new admin
            if self.groups[group_id]['admin'] == username and self.groups[group_id]['members']:
                self.groups[group_id]['admin'] = self.groups[group_id]['members'][0]
            
            # Delete group if empty
            elif not self.groups[group_id]['members']:
                del self.groups[group_id]
            
            self.save_data()
        
        return {'type': 'leave_group', 'status': 'success'}
    
    def handle_add_group_member(self, message, username):
        """Add another user to a group (invitation style)."""
        if not username:
            return {'type': 'add_group_member', 'status': 'error', 'message': 'Not logged in'}
        group_id = message.get('group_id')
        target_user = message.get('member_username')
        if not group_id or not target_user:
            return {'type': 'add_group_member', 'status': 'error', 'message': 'Missing params'}
        if group_id not in self.groups:
            return {'type': 'add_group_member', 'status': 'error', 'message': 'Group not found'}
        group = self.groups[group_id]
        if username not in group['members']:
            return {'type': 'add_group_member', 'status': 'error', 'message': 'Not in group'}
        # Optionally restrict to admin: uncomment below
        # if group['admin'] != username: return {'type':'add_group_member','status':'error','message':'Only admin can add'}
        if target_user not in self.users:
            self.ensure_user(target_user)
        if target_user in group['members']:
            return {'type': 'add_group_member', 'status': 'error', 'message': 'Already a member'}
        group['members'].append(target_user)
        self.save_data()
        # Notify target if online
        if target_user in self.online_users:
            notification = {
                'type': 'group_added',
                'group': {
                    'id': group_id,
                    'name': group['name'],
                    'admin': group['admin'],
                    'members': group['members'],
                    'member_count': len(group['members'])
                }
            }
            self.send_json(self.online_users[target_user], notification)
        return {'type': 'add_group_member', 'status': 'success'}
    
    def handle_group_message(self, message, username):
        """Handle group messages"""
        if not username:
            return {'type': 'group_message', 'status': 'error', 'message': 'Not logged in'}
        
        group_id = message.get('group_id')
        content = message.get('content')
        
        if group_id not in self.groups:
            return {'type': 'group_message', 'status': 'error', 'message': 'Group does not exist'}
        
        if username not in self.groups[group_id]['members']:
            return {'type': 'group_message', 'status': 'error', 'message': 'Not a member of this group'}
        
        # Create message
        msg_obj = {
            'from_user': username,
            'content': content,
            'timestamp': datetime.now().isoformat()
        }
        
        self.groups[group_id]['messages'].append(msg_obj)
        
        # Send to all online group members
        notification = {
            'type': 'group_message',
            'group_id': group_id,
            'group_name': self.groups[group_id]['name'],
            'message': msg_obj
        }
        
        for member in self.groups[group_id]['members']:
            if member != username and member in self.online_users:
                self.send_json(self.online_users[member], notification)
        
        self.save_data()
        return {'type': 'group_message', 'status': 'success'}
    
    def handle_get_groups(self, username):
        """Get user's groups"""
        if not username:
            return {'type': 'get_groups', 'status': 'error', 'message': 'Not logged in'}
        
        user_groups = []
        for group_id, group_data in self.groups.items():
            if username in group_data['members']:
                user_groups.append({
                    'id': group_id,
                    'name': group_data['name'],
                    'admin': group_data['admin'],
                    'members': group_data['members'],
                    'member_count': len(group_data['members'])
                })
        
        return {'type': 'get_groups', 'status': 'success', 'groups': user_groups}
    
    def handle_typing(self, message, username):
        """Handle typing indicators"""
        if not username:
            return None
        
        typing_to = message.get('typing_to')
        is_typing = message.get('is_typing', False)
        
        if is_typing:
            self.typing_status[username] = {
                'typing_to': typing_to,
                'timestamp': time.time()
            }
        else:
            if username in self.typing_status:
                del self.typing_status[username]
        
        # Notify the recipient
        if typing_to in self.online_users:
            notification = {
                'type': 'typing_indicator',
                'from_user': username,
                'is_typing': is_typing
            }
            self.send_json(self.online_users[typing_to], notification)
        
        return None  # No response needed
    
    def handle_get_chat_history(self, message, username):
        """Get chat history between users or in groups (sends read receipts for private)."""
        if not username:
            return {'type': 'get_chat_history', 'status': 'error', 'message': 'Not logged in'}
        
        chat_with = message.get('chat_with')
        is_group = message.get('is_group', False)
        
        if is_group:
            # Group chat history
            if chat_with in self.groups and username in self.groups[chat_with]['members']:
                messages = self.groups[chat_with]['messages'][-50:]  # Last 50 messages
                return {
                    'type': 'get_chat_history',
                    'status': 'success',
                    'messages': messages,
                    'is_group': True
                }
        else:
            # Private chat history
            chat_key = tuple(sorted([username, chat_with]))
            if chat_key in self.private_messages:
                messages = self.private_messages[chat_key][-50:]  # Last 50 messages
                
                # Mark messages as read
                for msg in messages:
                    if msg['to_user'] == username:
                        msg['read'] = True
                
                # Collect last read timestamp per sender (only unread messages to this user)
                updated = {}
                for msg in messages:
                    if msg['to_user'] == username and not msg.get('read'):
                        msg['read'] = True
                        # Track the largest timestamp read for each original sender
                        sender = msg['from_user']
                        if sender not in updated or msg['timestamp'] > updated[sender]:
                            updated[sender] = msg['timestamp']
                # Send read receipts to original senders online
                for sender, ts in updated.items():
                    if sender in self.online_users:
                        receipt = {
                            'type': 'message_read',
                            'reader': username,
                            'chat_with': username,
                            'last_read_timestamp': ts
                        }
                        self.send_json(self.online_users[sender], receipt)
                self.save_data()
                return {
                    'type': 'get_chat_history',
                    'status': 'success',
                    'messages': messages,
                    'is_group': False
                }
        
        return {
            'type': 'get_chat_history',
            'status': 'success',
            'messages': [],
            'is_group': is_group
        }
    
    def broadcast_user_status(self, username, status):
        """Broadcast user status to their friends"""
        if username not in self.friend_lists:
            return
        
        status_update = {
            'type': 'user_status_update',
            'username': username,
            'status': status,
            'nickname': self.users[username]['nickname'],
            'avatar': self.users[username]['avatar']
        }
        
        for friend in self.friend_lists[username]:
            if friend in self.online_users:
                self.send_json(self.online_users[friend], status_update)

if __name__ == "__main__":
    server = ChatServer()
    server.start_server()