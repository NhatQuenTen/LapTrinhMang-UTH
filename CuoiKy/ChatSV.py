import socket
import threading
import json
import time
from datetime import datetime

class ChatServer:
    def __init__(self, host='localhost', port=12345):
        self.host = host
        self.port = port
        self.clients = {}  # {socket: {'username': str, 'profile': dict}}
        self.users = {}    # {username: {'profile': dict, 'contacts': list, 'status': str}}
        self.groups = {}   # {group_id: {'name': str, 'members': list, 'messages': list}}
        self.running = True
        
    def start_server(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((self.host, self.port))
        server.listen()
        
        print(f"Server listening on {self.host}:{self.port}")
        
        while self.running:
            try:
                client, address = server.accept()
                print(f"Connected with {str(address)}")
                
                thread = threading.Thread(target=self.handle_client, args=(client,))
                thread.start()
            except:
                break
                
        server.close()
    
    def handle_client(self, client):
        while True:
            try:
                message = client.recv(1024).decode('utf-8')
                if message:
                    data = json.loads(message)
                    self.process_message(client, data)
                else:
                    break
            except:
                break
        
        # Client disconnected
        self.disconnect_client(client)
    
    def process_message(self, client, data):
        action = data.get('action')
        
        if action == 'register':
            self.register_user(client, data)
        elif action == 'login':
            self.login_user(client, data)
        elif action == 'update_profile':
            self.update_profile(client, data)
        elif action == 'search_users':
            self.search_users(client, data)
        elif action == 'add_contact':
            self.add_contact(client, data)
        elif action == 'remove_contact':
            self.remove_contact(client, data)
        elif action == 'get_contacts':
            self.get_contacts(client)
        elif action == 'send_message':
            self.send_private_message(client, data)
        elif action == 'create_group':
            self.create_group(client, data)
        elif action == 'join_group':
            self.join_group(client, data)
        elif action == 'leave_group':
            self.leave_group(client, data)
        elif action == 'send_group_message':
            self.send_group_message(client, data)
        elif action == 'get_groups':
            self.get_user_groups(client)
        elif action == 'typing':
            self.handle_typing(client, data)
        elif action == 'update_status':
            self.update_status(client, data)
        elif action == 'add_friend_to_group':
            self.add_friend_to_group(client, data)
        elif action == 'change_username':
            self.change_username(client, data)
    
    def register_user(self, client, data):
        username = data.get('username')
        
        if username in self.users:
            response = {'success': False, 'message': 'Username already exists'}
        else:
            self.users[username] = {
                'profile': {
                    'nickname': username,
                    'avatar': '👤',
                    'status': 'online'
                },
                'contacts': [],
                'status': 'online'
            }
            response = {'success': True, 'message': 'Registration successful'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def login_user(self, client, data):
        username = data.get('username')
        
        if username not in self.users:
            response = {'success': False, 'message': 'User not found'}
        else:
            self.clients[client] = {'username': username, 'profile': self.users[username]['profile']}
            self.users[username]['status'] = 'online'
            response = {'success': True, 'message': 'Login successful', 'profile': self.users[username]['profile']}
            
            # Notify contacts that user is online
            self.notify_status_change(username, 'online')
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def update_profile(self, client, data):
        if client in self.clients:
            username = self.clients[client]['username']
            profile_updates = data.get('profile', {})
            
            self.users[username]['profile'].update(profile_updates)
            self.clients[client]['profile'].update(profile_updates)
            response = {'success': True, 'message': 'Profile updated'}
            # NEW: broadcast profile update (avatar / nickname) to contacts & group members
            self.broadcast_profile_update(username)
        else:
            response = {'success': False, 'message': 'Not logged in'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def search_users(self, client, data):
        query = data.get('query', '').lower()
        results = []
        
        for username, user_data in self.users.items():
            if query in username.lower() or query in user_data['profile']['nickname'].lower():
                results.append({
                    'username': username,
                    'nickname': user_data['profile']['nickname'],
                    'avatar': user_data['profile']['avatar'],
                    'status': user_data['status']
                })
        
        response = {'results': results}
        client.send(json.dumps(response).encode('utf-8'))
    
    def add_contact(self, client, data):
        if client in self.clients:
            username = self.clients[client]['username']
            contact_username = data.get('username')
            
            if contact_username in self.users and contact_username not in self.users[username]['contacts']:
                self.users[username]['contacts'].append(contact_username)
                response = {'success': True, 'message': f'Added {contact_username} to contacts'}
            else:
                response = {'success': False, 'message': 'User not found or already in contacts'}
        else:
            response = {'success': False, 'message': 'Not logged in'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def remove_contact(self, client, data):
        if client in self.clients:
            username = self.clients[client]['username']
            contact_username = data.get('username')
            
            if contact_username in self.users[username]['contacts']:
                self.users[username]['contacts'].remove(contact_username)
                response = {'success': True, 'message': f'Removed {contact_username} from contacts'}
            else:
                response = {'success': False, 'message': 'Contact not found'}
        else:
            response = {'success': False, 'message': 'Not logged in'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def get_contacts(self, client):
        if client in self.clients:
            username = self.clients[client]['username']
            contacts = []
            
            for contact_username in self.users[username]['contacts']:
                if contact_username in self.users:
                    contacts.append({
                        'username': contact_username,
                        'nickname': self.users[contact_username]['profile']['nickname'],
                        'avatar': self.users[contact_username]['profile']['avatar'],
                        'status': self.users[contact_username]['status']
                    })
            
            response = {'contacts': contacts}
        else:
            response = {'contacts': []}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def send_private_message(self, client, data):
        if client in self.clients:
            sender = self.clients[client]['username']
            recipient = data.get('recipient')
            message = data.get('message')
            
            # Find recipient's client
            recipient_client = None
            for cli, client_data in self.clients.items():
                if client_data['username'] == recipient:
                    recipient_client = cli
                    break
            
            if recipient_client:
                message_data = {
                    'type': 'private_message',
                    'sender': sender,
                    'message': message,
                    'timestamp': datetime.now().strftime('%H:%M'),
                    'avatar': self.users[sender]['profile']['avatar']
                }
                recipient_client.send(json.dumps(message_data).encode('utf-8'))
                
                # Send confirmation to sender
                response = {'success': True, 'message': 'Message sent'}
            else:
                response = {'success': False, 'message': 'Recipient not online'}
        else:
            response = {'success': False, 'message': 'Not logged in'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def create_group(self, client, data):
        if client in self.clients:
            username = self.clients[client]['username']
            group_name = data.get('group_name')
            group_id = f"group_{len(self.groups) + 1}"
            
            self.groups[group_id] = {
                'name': group_name,
                'members': [username],
                'messages': [],
                'admin': username
            }
            
            response = {'success': True, 'message': f'Group "{group_name}" created', 'group_id': group_id}
        else:
            response = {'success': False, 'message': 'Not logged in'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def join_group(self, client, data):
        if client in self.clients:
            username = self.clients[client]['username']
            group_id = data.get('group_id')
            
            if group_id in self.groups and username not in self.groups[group_id]['members']:
                self.groups[group_id]['members'].append(username)
                response = {'success': True, 'message': f'Joined group "{self.groups[group_id]["name"]}"'}
                
                # Notify other group members
                self.notify_group_members(group_id, {
                    'type': 'group_notification',
                    'message': f'{username} joined the group',
                    'timestamp': datetime.now().strftime('%H:%M')
                }, exclude=username)
            else:
                response = {'success': False, 'message': 'Group not found or already a member'}
        else:
            response = {'success': False, 'message': 'Not logged in'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def leave_group(self, client, data):
        if client in self.clients:
            username = self.clients[client]['username']
            group_id = data.get('group_id')
            
            if group_id in self.groups and username in self.groups[group_id]['members']:
                self.groups[group_id]['members'].remove(username)
                response = {'success': True, 'message': f'Left group "{self.groups[group_id]["name"]}"'}
                
                # Notify other group members
                self.notify_group_members(group_id, {
                    'type': 'group_notification',
                    'message': f'{username} left the group',
                    'timestamp': datetime.now().strftime('%H:%M')
                })
            else:
                response = {'success': False, 'message': 'Group not found or not a member'}
        else:
            response = {'success': False, 'message': 'Not logged in'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def send_group_message(self, client, data):
        if client in self.clients:
            username = self.clients[client]['username']
            group_id = data.get('group_id')
            message = data.get('message')
            
            if group_id in self.groups and username in self.groups[group_id]['members']:
                message_data = {
                    'type': 'group_message',
                    'group_id': group_id,
                    'group_name': self.groups[group_id]['name'],
                    'sender': username,
                    'message': message,
                    'timestamp': datetime.now().strftime('%H:%M'),
                    'avatar': self.users[username]['profile']['avatar']
                }
                
                self.notify_group_members(group_id, message_data, exclude=username)
                response = {'success': True, 'message': 'Message sent to group'}
            else:
                response = {'success': False, 'message': 'Group not found or not a member'}
        else:
            response = {'success': False, 'message': 'Not logged in'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def get_user_groups(self, client):
        if client in self.clients:
            username = self.clients[client]['username']
            user_groups = []
            
            for group_id, group_data in self.groups.items():
                if username in group_data['members']:
                    user_groups.append({
                        'group_id': group_id,
                        'name': group_data['name'],
                        'member_count': len(group_data['members'])
                    })
            
            response = {'groups': user_groups}
        else:
            response = {'groups': []}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def handle_typing(self, client, data):
        if client in self.clients:
            username = self.clients[client]['username']
            recipient = data.get('recipient')
            is_typing = data.get('is_typing', False)
            
            # Find recipient's client
            for cli, client_data in self.clients.items():
                if client_data['username'] == recipient:
                    typing_data = {
                        'type': 'typing_indicator',
                        'sender': username,
                        'is_typing': is_typing
                    }
                    cli.send(json.dumps(typing_data).encode('utf-8'))
                    break
    
    def update_status(self, client, data):
        if client in self.clients:
            username = self.clients[client]['username']
            status = data.get('status')
            
            self.users[username]['status'] = status
            self.notify_status_change(username, status)
            
            response = {'success': True, 'message': 'Status updated'}
        else:
            response = {'success': False, 'message': 'Not logged in'}
        
        client.send(json.dumps(response).encode('utf-8'))
    
    def add_friend_to_group(self, client, data):
        if client not in self.clients:
            client.send(json.dumps({'success': False, 'message': 'Not logged in'}).encode('utf-8'))
            return
        username = self.clients[client]['username']
        group_id = data.get('group_id')
        friend = data.get('friend')
        if not group_id or not friend:
            client.send(json.dumps({'success': False, 'message': 'Missing group_id or friend'}).encode('utf-8'))
            return
        if group_id not in self.groups:
            client.send(json.dumps({'success': False, 'message': 'Group not found'}).encode('utf-8'))
            return
        group = self.groups[group_id]
        if username not in group['members']:
            client.send(json.dumps({'success': False, 'message': 'You are not a member of this group'}).encode('utf-8'))
            return
        if friend not in self.users:
            client.send(json.dumps({'success': False, 'message': 'Friend user not found'}).encode('utf-8'))
            return
        if friend not in self.users[username]['contacts']:
            client.send(json.dumps({'success': False, 'message': 'User is not in your contacts'}).encode('utf-8'))
            return
        if friend in group['members']:
            client.send(json.dumps({'success': False, 'message': 'User already in group'}).encode('utf-8'))
            return
        group['members'].append(friend)
        # Notify existing members
        self.notify_group_members(group_id, {
            'type': 'group_notification',
            'message': f'{friend} was added to the group by {username}',
            'timestamp': datetime.now().strftime('%H:%M')
        })
        # Notify added friend (if online) so their group list updates
        added_client = None
        for cli, cd in self.clients.items():
            if cd['username'] == friend:
                added_client = cli
                break
        if added_client:
            added_client.send(json.dumps({
                'type': 'group_added',
                'group_id': group_id,
                'name': group['name'],
                'member_count': len(group['members'])
            }).encode('utf-8'))
        client.send(json.dumps({'success': True, 'message': f'Added {friend} to group "{group["name"]}"', 'action': 'add_friend_to_group'}).encode('utf-8'))
    
    def broadcast_profile_update(self, username):
        prof = self.users[username]['profile']
        payload = {
            'type': 'profile_update',
            'username': username,
            'nickname': prof['nickname'],
            'avatar': prof['avatar'],
            'status': self.users[username]['status']
        }
        targets = set()
        # contacts who have this user
        for u, ud in self.users.items():
            if username in ud['contacts']:
                targets.add(u)
        # group members
        for g in self.groups.values():
            if username in g['members']:
                for m in g['members']:
                    targets.add(m)
        for cli, cdata in self.clients.items():
            if cdata['username'] in targets:
                try: cli.send(json.dumps(payload).encode('utf-8'))
                except: pass

    # --- NEW: change username action ---
    def change_username(self, client, data):
        if client not in self.clients:
            client.send(json.dumps({'success': False, 'message': 'Not logged in'}).encode('utf-8')); return
        old = self.clients[client]['username']
        new = data.get('new_username', '').strip()
        if not new:
            client.send(json.dumps({'success': False, 'message': 'New username required'}).encode('utf-8')); return
        if new in self.users:
            client.send(json.dumps({'success': False, 'message': 'Username already taken'}).encode('utf-8')); return
        # migrate user record
        self.users[new] = self.users.pop(old)
        # update contacts lists
        for u, ud in self.users.items():
            if old in ud['contacts']:
                ud['contacts'] = [new if c == old else c for c in ud['contacts']]
        # update groups
        for gid, g in self.groups.items():
            if old in g['members']:
                g['members'] = [new if m == old else m for m in g['members']]
                if g.get('admin') == old:
                    g['admin'] = new
        # update client mapping
        self.clients[client]['username'] = new
        # notify contacts & group members
        notice = {
            'type': 'username_changed',
            'old_username': old,
            'new_username': new
        }
        targets = set()
        for u, ud in self.users.items():
            if (old in ud['contacts']) or (new in ud['contacts']):
                targets.add(u)
        for g in self.groups.values():
            if new in g['members']:
                for m in g['members']:
                    targets.add(m)
        for cli, cd in self.clients.items():
            if cd['username'] in targets and cli != client:
                try: cli.send(json.dumps(notice).encode('utf-8'))
                except: pass
        # respond to changer with updated profile
        client.send(json.dumps({'success': True,
                                'message': 'Username changed',
                                'profile': self.users[new]['profile'],
                                'new_username': new}).encode('utf-8'))
        # also broadcast profile (with new username context)
        self.broadcast_profile_update(new)

    def notify_status_change(self, username, status):
        # Notify all contacts about status change
        for cli, client_data in self.clients.items():
            other_username = client_data['username']
            if username in self.users[other_username]['contacts']:
                status_data = {
                    'type': 'status_update',
                    'username': username,
                    'status': status
                }
                cli.send(json.dumps(status_data).encode('utf-8'))
    
    def notify_group_members(self, group_id, message_data, exclude=None):
        if group_id in self.groups:
            for member in self.groups[group_id]['members']:
                if member != exclude:
                    for cli, client_data in self.clients.items():
                        if client_data['username'] == member:
                            cli.send(json.dumps(message_data).encode('utf-8'))
                            break
    
    def disconnect_client(self, client):
        if client in self.clients:
            username = self.clients[client]['username']
            self.users[username]['status'] = 'offline'
            self.notify_status_change(username, 'offline')
            del self.clients[client]
        
        client.close()

if __name__ == "__main__":
    server = ChatServer()
    try:
        server.start_server()
    except KeyboardInterrupt:
        print("\nServer shutting down...")
        server.running = False