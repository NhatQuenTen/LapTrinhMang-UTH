📨 Chat Application (Python)

Ứng dụng chat Client-Server viết bằng Python hỗ trợ:

-   Chat cá nhân (Private chat)\
-   Chat nhóm (Group chat)\
-   Quản lý danh bạ (Contacts)\
-   Quản lý nhóm (Groups)\
-   Cập nhật hồ sơ cá nhân (Profile: avatar, nickname, username)\
-   Hiển thị trạng thái Online/Offline và Typing indicator\
-   Truyền file dung lượng lớn (chunked file transfer, hỗ trợ tới 100MB)

------------------------------------------------------------------------

# 📂 Cấu trúc dự án

    .
    ├── ChatServer.py   # Chạy server, quản lý user, nhóm, và luồng tin nhắn
    ├── ChatClient.py   # Ứng dụng client với GUI (Tkinter)
    └── README.md       # Tài liệu hướng dẫn

------------------------------------------------------------------------

## 🚀 Cách chạy

### 1. Yêu cầu hệ thống

-   Python **\>= 3.8**
-   Các thư viện chuẩn Python (socket, threading, tkinter, json, base64,time, datetime).
    👉 Không cần cài thêm thư viện ngoài.

### 2. Khởi chạy server

Server sẽ lắng nghe trên `0.0.0.0:12345`.

### 3. Khởi chạy client

-   Giao diện GUI sẽ xuất hiện.
-   Nhập **username** để **Login** hoặc **Register**.
-   Sau khi đăng nhập thành công có thể bắt đầu chat.

------------------------------------------------------------------------

## 🎨 Tính năng chính

### 👥 Người dùng & hồ sơ

-   Đăng ký và đăng nhập bằng username.
-   Chỉnh sửa avatar (emoji), nickname, và thay đổi username.
-   Trạng thái **Online/Offline** cập nhật realtime.

### 📇 Quản lý danh bạ

-   Thêm bạn bè theo username.
-   Xoá bạn bè khỏi danh bạ.
-   Hiển thị avatar, nickname, và trạng thái.

### 👨‍👩‍👧‍👦 Nhóm chat

-   Tạo nhóm mới.
-   Tham gia nhóm bằng ID.
-   Thêm bạn bè vào nhóm (chỉ khi đã trong danh bạ).
-   Rời nhóm.
-   Nhận thông báo khi có thành viên mới vào hoặc rời nhóm.

### 💬 Chat

-   Chat cá nhân (1-1).
-   Chat nhóm.
-   Thông báo khi người kia đang gõ tin nhắn (typing indicator).
-   Hiển thị thời gian gửi và avatar.

### 📎 Truyền file

-   Gửi và nhận file dung lượng lớn (chunked protocol, tối đa **100MB**).
-   Khi nhận file, người dùng có thể chọn **Save As** để lưu lại.

------------------------------------------------------------------------

## ⚙️ Mở rộng & tuỳ chỉnh

-   Thay đổi IP server trong `ChatClient.py` (mặc định là`26.238.174.186`, port `12345`) để chat trong mạng LAN.
-   Có thể triển khai server trên máy thật hoặc VPS để nhiều client cùng kết nối qua Internet.
-   Bảo mật có thể nâng cấp bằng mã hoá (chưa triển khai trong phiên bản hiện tại).

------------------------------------------------------------------------

## 📝 Ghi chú

-   Nếu client không kết nối được: kiểm tra **firewall** hoặc mở port`12345`.
-   Server cần chạy **trước** khi client login/register.
-   Đây là phiên bản demo học tập, chưa có cơ chế **lưu trữ dữ liệu lâu dài** (dữ liệu sẽ mất khi tắt server).

------------------------------------------------------------------------

📌 **Tác giả:** ( Ngô Thiên Nhật )
📅 **Phiên bản:** 1.0
